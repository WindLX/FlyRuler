"""构建混合系统，验证十步轨迹，并记录与回读真实 Parquet。

默认用 CasADi 运行，也可用 --backend all 对比 NumPy、CasADi 和 CPU JAX。
--output 指定编译缓存与记录的目录；未指定时使用自动清理的临时目录。
连续状态没有指定物理量，因此本例的状态、输入、增益均无量纲，时间单位为秒。
"""

from __future__ import annotations

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from fly_ruler_core import ModelSettings, OperationContext, runtime, targets
from fly_ruler_core import api as fr
from fly_ruler_core import compiler as compilation
from fly_ruler_core.runtime.instance import RuntimeInstance
from fly_ruler_core.runtime.jax_config import JaxRuntimePolicy, configure_jax_runtime
from fly_ruler_std.runtime.record import Loader, Recorder

DT = 0.1
STEPS = 10
TOLERANCE = 1.0e-12


# #region plant
@fr.block
def Plant() -> None:
    """一阶连续状态，以及每个离散周期累加输入的状态。"""
    x = fr.state("x", (1,))
    xd = fr.dstate("xd", (1,))
    u = fr.input("u", (1,))
    gain = fr.param("gain", default=[2.0])

    fr.dynamics({x: -x + gain * u})
    fr.next_step({xd: xd + u})
    fr.output("position", x)
    fr.output("sample_sum", xd)


# #endregion


# #region system
@fr.system
def System() -> None:
    """连接组件并导出输出；局部实例名共同组成完整路径。"""
    u = fr.input("u", (1,))
    plant = Plant("plant")
    u >> plant.u
    fr.export(position=plant.position, sample_sum=plant.sample_sum)


# #endregion


def run_model[ArrayT](
    name: str, model: RuntimeInstance[ArrayT], recording_dir: Path
) -> None:
    """用相同初值执行已编译模型，逐点验证轨迹和记录回读。"""
    # #region state
    # build 接收完整路径，返回该后端的执行向量；p.default 使用声明中的 gain=2。
    x = model.x.build({"Root.plant::x": [1.0]})
    xd = model.xd.build({"Root.plant::xd": [0.0]})
    u = model.u.build({"Root::u": [1.0]})
    p = model.p.default()
    recorder = Recorder(model, output_dir=recording_dir)
    # #endregion

    continuous = model.continuous_fn(0.0, x, xd, u, p)
    np.testing.assert_allclose(
        model.to_numpy(continuous.xdot).reshape(-1),
        [1.0],
        atol=TOLERANCE,
        rtol=0.0,
    )

    # Euler: x[k+1]=0.9*x[k]+0.2，故 x[k]=2-0.9**k。
    # xd[k+1]=xd[k]+1；当前输出规则中 position 取新 x，sample_sum 取旧 xd。
    samples = np.arange(1, STEPS + 1, dtype=float)
    expected_x = 2.0 - 0.9**samples
    expected_xd = samples
    expected_sample_sum = samples - 1.0

    for step in range(STEPS):
        # #region step
        result = model.discrete_fn(step * DT, x, xd, u, p)
        x, xd, y = result.x_next, result.xd_next, result.y
        # 数值向量在后端之间类型不同；显式转为 NumPy 再用于校验和记录。
        x_record = model.to_numpy(x)
        xd_record = model.to_numpy(xd)
        y_record = model.to_numpy(y)
        x_values = model.x.read(x_record, by="path")
        xd_values = model.xd.read(xd_record, by="path")
        y_values = model.y.read(y_record, by="path")
        # #endregion

        np.testing.assert_allclose(
            x_values["Root.plant::x"].reshape(-1),
            [expected_x[step]],
            atol=TOLERANCE,
            rtol=0.0,
        )
        np.testing.assert_allclose(
            xd_values["Root.plant::xd"].reshape(-1),
            [expected_xd[step]],
            atol=TOLERANCE,
            rtol=0.0,
        )
        np.testing.assert_allclose(
            y_values["Root::position"].reshape(-1),
            [expected_x[step]],
            atol=TOLERANCE,
            rtol=0.0,
        )
        np.testing.assert_allclose(
            y_values["Root::sample_sum"].reshape(-1),
            [expected_sample_sum[step]],
            atol=TOLERANCE,
            rtol=0.0,
        )

        # #region record
        # time 是本样本约定的步末时间，不表示每个 y 分量都取同一状态时刻。
        recorder.record(
            step=step + 1,
            time=(step + 1) * DT,
            x=x_record,
            xd=xd_record,
            y=y_record,
            u=model.to_numpy(u),
            p=model.to_numpy(p),
        )
        # #endregion

    # #region load
    recorder.save("hybrid_recording")
    loader = Loader(recording_dir, filename="hybrid_recording", model=model)
    loaded_x = loader.get_x("Root.plant::x").reshape(-1)
    loaded_xd = loader.get_xd("Root.plant::xd").reshape(-1)
    loaded_position = loader.get_y("Root::position").reshape(-1)
    loaded_sample_sum = loader.get_y("Root::sample_sum").reshape(-1)
    loaded_times = loader.get_dataframe()["time"].to_numpy()
    # #endregion

    np.testing.assert_allclose(loaded_x, expected_x, atol=TOLERANCE, rtol=0.0)
    np.testing.assert_allclose(loaded_xd, expected_xd, atol=TOLERANCE, rtol=0.0)
    np.testing.assert_allclose(loaded_position, expected_x, atol=TOLERANCE, rtol=0.0)
    np.testing.assert_allclose(
        loaded_sample_sum,
        expected_sample_sum,
        atol=TOLERANCE,
        rtol=0.0,
    )
    np.testing.assert_allclose(
        loaded_times,
        samples * DT,
        atol=TOLERANCE,
        rtol=0.0,
    )
    np.testing.assert_allclose(
        loader.get_p("Root.plant::gain").reshape(-1),
        np.full(STEPS, 2.0),
        atol=TOLERANCE,
        rtol=0.0,
    )
    assert loader.total_records == STEPS
    print(
        f"{name}：{STEPS} 步和回读通过；"
        f"末态 x={loaded_x[-1]:.12f}，xd={loaded_xd[-1]:.0f}"
    )
    print(f"  Parquet：{recording_dir / 'hybrid_recording.parquet'}")
    if model.artifact is not None:
        print(f"  Graph 入口：{model.artifact.path}")


