"""FlyRuler std 的单一教学源：标准块、工程函数、循环、记录与回读。

在仓库根运行，使用 --output 指定记录目录。
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import TypedDict

import fly_ruler_core as fr
import numpy as np
from fly_ruler_std.blocks.continous import StateSpace
from fly_ruler_std.libs.atmosphere import atmos76
from fly_ruler_std.runtime.loop import (
    LoopTask,
    SimulationContext,
    SyncLoop,
    make_discrete_model_task,
)
from fly_ruler_std.runtime.record import (
    Loader,
    Recorder,
)

type ModelState = tuple[fr.NumpyArray, fr.NumpyArray, fr.NumpyArray, fr.NumpyArray]


class RecordingData(TypedDict):
    """回读得到的 NumPy 数组及样本数。"""

    x: fr.NumpyArray
    y: fr.NumpyArray
    density: fr.NumpyArray
    time: fr.NumpyArray
    total: int


DT = 0.1
STEPS = 10
TOLERANCE = 1e-9

# 被控对象：x_dot = A x + B u，y = C x + D u。
A_TRUE = np.array([[0.0, 1.0], [-2.0, -3.0]])
B_TRUE = np.array([[0.0], [1.0]])
C_TRUE = np.array([[1.0, 0.0]])
D_TRUE = np.array([[0.0]])


# #region libs
@fr.block
def AirData() -> None:
    """用 std 的大气函数在声明期取值。"""

    altitude = fr.input("altitude", (1,))
    standard = atmos76(altitude[0])
    fr.output("density", standard.density, dim=(1,))
    fr.output("speed_of_sound", standard.speed_of_sound, dim=(1,))


# #endregion


# #region block
@fr.system
def PlantSystem() -> None:
    """用标准块搭出被控对象，并把大气取值接到同一个系统上。"""

    u = fr.input("u", (1,))
    altitude = fr.input("altitude", (1,))
    plant_cfg = StateSpace.Config(xdim=2, udim=1, ydim=1)
    plant = StateSpace("plant", plant_cfg)
    air = AirData("air")
    u >> plant.u
    altitude >> air.altitude
    fr.export(y=plant.y, density=air.density)


# #endregion


def compile_model(artifact_dir: Path) -> fr.CompiledModel[fr.NumpyArray]:
    """编译 PlantSystem，返回可在该后端上执行的模型。"""

    builder = PlantSystem.build("Root")

    # #region compile
    model = fr.Compiler(
        fr.CompilerSpec(
            integrator="euler",
            dt=DT,
            artifact_dir=artifact_dir,
            cache_policy="rebuild",
        )
    ).compile(builder)

    # #endregion
    if model.artifact is None:
        raise RuntimeError("compilation did not produce an artifact")
    return model


def build_initial_state(model: fr.CompiledModel[fr.NumpyArray]) -> ModelState:
    """给出完整路径上的初值与参数覆盖。"""

    # #region params
    x = model.x.build({"Root.plant::x": [1.0, 0.0]})
    xd = model.xd.build()
    u = model.u.build({"Root::u": [1.0], "Root::altitude": [1000.0]})
    p = model.p.build(
        {
            "Root.plant::A": A_TRUE,
            "Root.plant::B": B_TRUE,
            "Root.plant::C": C_TRUE,
            "Root.plant::D": D_TRUE,
        }
    )

    # #endregion
    return x, xd, u, p


def run_loop(
    model: fr.CompiledModel[fr.NumpyArray], state: ModelState, recording_dir: Path
) -> tuple[fr.NumpyArray, fr.NumpyArray, Recorder[fr.NumpyArray]]:
    """用固定步长循环推进模型，边推进边记录。"""

    x, xd, u, p = state
    recorder = Recorder(model, output_dir=recording_dir)

    # #region loop
    context = SimulationContext(dt=DT)
    context.state.update({"x": x, "xd": xd, "u": u, "p": p})
    step_model = make_discrete_model_task(model, rate_hz=1.0 / DT)

    def record_step(ctx: SimulationContext) -> None:
        recorder.record(
            step=ctx.step + 1,
            time=ctx.time + ctx.dt,
            x=ctx.state["x"],
            xd=ctx.state["xd"],
            y=ctx.state["y"],
            u=ctx.state["u"],
        )

    record = LoopTask(
        name="record",
        fn=record_step,
        rate_hz=1.0 / DT,
        stage="record",
        order=1,
        wait_for=("model",),
    )
    SyncLoop(context, [step_model, record]).run(max_steps=STEPS)

    # #endregion
    return (
        model.to_numpy(context.state["x"]),
        model.to_numpy(context.state["y"]),
        recorder,
    )


def save_recording(recorder: Recorder[fr.NumpyArray], recording_dir: Path) -> None:
    """把内存里的样本写成 Parquet 与元数据。"""

    # #region record
    recorder.save("std_workflow")
    # #endregion
    print(f"记录样本数：{len(recorder.samples)}，落盘目录：{recording_dir}")


def read_recording(
    model: fr.CompiledModel[fr.NumpyArray], recording_dir: Path
) -> RecordingData:
    """按完整路径读回记录，并给出时间列。"""

    # #region load
    loader = Loader(recording_dir, filename="std_workflow", model=model)
    loaded_x = loader.get_x("Root.plant::x")
    loaded_y = loader.get_y("Root::y")
    loaded_density = loader.get_y("Root::density")
    loaded_times = loader.get_dataframe()["time"].to_numpy()
    # #endregion

    return {
        "x": loaded_x,
        "y": loaded_y,
        "density": loaded_density,
        "time": loaded_times,
        "total": loader.total_records,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("results/std_workflow"),
        help="directory for compiled artifacts and Parquet recordings",
    )
    args = parser.parse_args()

    artifact_dir = args.output / "artifacts"
    recording_dir = args.output / "recording"
    artifact_dir.mkdir(parents=True, exist_ok=True)
    recording_dir.mkdir(parents=True, exist_ok=True)

    model = compile_model(artifact_dir)
    state = build_initial_state(model)
    x_final, y_final, recorder = run_loop(model, state, recording_dir)
    save_recording(recorder, recording_dir)
    loaded = read_recording(model, recording_dir)

    # 独立校验：用同一组方程手推递推，而不是复述记录器的结果。
    x_expected = np.array([1.0, 0.0])
    for _ in range(STEPS):
        x_expected = x_expected + DT * (A_TRUE @ x_expected + B_TRUE[:, 0])

    np.testing.assert_allclose(
        loaded["time"], np.arange(1, STEPS + 1) * DT, atol=TOLERANCE
    )
    np.testing.assert_allclose(loaded["x"][-1], x_expected, atol=TOLERANCE, rtol=0.0)
    np.testing.assert_allclose(x_final, x_expected, atol=TOLERANCE, rtol=0.0)
    y_named = model.y.read(y_final, by="path")
    np.testing.assert_allclose(
        y_named["Root::y"], C_TRUE @ x_expected, atol=TOLERANCE, rtol=0.0
    )
    np.testing.assert_allclose(
        loaded["y"][-1], C_TRUE @ x_expected, atol=TOLERANCE, rtol=0.0
    )

    print(f"回读 {loaded['total']} 个样本，末态 x={loaded['x'][-1]}")
    print(f"1000 m 处密度：{loaded['density'][-1]} kg/m^3")


if __name__ == "__main__":
    main()
