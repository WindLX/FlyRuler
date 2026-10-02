"""三后端编译、缓存、进度报告与 artifact 保存/恢复的完整生命周期。"""

from __future__ import annotations

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TypeVar

import fly_ruler_core as fr
from fly_ruler_core.compiler import Compiler as CompilerModuleExport
from fly_ruler_core.compiler import CompilerSpec as CompilerSpecModuleExport
from fly_ruler_core.jax_runtime import JaxAllocator, JaxPlatform
from fly_ruler_core.jax_runtime import (
    configure_jax_runtime as configure_jax_module_export,
)
from fly_ruler_core.progress import CompilationEvent as CompilationEventModuleExport
from fly_ruler_core.progress import CompilationReport as CompilationReportModuleExport

ArrayT = TypeVar("ArrayT")


@fr.block
def FirstOrderPlant() -> None:
    """一阶系统用来观察不同后端的同一离散步。"""
    command = fr.input("command", (1,), description="外部控制输入")
    state = fr.state("state", (1,), unit="m", description="连续状态")
    gain = fr.param("gain", default=2.0, description="衰减系数")
    fr.output("measurement", state, unit="m")
    fr.dynamics({state: -gain * state + command})


@fr.system
def FirstOrderSystem() -> None:
    """暴露单输入与植物观测量。"""
    command = fr.input("command", (1,), unit="m/s")
    plant = FirstOrderPlant("plant")
    command >> plant.command
    fr.export(measurement=plant.measurement)


