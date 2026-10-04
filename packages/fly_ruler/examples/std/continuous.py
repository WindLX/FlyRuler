"""组合并比较五种公开连续时间 Block 的默认值、状态与输出。

运行：``python packages/fly_ruler/examples/std/continuous.py
[--backend numpy|casadi|jax|all]``，默认跑 casadi。
预期：打印「casadi：五种连续 Block 的初值、导数、输出与限幅验证通过」
以及 artifact 路径与输出目录。

示例统一使用显式欧拉与步长 DT = 0.1 s，因此每个状态都满足
``x_next = x + dt·xdot``；下面按 Block 逐一注明了手算结果。
输入信号分别以 1/s、m 与无量纲给出，Block 自身不做单位换算。
"""

from __future__ import annotations

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import fly_ruler_core as fr
import numpy as np
from fly_ruler_std.blocks.continous import (
    BoundedIntegrator,
    BoundedIntegratorConfig,
    Derivative,
    DerivativeConfig,
    StateSpace,
    StateSpaceConfig,
    TransferFunction,
    TransferFunctionConfig,
    ZeroPole,
    ZeroPoleConfig,
)

# 积分步长 0.1 s；下面的 x_next 都按欧拉公式 x + dt·xdot 手算。
DT = 0.1


@fr.system
def ContinuousBlocks() -> None:
    """把不同连续 Block 并列装配，根输入和导出名保持可读。"""

    # 五路根输入分别驱动五个 Block。
    integration_rate = fr.input("integration_rate", (1,), unit="1/s")
    measured_signal = fr.input("measured_signal", (1,), unit="m")
    control = fr.input("control", (1,), unit="1")
    transfer_input = fr.input("transfer_input", (1,), unit="1")
    zero_pole_input = fr.input("zero_pole_input", (1,), unit="1")

    # 有界积分器只积一路速率，上下限在参数里给出（默认 ±1）。
    # Derivative 是带时间常数的一阶环节：xdot = (u - x)/tau，tau = 0.5 s。
    # StateSpace 用显式矩阵参数描述两状态、一输入、两输出的环节。
    # TransferFunction 由分子分母系数构造，这里 num/den = [1]/[1, 1] 即 1/(s+1)。
    # ZeroPole 由极点 [-2] 与增益 3 构造，即 3/(s+2)，零点列表为空。
    integrator = BoundedIntegrator("integrator", BoundedIntegratorConfig(xdim=1))
    derivative = Derivative("derivative", DerivativeConfig(xdim=1, tau=0.5))
    state_space = StateSpace("state_space", StateSpaceConfig(xdim=2, udim=1, ydim=2))
    transfer = TransferFunction(
        "transfer", TransferFunctionConfig(num=[1.0], den=[1.0, 1.0])
    )
    zero_pole = ZeroPole("zero_pole", ZeroPoleConfig(zeros=[], poles=[-2.0], gain=3.0))

    # 每路输入接到对应 Block 的输入端。
    integration_rate >> integrator.xdot
    measured_signal >> derivative.u
    control >> state_space.u
    transfer_input >> transfer.u
    zero_pole_input >> zero_pole.u
    # integrator.x_out 是当前状态 x，其余四个导出量都是各自的输出 y。
    fr.export(
        integrated=integrator.x_out,
        derivative=derivative.dy,
        state_space=state_space.y,
        transfer=transfer.y,
        zero_pole=zero_pole.y,
    )


def _spec(output: Path) -> fr.CompilerSpec:
    # 三个后端共用同一份编译规格：显式欧拉、dt = 0.1 s、强制重新编译。
    return fr.CompilerSpec(
        integrator="euler",
        dt=DT,
        artifact_dir=output / "artifacts",
        cache_policy="rebuild",
    )


