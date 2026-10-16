"""三后端编译、缓存、进度报告与 artifact 保存/恢复的完整生命周期。

运行：``python packages/fly_ruler/examples/core/compile.py [--output 目录]``。
预期：先打印 JAX 运行时策略与公开类型别名，再依次用 NumPy、PythonTarget[numpy]、
CasADi 和 JAX 执行同一步离散更新；随后重复编译 CasADi 目标应全部命中缓存；
接着用同一份 IR 对照开启与关闭 ``prune_unused`` 的优化报告与生成源码；
最后保存 artifact、inspect 元信息、load 回来后重新求值。
"""

from __future__ import annotations

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TypeVar

import fly_ruler_core as fr

# 下面这批从子模块直接导入的名字，用来验证「子模块入口」与「顶层入口」是同一个对象。
from fly_ruler_core.compiler import Compiler as CompilerModuleExport
from fly_ruler_core.compiler import CompilerSpec as CompilerSpecModuleExport
from fly_ruler_core.jax_runtime import JaxAllocator, JaxPlatform
from fly_ruler_core.jax_runtime import (
    configure_jax_runtime as configure_jax_module_export,
)
from fly_ruler_core.progress import CompilationEvent as CompilationEventModuleExport
from fly_ruler_core.progress import CompilationReport as CompilationReportModuleExport

ArrayT = TypeVar("ArrayT")


# 被控对象是一阶线性系统：state' = -gain*state + command，gain 默认 2.0。
@fr.block
def FirstOrderPlant() -> None:
    """一阶系统用来观察不同后端的同一离散步。"""
    command = fr.input("command", (1,), description="外部控制输入")
    state = fr.state("state", (1,), unit="m", description="连续状态")
    gain = fr.param("gain", default=2.0, description="衰减系数")
    fr.output("measurement", state, unit="m")
    # 未导出的探测支路不会进入生成的 backend 程序；report 会记录裁切路径。
    fr.output("unused_probe", fr.math.exp(fr.math.sin(command)))
    fr.dynamics({state: -gain * state + command})


@fr.system
def FirstOrderSystem() -> None:
    """暴露单输入与植物观测量。"""
    # 系统层只做连接与导出，保证四个目标看到完全相同的 IR。
    command = fr.input("command", (1,), unit="m/s")
    plant = FirstOrderPlant("plant")
    command >> plant.command
    fr.export(measurement=plant.measurement)