def run(output: Path) -> None:
    """编译三种公开 Python 后端并检查保存产物可恢复。"""
    jax_platform: JaxPlatform = "cpu"
    jax_allocator: JaxAllocator = "default"
    runtime_policy = fr.JaxRuntimePolicy(
        platforms=(jax_platform,),
        preallocate=False,
        memory_fraction=None,
        allocator=jax_allocator,
        enable_x64=True,
    )
    fr.configure_jax_runtime(runtime_policy)
    assert configure_jax_module_export is fr.configure_jax_runtime
    print(
        f"JAX policy: platforms={runtime_policy.platforms}; "
        f"preallocate={runtime_policy.preallocate}; "
        f"memory_fraction={runtime_policy.memory_fraction}; "
        f"allocator={runtime_policy.allocator}; enable_x64={runtime_policy.enable_x64}"
    )
    dtype: fr.DType = "Float"
    dimension: fr.Dimension = (2,)
    manifold: fr.ManifoldType = "Euclidean"
    representation: fr.SO3Representation = "Quaternion"
    so3_integrator: fr.SO3Integrator = "rkmk"
    basic_dtype: fr.basic.DType = dtype
    basic_dimension: fr.basic.Dimension = dimension
    basic_manifold: fr.basic.ManifoldType = manifold
    basic_representation: fr.basic.SO3Representation = representation
    basic_so3_integrator: fr.basic.SO3Integrator = so3_integrator
    verbosity: fr.CompilationVerbosity = "detailed"
    assert CompilerModuleExport is fr.Compiler
    assert CompilerSpecModuleExport is fr.CompilerSpec
    assert CompilationEventModuleExport is fr.CompilationEvent
    assert CompilationReportModuleExport is fr.CompilationReport
    print(
        f"declaration aliases: dtype={dtype}; dim={dimension}; "
        f"manifold={manifold}; representation={representation}; "
        f"SO3 integrator={so3_integrator}; basic aliases="
        f"({basic_dtype}, {basic_dimension}, {basic_manifold}, "
        f"{basic_representation}, {basic_so3_integrator})"
    )
    spec = fr.CompilerSpec(
        integrator="rk4",
        dt=0.02,
        artifact_dir=output / "cache",
        cache_policy="reuse",
        verbosity=verbosity,
        color=False,
    )
    compiler = fr.Compiler(spec)
    print(
        f"规格：integrator={compiler.spec.integrator}, dt={compiler.spec.dt}, "
        f"artifact_dir={compiler.spec.artifact_dir}; "
        f"cache={compiler.spec.cache_policy}; "
        f"color={compiler.spec.color}; verbosity={compiler.spec.verbosity}; "
        f"SO3 integrator={compiler.spec.so3_integrator}; "
        f"backends=(numpy={fr.backends.numpy.name}, casadi={fr.backends.casadi.name}, "
        f"jax={fr.backends.jax.name}); "
        f"JAX policy types=({jax_platform}, {jax_allocator})"
    )

    numpy_target: fr.targets.PythonTarget[fr.NumpyArray] = fr.targets.PythonTarget(
        fr.backends.numpy
    )
    numpy_model: fr.CompiledModel[fr.NumpyArray] = compiler.compile(
        FirstOrderSystem.build("Root"), target=fr.targets.numpy
    )
    casadi_model = compiler.compile(
        FirstOrderSystem.build("Root"), target=fr.targets.casadi
    )
    jax_model: fr.CompiledModel[fr.JaxArray] = compiler.compile(
        FirstOrderSystem.build("Root"), target=fr.targets.jax
    )
    assert numpy_target.backend is fr.backends.numpy
    python_target_model: fr.CompiledModel[fr.NumpyArray] = compiler.compile(
        FirstOrderSystem.build("Root"), target=numpy_target
    )
    print(
        f"builtin targets: numpy={fr.targets.numpy.name}; "
        f"casadi={fr.targets.casadi.name}; "
        f"jax={fr.targets.jax.name}; PythonTarget backend={numpy_target.backend.name}"
    )
    show_model("numpy", numpy_model)
    show_model("PythonTarget[numpy]", python_target_model)
    show_model("casadi", casadi_model)
    show_model("jax", jax_model)
    first_report = casadi_model.compilation_report
    cached_model = compiler.compile(
        FirstOrderSystem.build("Root"), target=fr.targets.casadi
    )
    cached_report = cached_model.compilation_report
    if first_report is not None and cached_report is not None:
        cache_events = tuple(
            event for event in cached_report.events if event.status == "cache_hit"
        )
        print(f"重复编译的缓存命中事件：{len(cache_events)}")

    saved_path = output / "casadi-artifact"
    artifact = compiler.save(casadi_model, output_dir=saved_path)
    info = compiler.inspect(saved_path)
    restored = compiler.load(saved_path, target=fr.targets.casadi)
    restored_result = restored.discrete_fn(
        0.0,
        restored.x.build({"Root.plant::state": [1.0]}),
        restored.xd.build(),
        restored.u.build({"Root::command": [0.5]}),
        restored.p.default(),
    )
    print(
        f"保存并恢复：{artifact.path}; kind={info.artifact.kind}; "
        f"backend={info.backend}; target={info.target}; batch_size={info.batch_size}; "
        f"settings={info.settings}; y={restored_result.y}"
    )


def show_model[ArrayT](name: str, model: fr.CompiledModel[ArrayT]) -> None:
    x = model.x.build({"Root.plant::state": [1.0]})
    xd = model.xd.build()
    u = model.u.build({"Root::command": [0.5]})
    p = model.p.default()
    result = model.discrete_fn(0.0, x, xd, u, p)
    print(f"{name}: x_next={result.x_next}, y={result.y}")
    report = model.compilation_report
    if report is None:
        raise RuntimeError("Compiler.compile returned no compilation report")
    print(
        f"  report {report.operation} {report.name} -> {report.target}; "
        f"{len(report.events)} events in {report.total_seconds:.3f}s"
    )
    for event in report.events:
        print(
            f"  {event.stage}: {event.status}; {event.message}; "
            f"{event.elapsed_seconds}s; {event.details}"
        )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="演示 NumPy/CasADi/JAX 编译、进度报告、缓存和 artifact 恢复。"
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="保留编译缓存和 artifact 的目录；省略时使用并自动清理临时目录。",
    )
    args = parser.parse_args()
    if args.output is not None:
        args.output.mkdir(parents=True, exist_ok=True)
        run(args.output)
        return
    with TemporaryDirectory(prefix="flyruler-compile-") as directory:
        run(Path(directory))


if __name__ == "__main__":
    main()
