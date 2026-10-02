"""组合并比较五种公开连续时间 Block 的默认值、状态与输出。"""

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

DT = 0.1


@fr.system
def ContinuousBlocks() -> None:
    """把不同连续 Block 并列装配，根输入和导出名保持可读。"""

    integration_rate = fr.input("integration_rate", (1,), unit="1/s")
    measured_signal = fr.input("measured_signal", (1,), unit="m")
    control = fr.input("control", (1,), unit="1")
    transfer_input = fr.input("transfer_input", (1,), unit="1")
    zero_pole_input = fr.input("zero_pole_input", (1,), unit="1")

    integrator = BoundedIntegrator("integrator", BoundedIntegratorConfig(xdim=1))
    derivative = Derivative("derivative", DerivativeConfig(xdim=1, tau=0.5))
    state_space = StateSpace("state_space", StateSpaceConfig(xdim=2, udim=1, ydim=2))
    transfer = TransferFunction(
        "transfer", TransferFunctionConfig(num=[1.0], den=[1.0, 1.0])
    )
    zero_pole = ZeroPole("zero_pole", ZeroPoleConfig(zeros=[], poles=[-2.0], gain=3.0))

    integration_rate >> integrator.xdot
    measured_signal >> derivative.u
    control >> state_space.u
    transfer_input >> transfer.u
    zero_pole_input >> zero_pole.u
    fr.export(
        integrated=integrator.x_out,
        derivative=derivative.dy,
        state_space=state_space.y,
        transfer=transfer.y,
        zero_pole=zero_pole.y,
    )


def _spec(output: Path) -> fr.CompilerSpec:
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
    x = model.x.build(
        {
            "Root.integrator::x": [0.5],
            "Root.derivative::x": [0.0],
            "Root.state_space::x": [1.0, 2.0],
            "Root.transfer::x": [0.0],
            "Root.zero_pole::x": [0.0],
        }
    )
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

    xdot, _, y, _ = model.continuous_fn(0.0, x, xd, u, p)
    derivative_values = model.xdot.read(xdot, by="path")
    output_values = model.y.read(y, by="path")
    np.testing.assert_allclose(
        model.to_numpy(derivative_values["Root.integrator::x"]).reshape(-1), [8.0]
    )
    np.testing.assert_allclose(
        model.to_numpy(derivative_values["Root.derivative::x"]).reshape(-1), [2.0]
    )
    np.testing.assert_allclose(
        model.to_numpy(derivative_values["Root.state_space::x"]).reshape(-1),
        [2.0, -7.5],
    )
    np.testing.assert_allclose(
        model.to_numpy(output_values["Root::integrated"]).reshape(-1), [0.5]
    )
    np.testing.assert_allclose(
        model.to_numpy(output_values["Root::derivative"]).reshape(-1), [2.0]
    )
    np.testing.assert_allclose(
        model.to_numpy(output_values["Root::state_space"]).reshape(-1), [1.0, 3.0]
    )
    np.testing.assert_allclose(
        model.to_numpy(output_values["Root::transfer"]).reshape(-1), [0.0]
    )
    np.testing.assert_allclose(
        model.to_numpy(output_values["Root::zero_pole"]).reshape(-1), [0.0]
    )

    x_next, _, y_next, _ = model.discrete_fn(0.0, x, xd, u, p)
    next_states = model.x.read(x_next, by="path")
    next_outputs = model.y.read(y_next, by="path")
    np.testing.assert_allclose(
        model.to_numpy(next_states["Root.integrator::x"]).reshape(-1), [1.0]
    )
    np.testing.assert_allclose(
        model.to_numpy(next_states["Root.derivative::x"]).reshape(-1), [0.2]
    )
    np.testing.assert_allclose(
        model.to_numpy(next_outputs["Root::derivative"]).reshape(-1), [1.6]
    )
    np.testing.assert_allclose(
        model.to_numpy(next_outputs["Root::state_space"]).reshape(-1), [1.2, 2.25]
    )
    np.testing.assert_allclose(
        model.to_numpy(next_outputs["Root::transfer"]).reshape(-1), [0.2]
    )
    np.testing.assert_allclose(
        model.to_numpy(next_outputs["Root::zero_pole"]).reshape(-1), [0.3]
    )
    print(f"{backend}：五种连续 Block 的初值、导数、输出与限幅验证通过")
    print(
        f"  artifact：{model.artifact.path if model.artifact is not None else 'memory'}"
    )
    print(f"  输出目录：{output}")


def run(backend: str, output: Path) -> None:
    output.mkdir(parents=True, exist_ok=True)
    source = ContinuousBlocks.build("Root")
    if backend in ("numpy", "all"):
        numpy_output = output / "numpy"
        compiler = fr.Compiler(_spec(numpy_output))
        numpy_model = compiler.compile(source, target=fr.targets.numpy)
        run_backend("numpy", numpy_model, numpy_output)
    if backend in ("casadi", "all"):
        casadi_output = output / "casadi"
        compiler = fr.Compiler(_spec(casadi_output))
        casadi_model = compiler.compile(source, target=fr.targets.casadi)
        run_backend("casadi", casadi_model, casadi_output)
    if backend in ("jax", "all"):
        jax_output = output / "jax"
        compiler = fr.Compiler(_spec(jax_output))
        jax_model = compiler.compile(source, target=fr.targets.jax)
        run_backend("jax", jax_model, jax_output)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--backend",
        choices=("numpy", "casadi", "jax", "all"),
        default="numpy",
        help="执行后端；all 按 NumPy、CasADi、CPU JAX 顺序运行。",
    )
    parser.add_argument(
        "--output", type=Path, help="保留编译 artifact 的目录；省略时清理临时目录。"
    )
    args = parser.parse_args()
    if args.backend == "jax" or args.backend == "all":
        fr.configure_jax_runtime(
            fr.JaxRuntimePolicy(platforms=("cpu",), enable_x64=True, preallocate=False)
        )
    if args.output is not None:
        run(args.backend, args.output)
        return
    with TemporaryDirectory(prefix="flyruler-continuous-blocks-") as directory:
        run(args.backend, Path(directory))


if __name__ == "__main__":
    main()
