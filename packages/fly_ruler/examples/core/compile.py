"""三后端编译、缓存、进度报告与 artifact 保存/恢复的完整生命周期。

运行：``python packages/fly_ruler/examples/core/compile.py [--output 目录]``。
预期：先打印 JAX 运行时策略，再依次用 NumPy、PythonTarget[numpy]、
CasADi 和 JAX 执行同一步离散更新；随后重复编译 CasADi 目标查看缓存命中；
接着用同一份 IR 对照开启与关闭 ``prune_unused`` 的优化报告与生成源码；
最后保存 artifact、inspect 元信息、load 回来后重新求值。
"""

from __future__ import annotations

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TypeVar

import fly_ruler_core as fr
import numpy as np
from fly_ruler_core import backends
from fly_ruler_core.artifacts import ArtifactFile
from fly_ruler_core.runtime.jax_config import (
    JaxAllocator,
    JaxPlatform,
    JaxRuntimePolicy,
    configure_jax_runtime,
)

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
    runtime_policy = JaxRuntimePolicy(
        platforms=(jax_platform,),
        preallocate=False,
        memory_fraction=None,
        allocator=jax_allocator,
        enable_x64=True,
    )
    configure_jax_runtime(runtime_policy)
    print(
        f"JAX policy: platforms={runtime_policy.platforms}; "
        f"preallocate={runtime_policy.preallocate}; "
        f"memory_fraction={runtime_policy.memory_fraction}; "
        f"allocator={runtime_policy.allocator}; enable_x64={runtime_policy.enable_x64}"
    )
    # #region 03-compile-1
    # 数值设置属于模型；裁切属于生成；目录与日志只属于本次操作。
    settings = fr.ModelSettings(dt=0.02, integrator="rk4", so3_integrator="rkmk")
    options = fr.CompileOptions(prune_unused=True)
    context = fr.OperationContext(
        store=output / "cache", verbosity="detailed", color=False
    )
    program = fr.compiler.prepare(
        FirstOrderSystem.build("Root"), settings=settings, context=context
    )
    # #endregion 03-compile-1
    # PythonTarget 把后端对象包装成可编译目标，用于演示自定义目标的写法。
    numpy_target: fr.targets.PythonTarget[fr.runtime.NumpyArray] = (
        fr.targets.PythonTarget(backends.numpy)
    )
    # #region 03-compile-2
    # 三个内置目标各编译一份；JAX 目标的数组类型是 JaxArray，与 NumPy 不同。
    numpy_target_program = fr.compiler.compile(
        program, target=fr.targets.numpy, options=options, context=context
    )
    numpy_model: fr.runtime.RuntimeInstance[fr.runtime.NumpyArray] = fr.runtime.bind(
        numpy_target_program
    )
    casadi_target_program = fr.compiler.compile(
        program, target=fr.targets.casadi, options=options, context=context
    )
    casadi_model = fr.runtime.bind(casadi_target_program)
    jax_target_program = fr.compiler.compile(
        program, target=fr.targets.jax, options=options, context=context
    )
    jax_model: fr.runtime.RuntimeInstance[fr.runtime.JaxArray] = fr.runtime.bind(
        jax_target_program
    )
    # #endregion 03-compile-2
    assert numpy_target.backend is backends.numpy
    # 同一个 IR 再交给 PythonTarget[numpy] 编译，结果应与内置 numpy 目标一致。
    python_target_program = fr.compiler.compile(
        program, target=numpy_target, options=options, context=context
    )
    python_target_model: fr.runtime.RuntimeInstance[fr.runtime.NumpyArray] = (
        fr.runtime.bind(python_target_program)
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
    cached_target_program = fr.compiler.compile(
        program, target=fr.targets.casadi, options=options, context=context
    )
    cached_model = fr.runtime.bind(cached_target_program)
    cached_report = cached_model.compilation_report
    # 进度报告可能为空，缺失时跳过缓存统计而不是静默假定命中。
    if first_report is not None and cached_report is not None:
        cache_events = tuple(
            event for event in cached_report.events if event.status == "cache_hit"
        )
        print(f"重复编译的缓存命中事件：{len(cache_events)}")
    # #endregion 03-compile-3

    # #region 03-compile-4
    # save 保存目标及模型依赖闭包；open 只读描述；runtime.bind 只绑定已有目标。
    saved_path = output / "casadi-artifact"
    artifact = fr.artifacts.save(casadi_model.target_program, output_dir=saved_path)
    reader = fr.artifacts.open(artifact)
    info = reader.describe()
    assert info.target.target == "python"
    restored = fr.runtime.bind(saved_path)
    assert isinstance(restored, fr.runtime.CasadiModel)
    # 恢复后的模型用同一组初值再走一步，y 应与原模型完全一致。
    restored_result = restored.discrete_fn(
        0.0,
        restored.x.build({"Root.plant::state": [1.0]}),
        restored.xd.build(),
        restored.u.build({"Root::command": [0.5]}),
        restored.p.default(),
    )
    print(
        f"保存并恢复：{artifact}; kind={reader.kind}; "
        f"target={info.target.target}/{info.target.backend}; "
        f"dt={info.settings.dt} s; y={restored_result.y}"
    )
    # #endregion 03-compile-4

    # #region 03-compile-5
    # 同一份 IR 关掉依赖裁切再编一次，对照优化报告与生成源码的差别。
    unpruned_options = fr.CompileOptions(prune_unused=False)
    unpruned_context = fr.OperationContext(
        store=output / "cache-unpruned", cache="refresh", color=False
    )
    unpruned_target_program = fr.compiler.compile(
        program,
        target=fr.targets.casadi,
        options=unpruned_options,
        context=unpruned_context,
    )
    unpruned_model = fr.runtime.bind(unpruned_target_program)
    pruned_report = casadi_model.optimization
    unpruned_report = unpruned_model.optimization
    print(
        f"裁切开关：enabled={pruned_report.enabled} -> {unpruned_report.enabled}; "
        f"removed_roots={len(pruned_report.removed_roots)} -> "
        f"{len(unpruned_report.removed_roots)}"
    )
    # 两个报告的入口顺序相同，可以逐项对照裁剪前后的表达式根数量。
    for pruned_entry, unpruned_entry in zip(
        pruned_report.entries, unpruned_report.entries, strict=True
    ):
        print(
            f"入口 {pruned_entry.entry}: 保留根 {pruned_entry.retained}/"
            f"{pruned_entry.total} -> {unpruned_entry.retained}/{unpruned_entry.total}"
        )
    for root in pruned_report.removed_roots:
        print(f"移除的根 {root.path} ({root.kind})：未被任何执行入口保留")
    # 裁切减少实际计算；函数封装和策略报告也占源码空间，字节数不作为根数的代理。
    pruned_source = casadi_model.artifact.file(ArtifactFile.BACKEND_SOURCE).read_text(
        encoding="utf-8"
    )
    unpruned_source = unpruned_model.artifact.file(
        ArtifactFile.BACKEND_SOURCE
    ).read_text(encoding="utf-8")
    print(f"生成源码长度：pruned={len(pruned_source)}，unpruned={len(unpruned_source)}")
    assert pruned_report.removed_roots
    assert sum(e.retained for e in pruned_report.entries) < sum(
        e.retained for e in unpruned_report.entries
    )
    # observe 始终只保留输出闭包；关闭可选裁切不扩大它的纯观测契约。
    assert all(
        e.retained == e.total for e in unpruned_report.entries if e.entry != "observe"
    )
    # #endregion 03-compile-5


def show_model[ArrayT](name: str, model: fr.runtime.RuntimeInstance[ArrayT]) -> None:
    """执行一步离散更新，并把编译报告的每个事件打印出来。"""
    # 初值 state=1.0、command=0.5，gain 取默认 2.0。
    x = model.x.build({"Root.plant::state": [1.0]})
    xd = model.xd.build()
    u = model.u.build({"Root::command": [0.5]})
    p = model.p.default()
    result = model.discrete_fn(0.0, x, xd, u, p)
    # 一阶仿射方程可移到平衡点 0.25；RK4 的放大因子是四阶指数多项式。
    z = -2.0 * 0.02
    expected = 0.25 + 0.75 * (1 + z + z**2 / 2 + z**3 / 6 + z**4 / 24)
    np.testing.assert_allclose(model.to_numpy(result.x_next).reshape(-1), [expected])
    np.testing.assert_allclose(model.to_numpy(result.y).reshape(-1), [expected])
    print(f"{name}: x_next={result.x_next}, y={result.y}")
    report = model.compilation_report
    optimization = model.optimization
    entry_counts = [
        (entry.entry, entry.total, entry.retained) for entry in optimization.entries
    ]
    print(
        f"  pruning enabled={optimization.enabled}; "
        f"removed_roots={len(optimization.removed_roots)}; "
        f"entries={entry_counts}"
    )
    for root in optimization.removed_roots:
        print(f"  pruned {root.path} ({root.kind}): 未被任何执行入口保留")
    # 报告只在启用了进度上报的后端生成；缺失时报错，避免悄悄少打信息。
    if report is None:
        raise RuntimeError("compiler.compile returned no compilation report")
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