def run(output: Path) -> None:
    """编译三种公开 Python 后端并检查保存产物可恢复。"""
    # JAX 运行时策略必须在任何 JAX 编译发生之前配置一次。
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
    # 这些 Literal 别名是公开的类型契约；下面用赋值与断言固定它们可以接受的取值。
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
    # 子模块入口与顶层入口必须是同一个对象，避免出现两套互不兼容的类型。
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
    # #region 03-compile-1
    # 编译规格集中描述积分器、步长、缓存目录与日志级别，四个目标共用同一份。
    spec = fr.CompilerSpec(
        integrator="rk4",
        dt=0.02,
        artifact_dir=output / "cache",
        cache_policy="reuse",
        prune_unused=True,
        verbosity=verbosity,
        color=False,
    )
    compiler = fr.Compiler(spec)
    # #endregion 03-compile-1
    print(
        f"规格：integrator={compiler.spec.integrator}, dt={compiler.spec.dt}, "
        f"artifact_dir={compiler.spec.artifact_dir}; "
        f"cache={compiler.spec.cache_policy}; "
        f"prune_unused={compiler.spec.prune_unused}; "
        f"color={compiler.spec.color}; verbosity={compiler.spec.verbosity}; "
        f"SO3 integrator={compiler.spec.so3_integrator}; "
        f"backends=(numpy={fr.backends.numpy.name}, casadi={fr.backends.casadi.name}, "
        f"jax={fr.backends.jax.name}); "
        f"JAX policy types=({jax_platform}, {jax_allocator})"
    )

    # PythonTarget 把后端对象包装成可编译目标，用于演示自定义目标的写法。
    numpy_target: fr.targets.PythonTarget[fr.NumpyArray] = fr.targets.PythonTarget(
        fr.backends.numpy
    )
    # #region 03-compile-2
    # 三个内置目标各编译一份；JAX 目标的数组类型是 JaxArray，与 NumPy 不同。
    numpy_model: fr.CompiledModel[fr.NumpyArray] = compiler.compile(
        FirstOrderSystem.build("Root"), target=fr.targets.numpy
    )
    casadi_model = compiler.compile(
        FirstOrderSystem.build("Root"), target=fr.targets.casadi
    )
    jax_model: fr.CompiledModel[fr.JaxArray] = compiler.compile(
        FirstOrderSystem.build("Root"), target=fr.targets.jax
    )
    # #endregion 03-compile-2
    assert numpy_target.backend is fr.backends.numpy
    # 同一个 IR 再交给 PythonTarget[numpy] 编译，结果应与内置 numpy 目标一致。
    python_target_model: fr.CompiledModel[fr.NumpyArray] = compiler.compile(
        FirstOrderSystem.build("Root"), target=numpy_target
    )
    print(
        f"builtin targets: numpy={fr.targets.numpy.name}; "
        f"casadi={fr.targets.casadi.name}; "
        f"jax={fr.targets.jax.name}; PythonTarget backend={numpy_target.backend.name}"
    )
    # 四个模型执行同一步离散更新，初值与参数相同，输出应逐位一致。
    show_model("numpy", numpy_model)
    show_model("PythonTarget[numpy]", python_target_model)
    show_model("casadi", casadi_model)
    show_model("jax", jax_model)
    # #region 03-compile-3
    # 重复编译同一目标；第二次应从缓存恢复，事件里出现 cache_hit。
    first_report = casadi_model.compilation_report
    cached_model = compiler.compile(
        FirstOrderSystem.build("Root"), target=fr.targets.casadi
    )
    cached_report = cached_model.compilation_report
    # 进度报告可能为空，缺失时跳过缓存统计而不是静默假定命中。
    if first_report is not None and cached_report is not None:
        cache_events = tuple(
            event for event in cached_report.events if event.status == "cache_hit"
        )
        print(f"重复编译的缓存命中事件：{len(cache_events)}")
    # #endregion 03-compile-3

    # #region 03-compile-4
    # save 落盘模型与资源，inspect 读出元信息，load 从磁盘恢复可执行模型。
    saved_path = output / "casadi-artifact"
    artifact = compiler.save(casadi_model, output_dir=saved_path)
    info = compiler.inspect(saved_path)
    restored = compiler.load(saved_path, target=fr.targets.casadi)
    # 恢复后的模型用同一组初值再走一步，y 应与原模型完全一致。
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
    # #endregion 03-compile-4

    # #region 03-compile-5
    # 同一份 IR 关掉依赖裁切再编一次，对照优化报告与生成源码的差别。
    unpruned_compiler = fr.Compiler(
        fr.CompilerSpec(
            integrator="rk4",
            dt=0.02,
            artifact_dir=output / "cache-unpruned",
            cache_policy="rebuild",
            prune_unused=False,
            color=False,
        )
    )
    unpruned_model = unpruned_compiler.compile(
        FirstOrderSystem.build("Root"), target=fr.targets.casadi
    )
    pruned_report = casadi_model.optimization
    unpruned_report = unpruned_model.optimization
    print(
        f"裁切开关：enabled={pruned_report.enabled} -> {unpruned_report.enabled}; "
        f"removed_branches={len(pruned_report.removed_branches)} -> "
        f"{len(unpruned_report.removed_branches)}"
    )
    # 两个报告的入口顺序相同，可以逐项对照裁剪前后的表达式根数量。
    for pruned_entry, unpruned_entry in zip(
        pruned_report.entries, unpruned_report.entries, strict=True
    ):
        print(
            f"入口 {pruned_entry.entry}: 保留根 {pruned_entry.retained}/"
            f"{pruned_entry.total} -> {unpruned_entry.retained}/{unpruned_entry.total}"
        )
    for branch in pruned_report.removed_branches:
        print(f"被裁切的根 {branch.path}：{branch.reason}")
    # 裁切减少实际计算；函数封装和策略报告也占源码空间，字节数不作为根数的代理。
    pruned_source = casadi_model.inspect.sources[casadi_model.backend.name]
    unpruned_source = unpruned_model.inspect.sources[unpruned_model.backend.name]
    print(f"生成源码长度：pruned={len(pruned_source)}，unpruned={len(unpruned_source)}")
    assert pruned_report.removed_branches
    assert sum(e.retained for e in pruned_report.entries) < sum(
        e.retained for e in unpruned_report.entries
    )
    # observe 始终只保留输出闭包；关闭可选裁切不扩大它的纯观测契约。
    assert all(
        e.retained == e.total for e in unpruned_report.entries if e.entry != "observe"
    )
    # #endregion 03-compile-5


def show_model[ArrayT](name: str, model: fr.CompiledModel[ArrayT]) -> None:
    """执行一步离散更新，并把编译报告的每个事件打印出来。"""
    # 初值 state=1.0、command=0.5，gain 取默认 2.0。
    x = model.x.build({"Root.plant::state": [1.0]})
    xd = model.xd.build()
    u = model.u.build({"Root::command": [0.5]})
    p = model.p.default()
    result = model.discrete_fn(0.0, x, xd, u, p)
    print(f"{name}: x_next={result.x_next}, y={result.y}")
    report = model.compilation_report
    optimization = model.optimization
    entry_counts = [
        (entry.entry, entry.total, entry.retained) for entry in optimization.entries
    ]
    print(
        f"  pruning enabled={optimization.enabled}; "
        f"removed_branches={len(optimization.removed_branches)}; "
        f"entries={entry_counts}"
    )
    for branch in optimization.removed_branches:
        print(f"  pruned {branch.path}: {branch.reason}")
    # 报告只在启用了进度上报的后端生成；缺失时报错，避免悄悄少打信息。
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
    """解析参数，准备产物目录后运行完整流程。"""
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
    # 省略 --output 时产物落在临时目录，退出即清理。
    with TemporaryDirectory(prefix="flyruler-compile-") as directory:
        run(Path(directory))


if __name__ == "__main__":
    main()
