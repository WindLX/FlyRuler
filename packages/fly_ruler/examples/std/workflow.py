"""FlyRuler std 的单一教学源：标准块、工程函数、循环、记录与回读。

在仓库根运行 ``python packages/fly_ruler/examples/std/workflow.py``，用 --output
指定记录与编译产物目录，默认写入 results/std_workflow。
预期：euler 步长 DT=0.1 推进 10 步，打印记录样本数与 1000 m 处密度；脚本用同一
组方程手推递推，并把循环末态、回读结果与输出方程逐项比对，全部通过即退出码 0。
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import TypedDict, cast

import numpy as np
from fly_ruler_core import ModelSettings, OperationContext, runtime, targets
from fly_ruler_core import api as fr
from fly_ruler_core import compiler as compilation
from fly_ruler_core.runtime import CasadiArray, CasadiDMArray, CasadiModel, NumpyArray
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

# 循环状态打包成 (x, xd, u, p)，便于在函数之间整体传递。
type ModelState = tuple[CasadiArray, CasadiArray, CasadiArray, CasadiArray]


# 回读结果用一个 TypedDict 承载，键与 Loader 提供的列一一对应。
class RecordingData(TypedDict):
    """回读得到的 NumPy 数组及样本数。"""

    x: NumpyArray
    y: NumpyArray
    density: NumpyArray
    time: NumpyArray
    total: int


# 仿真步长（秒）、推进步数与断言容差。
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

    # 输入高度（米），输出密度与声速；atmos76 是声明期就求值的 std 函数。
    altitude = fr.input("altitude", (1,))
    standard = atmos76(altitude[0])
    fr.output("density", standard.density, dim=(1,))
    fr.output("speed_of_sound", standard.speed_of_sound, dim=(1,))


# #endregion


# #region block
@fr.system
def PlantSystem() -> None:
    """用标准块搭出被控对象，并把大气取值接到同一个系统上。"""

    # 两个输入分别是控制量和高度；StateSpace 的参数稍后用完整路径覆盖。
    u = fr.input("u", (1,))
    altitude = fr.input("altitude", (1,))
    plant_cfg = StateSpace.Config(xdim=2, udim=1, ydim=1)
    plant = StateSpace("plant", plant_cfg)
    air = AirData("air")
    u >> plant.u
    altitude >> air.altitude
    fr.export(y=plant.y, density=air.density)


# #endregion


def compile_model(artifact_dir: Path) -> CasadiModel:
    """编译 PlantSystem，返回可在该后端上执行的模型。"""

    declaration = PlantSystem.build("Root")

    # #region compile
    # euler 积分、步长为 DT；reuse 按声明与编译规格的身份复用产物。
    model_program = compilation.prepare(
        declaration,
        settings=ModelSettings(integrator="euler", dt=DT),
        context=OperationContext(store=artifact_dir),
    )
    model_target = compilation.compile(
        model_program,
        target=targets.casadi,
        context=OperationContext(store=artifact_dir),
    )
    model = runtime.bind(model_target)

    # #endregion
    if model.artifact is None:
        raise RuntimeError("compilation did not produce an artifact")
    return model


def build_initial_state(model: CasadiModel) -> ModelState:
    """给出完整路径上的初值与参数覆盖。"""

    # #region params
    # 初值只给 plant 的状态；A/B/C/D 通过参数路径覆盖，作为比对的真值模型。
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
    model: CasadiModel, state: ModelState, recording_dir: Path
) -> tuple[NumpyArray, NumpyArray, Recorder[CasadiDMArray]]:
    """用固定步长循环推进模型，边推进边记录。"""

    x, xd, u, p = state
    recorder = Recorder(model, output_dir=recording_dir)

    # #region loop
    # 把 x/xd/u/p 放进上下文，并生成一个按离散步推进模型的 LoopTask。
    context = SimulationContext(dt=DT)
    context.state.update({"x": x, "xd": xd, "u": u, "p": p})
    step_model = make_discrete_model_task(model, rate_hz=1.0 / DT)

    # record_step 在模型步之后取上下文里的最新状态，记录的是步末值。
    def record_step(ctx: SimulationContext) -> None:
        recorder.record(
            step=ctx.step + 1,
            time=ctx.time + ctx.dt,
            x=cast(CasadiDMArray | NumpyArray, ctx.state["x"]),
            xd=cast(CasadiDMArray | NumpyArray, ctx.state["xd"]),
            y=cast(CasadiDMArray | NumpyArray, ctx.state["y"]),
            u=cast(CasadiDMArray | NumpyArray, ctx.state["u"]),
        )

    # record 任务 wait_for=("model",) 保证先推进再记录；两者都按 1/DT 触发。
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
        model.to_numpy(cast(CasadiDMArray | NumpyArray, context.state["x"])).reshape(
            -1
        ),
        model.to_numpy(cast(CasadiDMArray | NumpyArray, context.state["y"])).reshape(
            -1
        ),
        recorder,
    )


def save_recording(recorder: Recorder[CasadiDMArray], recording_dir: Path) -> None:
    """把内存里的样本写成 Parquet 与元数据。"""

    # #region record
    # 文件名前缀固定为 std_workflow，回读时要用同一个前缀。
    recorder.save("std_workflow")
    # #endregion
    print(f"记录样本数：{len(recorder.samples)}，落盘目录：{recording_dir}")


def read_recording(model: CasadiModel, recording_dir: Path) -> RecordingData:
    """按完整路径读回记录，并给出时间列。"""

    # #region load
    # Loader 需要 model 才能把记录里的扁平数组还原成按路径命名的列。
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

    # 编译产物与记录分开存放，目录不存在时先建好。
    artifact_dir = args.output / "artifacts"
    recording_dir = args.output / "recording"
    artifact_dir.mkdir(parents=True, exist_ok=True)
    recording_dir.mkdir(parents=True, exist_ok=True)

    model = compile_model(artifact_dir)
    state = build_initial_state(model)
    x_final, y_final, recorder = run_loop(model, state, recording_dir)
    # 先落盘再回读，回读结果与循环内状态相互独立。
    save_recording(recorder, recording_dir)
    loaded = read_recording(model, recording_dir)

    # 独立校验：用同一组方程手推递推，而不是复述记录器的结果。
    x_expected = np.array([1.0, 0.0])
    for _ in range(STEPS):
        x_expected = x_expected + DT * (A_TRUE @ x_expected + B_TRUE[:, 0])

    # 四条断言分别检查时间列、循环末态、回读末态与输出方程 y=Cx。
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
