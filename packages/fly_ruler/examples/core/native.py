"""显式编译并运行 scalar 与固定批量 native Python 扩展。

运行：``python native.py --native [--output 目录]``；省略 ``--native`` 时只打印帮助。
本机需要可用的 C++ 工具链，扩展编译在首次运行时完成。
预期：打印 native 后端信息（build_type、artifact、provenance、x_next、y）、
inspect 元信息、restored native x_next，以及批量视图与批量执行结果。
"""

from __future__ import annotations

import argparse
import zipfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from fly_ruler_core import (
    CompileOptions,
    ModelSettings,
    OperationContext,
    artifacts,
    compiler,
    runtime,
    targets,
)
from fly_ruler_core import api as fr
from fly_ruler_core.artifacts import ArtifactFile
from fly_ruler_core.model.target import TargetDescription, TargetKind

# BatchModel/NativeModel 是 convert 之后的具体模型类型，TargetKind 标识来源。
from fly_ruler_core.runtime import BatchModel, NativeModel


# 一阶衰减对象：state' = -0.4*state + command，用来验证 native 求值路径。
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
    # 系统层只做连接与导出。
    command = fr.input("command", (1,), unit="m/s^2")
    plant = DampedPlant("plant")
    command >> plant.command
    fr.export(position=plant.position)


@fr.block
def ResourceLookup() -> None:
    """固定多通道表用于展示资源部署；查询仍是普通输入。"""
    q = fr.input("q", 1)
    nodes = np.linspace(0, 1, 26)
    values = np.sin(nodes[:, None] + np.arange(64)[None, :] * 0.1)
    table = fr.resource.interpolator("table", [nodes], values)
    fr.output("value", table(q))


@fr.system
def ResourceSystem() -> None:
    """同一个声明可外置加载，也可无旁路文件部署。"""
    q = fr.input("q", 1)
    lookup = ResourceLookup("lookup")
    q >> lookup.q
    fr.export(value=lookup.value)


def run_resource_modes(context: OperationContext) -> None:
    """两种部署共用数学；输入和模型求值入口不增加资源参数。"""
    settings = ModelSettings()
    options = CompileOptions()
    program = compiler.prepare(
        ResourceSystem.build("Resources"), settings=settings, context=context
    )
    reference_program = compiler.compile(
        program, target=targets.casadi, options=options, context=context
    )
    reference = runtime.bind(reference_program)
    q = np.array([0.41])
    empty = np.empty(0)
    expected = reference.to_numpy(
        reference.continuous_fn(0.0, empty, empty, q, empty).y
    ).reshape(-1)
    # #region native-resources
    # 外置模式初始化时由 C++ 加载 NPZ；内嵌模式直接读取链接后的只读数据。
    for target in (
        targets.NativeTarget(resource_mode="external_npz"),
        targets.NativeTarget(resource_mode="embedded"),
    ):
        model_program = compiler.compile(
            reference.program, target=target, options=options, context=context
        )
        model = runtime.bind(model_program)
        actual = model.continuous_fn(0.0, empty, empty, q, empty).y
        np.testing.assert_allclose(actual, expected)
        print(f"resources: {target.resource_mode}; first channel={actual[0]:.8f}")
    # #endregion native-resources