def run(backend: str, output: Path) -> None:
    """准备一次模型程序，再分别生成各执行目标并加载运行时。"""
    # #region compile
    program = compilation.prepare(
        System.build("Root"), settings=ModelSettings(integrator="euler", dt=DT)
    )
    for name in ("numpy", "casadi", "jax"):
        if backend not in (name, "all"):
            continue
        context = OperationContext(store=output / name / "artifacts", cache="refresh")
        recording_dir = output / name / "recording"
        if name == "numpy":
            target = compilation.compile(program, target=targets.numpy, context=context)
            run_model(name, runtime.bind(target), recording_dir)
        elif name == "casadi":
            casadi_target = compilation.compile(
                program, target=targets.casadi, context=context
            )
            run_model(name, runtime.bind(casadi_target), recording_dir)
        else:
            configure_jax_runtime(
                JaxRuntimePolicy(platforms=("cpu",), enable_x64=True, preallocate=False)
            )
            jax_target = compilation.compile(
                program, target=targets.jax, context=context
            )
            run_model(name, runtime.bind(jax_target), recording_dir)
    # #endregion


def main() -> None:
    """解析示例参数；显式 output 保留数据，默认临时目录自动清理。"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--backend",
        choices=("numpy", "casadi", "jax", "all"),
        default="casadi",
        help="运行后端；all 需要先安装 CPU JAX，默认 casadi",
    )
    parser.add_argument("--output", type=Path, help="保留缓存与 Parquet 的输出目录")
    args = parser.parse_args()
    if args.output is None:
        with TemporaryDirectory(prefix="flyruler-mainline-") as directory:
            run(args.backend, Path(directory))
        print("临时产物已清理；用 --output 保留数据供 Graph/Plot 查看。")
    else:
        run(args.backend, args.output)


if __name__ == "__main__":
    main()
