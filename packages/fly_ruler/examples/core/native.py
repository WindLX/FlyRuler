"""显式编译并运行 scalar 与固定批量 native Python 扩展。"""

from __future__ import annotations

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import fly_ruler_core as fr
import numpy as np
from fly_ruler_core.runtime import BatchModel, NativeModel, TargetKind, TargetProvenance


@fr.block
def DampedPlant() -> None:
    """以一阶衰减动力学验证标量和批量 native 运行。"""
    command = fr.input("command", (1,), unit="m/s^2")
    state = fr.state("state", (1,), unit="m")
    fr.output("position", state, unit="m")
    fr.dynamics({state: -0.4 * state + command})


@fr.system
def DampedSystem() -> None:
    """创建 native codegen 需要的顶层输入与输出。"""
    command = fr.input("command", (1,), unit="m/s^2")
    plant = DampedPlant("plant")
    command >> plant.command
    fr.export(position=plant.position)


def run(output: Path) -> None:
    """编译 CasADi 基准，再生成 scalar 和 batch native artifact。"""
    cache_dir = output / "cache"
    compiler = fr.Compiler(
        fr.CompilerSpec(
            integrator="rk4",
            dt=0.02,
            artifact_dir=cache_dir,
            cache_policy="reuse",
            verbosity="summary",
            color=False,
        )
    )
    source = DampedSystem.build("Root")
    model = compiler.compile(source, target=fr.targets.casadi)
    x = model.x.build({"Root.plant::state": [1.0]})
    xd = model.xd.build()
    u = model.u.build({"Root::command": [0.25]})
    p = model.p.default()

    native_target = fr.targets.NativeTarget(build_type="Release")
    scalar = compiler.convert(model, target=native_target)
    assert isinstance(scalar, NativeModel)
    scalar_provenance: TargetProvenance = scalar.provenance
    assert scalar_provenance.kind is TargetKind.NATIVE
    numpy_x = model.to_numpy(x).reshape(-1)
    numpy_xd = model.to_numpy(xd).reshape(-1)
    numpy_u = model.to_numpy(u).reshape(-1)
    numpy_p = model.to_numpy(p).reshape(-1)
    scalar_result = scalar.discrete_fn(0.0, numpy_x, numpy_xd, numpy_u, numpy_p)
    print(
        f"native: backend={scalar.backend.name}; "
        f"target build_type={native_target.build_type}; "
        f"artifact={scalar.artifact}; "
        f"provenance={scalar_provenance.kind}/{scalar_provenance.backend}/"
        f"{scalar_provenance.key}/{scalar_provenance.batch_size}; "
        f"x_next={scalar_result.x_next}; "
        f"y={scalar_result.y}; runtime_files={scalar.inspect.runtime_files}"
    )
    if scalar.artifact is not None:
        info = compiler.inspect(scalar.artifact.path)
        print(
            f"native inspect: name={info.name}; backend={info.backend}; "
            f"target={info.target}; batch_size={info.batch_size}; "
            f"settings={info.settings}; "
            f"files={info.artifact.files}"
        )
        restored_scalar = compiler.load(
            scalar.artifact.path, target=fr.targets.NativeTarget()
        )
        restored_result = restored_scalar.discrete_fn(
            0.0, numpy_x, numpy_xd, numpy_u, numpy_p
        )
        print(f"restored native x_next={restored_result.x_next}")

    batch_size = 4
    batch_target = fr.targets.NativeBatchTarget(
        batch_size=batch_size, num_threads=2, build_type="Release"
    )
    batch = compiler.convert(model, target=batch_target)
    assert isinstance(batch, BatchModel)
    assert batch.provenance.kind is TargetKind.NATIVE_BATCH
    batch_x = batch.x.build(
        {"Root.plant::state": np.array([[1.0], [0.5], [0.0], [-0.5]])}
    )
    batch_xd = batch.xd.build()
    batch_u = batch.u.build({"Root::command": np.full((batch_size, 1), 0.25)})
    batch_p = batch.p.default()
    batch_info = batch.x.info("Root.plant::state")
    assert batch.x[batch_info.path] == batch_info
    print(
        f"batch x view: kind={batch.x.kind}; keys={batch.x.keys}; "
        f"names={batch.x.names}; "
        f"total_size={batch.x.total_size}; batch_size={batch.x.batch_size}; "
        f"infos={batch.x.infos}; info={batch_info}; "
        f"slice={batch.x.slice_for(batch_info.path)}; "
        f"read={batch.x.read(batch_x)}; "
        f"path read={batch.x.read(batch_x, by='path')}"
    )
    batch_result = batch.discrete_fn(
        0.0,
        batch_x,
        batch_xd,
        batch_u,
        batch_p,
    )
    print(
        f"native batch: configured={batch.batch_size}; target="
        f"({batch_target.batch_size}, {batch_target.num_threads}, "
        f"{batch_target.build_type}); "
        f"backend={batch.backend.name}; "
        f"target={batch.provenance.kind}; state_shape={batch_result.x_next.shape}; "
        f"output_shape={batch_result.y.shape}; report={batch.compilation_report}; "
        f"description={batch.description}; effects={batch.effects}; "
        f"settings={batch.settings}; provenance={batch.provenance}; "
        f"state_pairs={batch.state_pairs}; functions={batch.functions}; "
        f"continuous_fn={batch.continuous_fn}; discrete_fn={batch.discrete_fn}; "
        f"constrain_fn={batch.constrain_fn}; inspect={batch.inspect}; "
        f"artifact={batch.artifact}; n_x={batch.n_x}; n_xdot={batch.n_xdot}; "
        f"n_xd={batch.n_xd}; n_u={batch.n_u}; n_p={batch.n_p}; "
        f"n_y={batch.n_y}; n_e={batch.n_e}; xdot={batch.xdot}; y={batch.y}; "
        f"xd={batch.xd}; u={batch.u}; p={batch.p}; default p={batch.p.default()}"
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="运行单样本及批量 native 扩展；需要本机 C++ 工具链。"
    )
    parser.add_argument(
        "--native",
        action="store_true",
        help="执行扩展构建和运行；省略时仅显示帮助提示，不触发本机编译。",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="保留编译缓存/扩展的目录；省略时在自动清理的临时目录中运行。",
    )
    args = parser.parse_args()
    if not args.native:
        parser.print_help()
        return
    if args.output is not None:
        args.output.mkdir(parents=True, exist_ok=True)
        run(args.output)
        return
    with TemporaryDirectory(prefix="flyruler-native-example-") as directory:
        run(Path(directory))


if __name__ == "__main__":
    main()