def run(output: Path) -> None:
    """编译 CasADi 基准，再生成 scalar 和 batch native artifact。"""
    # 先用 CasADi 目标得到参考模型，native 转换以它为输入。
    cache_dir = output / "cache"
    settings = ModelSettings(integrator="rk4", dt=0.02)
    options = CompileOptions()
    context = OperationContext(
        store=cache_dir, cache="reuse", verbosity="summary", color=False
    )
    source = DampedSystem.build("Root")
    program = compiler.prepare(source, settings=settings, context=context)
    model_program = compiler.compile(
        program, target=targets.casadi, options=options, context=context
    )
    model = runtime.bind(model_program)
    # 初值 state=1.0、command=0.25；下面把数组转成 NumPy 供 native 函数消费。
    x = model.x.build({"Root.plant::state": [1.0]})
    xd = model.xd.build()
    u = model.u.build({"Root::command": [0.25]})
    p = model.p.default()

    # #region 05-codegen-1
    # NativeTarget 默认 denormal_mode="inherit"，保留实际执行线程的浮点环境。
    # 显式 FTZ/DAZ 与跨后端对照见同目录 subnormal.py。
    # Release 用于得到优化后的单样本算子。
    # 构建并发作用于多个 C 运算单元和包装层；默认不启用跨单元 LTO。
    context = replace(context, parallel_jobs=2, build_verbose=True, stream_output=True)
    native_build = targets.NativeBuildOptions()
    native_target = targets.NativeTarget(build_type="Release", build=native_build)
    scalar_program = compiler.compile(
        model.program, target=native_target, options=options, context=context
    )
    scalar = runtime.bind(scalar_program)
    assert isinstance(scalar, NativeModel)
    # provenance 记录这个模型从哪种目标转换而来，kind 应为 NATIVE。
    scalar_provenance: TargetDescription = scalar.target_program.description
    assert scalar_provenance.kind is TargetKind.NATIVE
    # native 入口只接受平坦 NumPy 数组，因此先展平再调用。
    numpy_x = model.to_numpy(x).reshape(-1)
    numpy_xd = model.to_numpy(xd).reshape(-1)
    numpy_u = model.to_numpy(u).reshape(-1)
    numpy_p = model.to_numpy(p).reshape(-1)
    scalar_result = scalar.discrete_fn(0.0, numpy_x, numpy_xd, numpy_u, numpy_p)
    np.testing.assert_allclose(
        scalar.observe_fn(0.0, numpy_x, numpy_xd, numpy_u, numpy_p), [1.0]
    )
    # #endregion 05-codegen-1
    print(
        f"native: backend={scalar.backend.name}; "
        f"target build_type={native_target.build_type}; "
        f"build jobs={context.parallel_jobs}, "
        f"generator={native_build.generator}, verbose={context.build_verbose}, "
        f"defines={dict(native_build.cmake_defines)}; "
        f"artifact={scalar.artifact}; "
        f"provenance={scalar_provenance.kind}/{scalar_provenance.backend}/"
        f"{scalar_provenance.key}/{scalar_provenance.batch_size}; "
        f"x_next={scalar_result.x_next}; "
        f"y={scalar_result.y}; runtime_files={scalar.artifact.files}"
    )
    if scalar.artifact is not None:
        # #region c-units
        # 源码归档包含精确的源清单、内部头文件和单份只读表；不是运行期依赖。
        archive = scalar.artifact.file(ArtifactFile.GENERATED_C_UNITS)
        with zipfile.ZipFile(archive) as bundle:
            print("C 编译单元：", bundle.namelist())
            assert "units/plan.json" in bundle.namelist()
        # #endregion c-units
        # inspect 读取落盘元信息，load 再从磁盘恢复一个可执行的 native 模型。
        info = artifacts.open(scalar.artifact.path).describe()
        print(
            f"native inspect: name={info['name']}; target={info['target']}; "
            f"settings={info['settings']}; files={scalar.artifact.files}"
        )
        restored_scalar = runtime.bind(scalar.artifact.path)
        assert isinstance(restored_scalar, NativeModel)
        # 恢复后的模型用同一组输入应给出与 scalar 相同的 x_next。
        restored_result = restored_scalar.discrete_fn(
            0.0, numpy_x, numpy_xd, numpy_u, numpy_p
        )
        print(f"restored native x_next={restored_result.x_next}")
        # #region native-concurrency
        # 两个实例共享已编译代码与固定资源，各有自己的可变工作区。
        # 调用期间不要从其他线程修改输入数组；各条轨迹独立保存返回状态。
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [
                pool.submit(
                    instance.discrete_fn,
                    0.0,
                    numpy_x.copy(),
                    numpy_xd.copy(),
                    numpy_u.copy(),
                    numpy_p.copy(),
                )
                for instance in (scalar, restored_scalar)
            ]
            for future in futures:
                np.testing.assert_allclose(future.result().x_next, scalar_result.x_next)
        # 同一实例的并发调用内部串行；大量同构样本也可使用下面的 batch 入口。
        # #endregion native-concurrency

    # #region 05-codegen-2
    # 批量目标一次算 4 个样本，num_threads=2 控制运行线程，build 复用编译设置。
    batch_size = 4
    batch_target = targets.NativeBatchTarget(
        batch_size=batch_size,
        num_threads=2,
        build_type="Release",
        build=native_build,
        resource_mode="external_npz",
    )
    batch_program = compiler.compile(
        model.program, target=batch_target, options=options, context=context
    )
    batch = runtime.bind(batch_program)
    assert isinstance(batch, BatchModel)
    assert batch.target_program.description.kind is TargetKind.NATIVE_BATCH
    # 批量状态下每一行是一个样本，因此形状是 (batch_size, 1)。
    batch_x = batch.x.build(
        {"Root.plant::state": np.array([[1.0], [0.5], [0.0], [-0.5]])}
    )
    batch_xd = batch.xd.build()
    # 输入广播到全部样本，command 全为 0.25。
    batch_u = batch.u.build({"Root::command": np.full((batch_size, 1), 0.25)})
    batch_p = batch.p.default()
    # #endregion 05-codegen-2
    # 变量视图提供布局查询：info 给形状与切片，read 把缓冲还原成命名结果。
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
    # 批量执行一次性推进全部样本，x_next 与 y 保留批量维。
    batch_result = batch.discrete_fn(
        0.0,
        batch_x,
        batch_xd,
        batch_u,
        batch_p,
    )
    observed = batch.observe_fn(
        0.0, batch.x.build(), batch.xd.build(), batch.u.build(), batch.p.default()
    )
    assert observed.shape == (batch.batch_size, batch.n_y)
    print(
        f"native batch: configured={batch.batch_size}; target="
        f"({batch_target.batch_size}, {batch_target.num_threads}, "
        f"{batch_target.build_type}); "
        f"backend={batch.backend.name}; "
        f"target={batch.target_program.description.kind}; "
        f"state_shape={batch_result.x_next.shape}; "
        f"output_shape={batch_result.y.shape}; report={batch.compilation_report}; "
        f"description={batch.description}; effects={batch.effects}; "
        f"settings={batch.settings}; provenance={batch.target_program.description}; "
        f"state_pairs={batch.state_pairs}; functions={batch.functions}; "
        f"continuous_fn={batch.continuous_fn}; discrete_fn={batch.discrete_fn}; "
        f"constrain_fn={batch.constrain_fn}; "
        f"target={batch.target_program.description}; "
        f"artifact={batch.artifact}; n_x={batch.n_x}; n_xdot={batch.n_xdot}; "
        f"n_xd={batch.n_xd}; n_u={batch.n_u}; n_p={batch.n_p}; "
        f"n_y={batch.n_y}; n_e={batch.n_e}; xdot={batch.xdot}; y={batch.y}; "
        f"xd={batch.xd}; u={batch.u}; p={batch.p}; default p={batch.p.default()}"
    )


def main() -> None:
    """解析参数；未显式给出 --native 时只打印帮助，不触发本机编译。"""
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
        run_resource_modes(OperationContext(store=args.output / "cache"))
        return
    with TemporaryDirectory(prefix="flyruler-native-example-") as directory:
        run(Path(directory))
        run_resource_modes(OperationContext(store=Path(directory) / "cache"))


if __name__ == "__main__":
    main()