def run_backend[ArrayT](
    backend: str,
    model: fr.CompiledModel[ArrayT],
    output: Path,
) -> None:
    """断言编译前后的导数、输出和有界状态约束。"""

    output.mkdir(parents=True, exist_ok=True)
    # 初值：积分器 0.5，导数环节 0，状态空间 [1, 2]，传递函数与零极点环节都是 0。
    x = model.x.build(
        {
            "Root.integrator::x": [0.5],
            "Root.derivative::x": [0.0],
            "Root.state_space::x": [1.0, 2.0],
            "Root.transfer::x": [0.0],
            "Root.zero_pole::x": [0.0],
        }
    )
    # 导数缓冲留空；输入是速率 8、测量信号 1 m、控制量 0.5 与两路单位输入。
    xd = model.xd.build()
    u = model.u.build(
        {
            "Root::integration_rate": [8.0],
            "Root::measured_signal": [1.0],
            "Root::control": [0.5],
            "Root::transfer_input": [2.0],
            "Root::zero_pole_input": [1.0],
        }
    )
    # 参数：积分器上下限 ±1；状态空间矩阵显式给出，其中 D = [[0], [2]]
    # 表示第二个输出通道直接传递控制量，系数为 2。
    p = model.p.build(
        {
            "Root.integrator::upper_limit": [1.0],
            "Root.integrator::lower_limit": [-1.0],
            "Root.state_space::A": [[0.0, 1.0], [-2.0, -3.0]],
            "Root.state_space::B": [[0.0], [1.0]],
            "Root.state_space::C": [[1.0, 0.0], [0.0, 1.0]],
            "Root.state_space::D": [[0.0], [2.0]],
        }
    )

    # 先求 t = 0 的导数与输出；随后用同一状态调用 discrete_fn 得到推进后的结果。
    xdot, _, y, _ = model.continuous_fn(0.0, x, xd, u, p)
    derivative_values = model.xdot.read(xdot, by="path")
    output_values = model.y.read(y, by="path")
    # 有界积分器的导数就是输入速率 8/s；Derivative 的导数为 (1 - 0)/0.5 = 2 m/s。
    np.testing.assert_allclose(
        model.to_numpy(derivative_values["Root.integrator::x"]).reshape(-1), [8.0]
    )
    np.testing.assert_allclose(
        model.to_numpy(derivative_values["Root.derivative::x"]).reshape(-1), [2.0]
    )
    # 状态空间 xdot = [x2, -2x1 - 3x2 + u] = [2, -7.5]。
    np.testing.assert_allclose(
        model.to_numpy(derivative_values["Root.state_space::x"]).reshape(-1),
        [2.0, -7.5],
    )
    # 积分器输出取当前状态 0.5，限幅只作用于下一步的状态。
    np.testing.assert_allclose(
        model.to_numpy(output_values["Root::integrated"]).reshape(-1), [0.5]
    )
    # Derivative 输出等于当前导数 (1 - 0)/0.5 = 2。
    np.testing.assert_allclose(
        model.to_numpy(output_values["Root::derivative"]).reshape(-1), [2.0]
    )
    # 状态空间 y = Cx + Du = [1, 2] + [0, 0.5·2] = [1, 3]。
    np.testing.assert_allclose(
        model.to_numpy(output_values["Root::state_space"]).reshape(-1), [1.0, 3.0]
    )
    # 传递函数 1/(s+1) 的输出就是状态本身，初值为 0。
    np.testing.assert_allclose(
        model.to_numpy(output_values["Root::transfer"]).reshape(-1), [0.0]
    )
    # 零极点环节 3/(s+2) 的输出是 y = 3x，初值为 0。
    np.testing.assert_allclose(
        model.to_numpy(output_values["Root::zero_pole"]).reshape(-1), [0.0]
    )

    # 欧拉推进一步，步长 0.1 s。
    x_next, _, y_next, _ = model.discrete_fn(0.0, x, xd, u, p)
    next_states = model.x.read(x_next, by="path")
    next_outputs = model.y.read(y_next, by="path")
    # 积分器：0.5 + 0.1·8 = 1.3，被上限截断为 1.0。
    np.testing.assert_allclose(
        model.to_numpy(next_states["Root.integrator::x"]).reshape(-1), [1.0]
    )
    # Derivative：0 + 0.1·2 = 0.2。
    np.testing.assert_allclose(
        model.to_numpy(next_states["Root.derivative::x"]).reshape(-1), [0.2]
    )
    # Derivative 的输出用新状态重算：(1 - 0.2)/0.5 = 1.6。
    np.testing.assert_allclose(
        model.to_numpy(next_outputs["Root::derivative"]).reshape(-1), [1.6]
    )
    # 状态空间：x = [1.2, 1.25]，y = [1.2, 1.25 + 0.5·2] = [1.2, 2.25]。
    np.testing.assert_allclose(
        model.to_numpy(next_outputs["Root::state_space"]).reshape(-1), [1.2, 2.25]
    )
    # 传递函数：x = 0.2，y = x = 0.2。
    np.testing.assert_allclose(
        model.to_numpy(next_outputs["Root::transfer"]).reshape(-1), [0.2]
    )
    # 零极点：xdot = -2·0 + 1 = 1，于是 x = 0.1、y = 3·0.1 = 0.3。
    np.testing.assert_allclose(
        model.to_numpy(next_outputs["Root::zero_pole"]).reshape(-1), [0.3]
    )
    print(f"{backend}：五种连续 Block 的初值、导数、输出与限幅验证通过")
    print(
        f"  artifact：{model.artifact.path if model.artifact is not None else 'memory'}"
    )
    print(f"  输出目录：{output}")


def run(backend: str, output: Path) -> None:
    # 同一份系统声明编译到三个后端，各自使用独立的 artifact 目录。
    output.mkdir(parents=True, exist_ok=True)
    source = ContinuousBlocks.build("Root")
    if backend in ("numpy", "all"):
        # numpy 后端无额外依赖，因此是默认后端。
        numpy_output = output / "numpy"
        compiler = fr.Compiler(_spec(numpy_output))
        numpy_model = compiler.compile(source, target=fr.targets.numpy)
        run_backend("numpy", numpy_model, numpy_output)
    if backend in ("casadi", "all"):
        # casadi 后端需要可选依赖 CasADi。
        casadi_output = output / "casadi"
        compiler = fr.Compiler(_spec(casadi_output))
        casadi_model = compiler.compile(source, target=fr.targets.casadi)
        run_backend("casadi", casadi_model, casadi_output)
    if backend in ("jax", "all"):
        # jax 后端需要可选依赖 JAX，并要求在 main 中先配置运行策略。
        jax_output = output / "jax"
        compiler = fr.Compiler(_spec(jax_output))
        jax_model = compiler.compile(source, target=fr.targets.jax)
        run_backend("jax", jax_model, jax_output)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--backend",
        choices=("numpy", "casadi", "jax", "all"),
        default="casadi",
        help="执行后端；all 按 NumPy、CasADi、CPU JAX 顺序运行。",
    )
    parser.add_argument(
        "--output", type=Path, help="保留编译 artifact 的目录；省略时清理临时目录。"
    )
    args = parser.parse_args()
    # JAX 默认关闭 64 位；开启 enable_x64 才能与 NumPy 的双精度结果一致。
    if args.backend == "jax" or args.backend == "all":
        fr.configure_jax_runtime(
            fr.JaxRuntimePolicy(platforms=("cpu",), enable_x64=True, preallocate=False)
        )
    # 未指定 --output 时用临时目录承接编译产物，进程退出后自动清理。
    if args.output is not None:
        run(args.backend, args.output)
        return
    with TemporaryDirectory(prefix="flyruler-continuous-blocks-") as directory:
        run(args.backend, Path(directory))


if __name__ == "__main__":
    main()
