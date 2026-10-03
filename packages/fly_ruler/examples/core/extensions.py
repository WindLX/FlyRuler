"""通过公开 Backend 协议接入一组 NumPy 运行时操作。

运行：``python packages/fly_ruler/examples/core/extensions.py [--output 目录]``。
示例用公开 ``BackendGenerator`` 包装已有生成器，用独立的 ``RuntimeOps``
实现适配器，然后把它作为 ``PythonTarget`` 交给 ``Compiler``。编译结果提供
真实 artifact、变量布局与可调用函数；这些只读元数据在模型生命周期内读取。
预期：打印可分派的 artifact 角色、不含 BUILD_LOG 的提示、backend 名、
output=[1.25]、state-layout 行、artifact 路径、layout 文件路径与 runtime-zeros。
"""

from __future__ import annotations

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import fly_ruler_core as fr
import numpy as np

# 下面这批是扩展点所在的公开位置：计划对象、后端规格、工件与运行时协议。
from fly_ruler_core._core import PyCompiledPlan
from fly_ruler_core.backend_spec import BackendGenerator
from fly_ruler_core.basic import SO3Integrator
from fly_ruler_core.codegen import BackendProgram, ResourceMap
from fly_ruler_core.runtime.backend import BuildValue, NumpyArray
from fly_ruler_core.runtime.model import ModelDescription


class NumpyRuntimeAdapter:
    """给 NumPy 数组实现 Backend 所需的打包操作。"""

    # #region 06-extend-1
    # array 负责把外部传入的值按声明形状重建，形状不符立刻报错。
    @staticmethod
    def array(data: BuildValue[NumpyArray], shape: tuple[int, ...]) -> NumpyArray:
        value = np.asarray(data, dtype=np.float64)
        expected_size = int(np.prod(shape, dtype=np.int64))
        if value.size != expected_size:
            raise ValueError(
                f"expected {expected_size} values for shape {shape}, got {value.size}"
            )
        return value.reshape(shape)

    # zeros 用于分配初值缓冲，dtype 固定为 float64 以匹配 IR 精度。
    @staticmethod
    def zeros(shape: tuple[int, ...]) -> NumpyArray:
        return np.zeros(shape, dtype=np.float64)

    # #endregion 06-extend-1

    # 以下算子构成扁平的运行时布局：展平、重塑、切片、拼接都基于一维缓冲。
    @staticmethod
    def flatten(value: NumpyArray) -> NumpyArray:
        return value.reshape(-1)

    @staticmethod
    def reshape(value: NumpyArray, shape: tuple[int, ...]) -> NumpyArray:
        return value.reshape(shape)

    @staticmethod
    def slice(value: NumpyArray, start: int, stop: int) -> NumpyArray:
        return value[start:stop]

    @staticmethod
    def size(value: NumpyArray) -> int:
        return int(value.size)

    @staticmethod
    def concatenate(values: list[NumpyArray], axis: int = 0) -> NumpyArray:
        return np.concatenate(values, axis=axis)

    # to_numpy 是只读出口，copy=True 保证调用方拿不到内部缓冲的别名。
    @staticmethod
    def to_numpy(data: BuildValue[NumpyArray], *, copy: bool = True) -> NumpyArray:
        return np.array(data, dtype=np.float64, copy=copy)


class NumpyGeneratorAdapter:
    """保留标准 NumPy 代码生成语义的 BackendGenerator 适配层。"""

    # #region 06-extend-2
    # 适配层持有标准生成器，并在自己的方法里原样转发调用。
    def __init__(self, delegate: BackendGenerator[NumpyArray]) -> None:
        self._delegate = delegate

    # compile 的参数顺序必须与 BackendGenerator 协议完全一致。
    def compile(
        self,
        plan: PyCompiledPlan,
        description: ModelDescription,
        resource_map: ResourceMap | None = None,
        dt: float = 0.01,
        integrator: str = "euler",
        so3_integrator: SO3Integrator = "rkmk",
        prune_unused: bool = True,
    ) -> BackendProgram[NumpyArray]:
        return self._delegate.compile(
            plan,
            description,
            resource_map,
            dt,
            integrator,
            so3_integrator,
            prune_unused,
        )

    # restore 用于从已保存的源码重建，参数同样对齐协议签名。
    def restore(
        self,
        plan: PyCompiledPlan,
        description: ModelDescription,
        source_code: str,
        resource_map: ResourceMap | None = None,
        dt: float = 0.01,
        build_casadi_functions: bool = True,
        prune_unused: bool = True,
    ) -> BackendProgram[NumpyArray]:
        return self._delegate.restore(
            plan,
            description,
            source_code,
            resource_map,
            dt,
            build_casadi_functions,
            prune_unused,
        )

    # #endregion 06-extend-2


# #region 06-extend-3
def numpy_adapter_backend() -> fr.Backend[NumpyArray]:
    """创建包装公开 NumPy 生成器与自定义运行时操作的 backend。"""
    standard = fr.backends.numpy
    # 自定义 backend 只需给出名字、生成器工厂与运行时工厂三个部分。
    return fr.Backend(
        name="numpy-adapter",
        codegen_factory=lambda: NumpyGeneratorAdapter(standard.codegen_factory()),
        runtime_factory=lambda: NumpyRuntimeAdapter,
    )


# #endregion 06-extend-3


@fr.block
def Plant() -> None:
    # 一阶对象 state' = command - 2*state，输出是 state + command 的代数组合。
    command = fr.input("command", 1)
    state = fr.state("state", 1)
    fr.dynamics({state: command - 2.0 * state})
    fr.output("response", state + command)


@fr.system
def System() -> None:
    # 单输入单输出；系统层只做连接与导出。
    command = fr.input("command", 1)
    plant = Plant("plant")
    command >> plant.command
    fr.export(response=plant.response)


def run(output: Path) -> None:
    """用自定义 backend 编译，并检查 artifact 与布局元数据。"""
    output.mkdir(parents=True, exist_ok=True)
    # #region 06-extend-4
    backend = numpy_adapter_backend()
    # create_codegen 每次返回新生成器；这里断言类型以确认工厂链路生效。
    generator: BackendGenerator[NumpyArray] = backend.create_codegen()
    if not isinstance(generator, NumpyGeneratorAdapter):
        raise RuntimeError("Backend.create_codegen returned an unexpected generator")
    # 这些是可能存在的 artifact 角色，是否真的发布取决于目标后端能力。
    optional_roles = (
        fr.ArtifactFile.CONTINUOUS_FUNCTION,
        fr.ArtifactFile.DISCRETE_FUNCTION,
        fr.ArtifactFile.CONSTRAIN_FUNCTION,
        fr.ArtifactFile.GENERATED_C_SOURCE,
        fr.ArtifactFile.GENERATED_C_HEADER,
        fr.ArtifactFile.README,
        # #endregion 06-extend-4
        fr.ArtifactFile.CONFIGURE_LOG,
        fr.ArtifactFile.BUILD_LOG,
    )
    print(
        "可请求的 artifact 角色（按 target 能力选择；本例不假定它们存在）："
        + ", ".join(role.value for role in optional_roles)
    )
    compiler = fr.Compiler(
        # #region 06-extend-5
        # PythonTarget 把自定义 backend 包装成可编译目标。
        fr.CompilerSpec(
            artifact_dir=output / "artifacts",
            cache_policy="rebuild",
            prune_unused=True,
        )
    )
    model = compiler.compile(
        System.build("Root"), target=fr.targets.PythonTarget(backend)
    )
    artifact = model.artifact
    # 纯 Python 目标也应发布 artifact，否则后续无法读取布局文件。
    if artifact is None:
        # #endregion 06-extend-5
        raise RuntimeError("compiler did not publish the configured artifact")
    # PythonTarget 不产生原生构建日志，缺失是预期行为。
    try:
        artifact.file(fr.ArtifactFile.BUILD_LOG)
    except KeyError as error:
        print(f"当前 PythonTarget artifact 不含 BUILD_LOG：{error}")
    else:
        raise RuntimeError("PythonTarget unexpectedly published a native build log")

    # 初值 state=1.0、command=0.25，因此 response = 1.0 + 0.25 = 1.25。
    command = model.u.build({"Root::command": [0.25]})
    result = model.continuous_fn(
        0.0,
        model.x.build({"Root.plant::state": [1.0]}),
        model.xd.build(),
        command,
        model.p.build(),
    )
    print(f"backend={model.backend.name}")
    print(f"output={model.y.read(result.y, by='path')['Root::response']}")
    # layout_rows 描述每个状态在扁平缓冲中的起止下标，代码生成时据此切片。
    for row in model.x.layout_rows():
        print(f"state-layout={row.path} shape={row.dim} slice={row.start}:{row.stop}")
    print(f"artifact={artifact.path}")
    print(f"layout-file={artifact.file(fr.ArtifactFile.LAYOUT)}")
    # 通过 backend 直接分配数组，用来验证运行时工厂确实可用。
    print(f"runtime-zeros={backend.zeros((2,)).tolist()}")


def main() -> None:
    """解析参数，准备产物目录后运行扩展示例。"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="保留编译产物的目录")
    args = parser.parse_args()
    if args.output is not None:
        run(args.output)
        return
    # 省略 --output 时产物落在临时目录，退出即清理。
    with TemporaryDirectory(prefix="flyruler-extensions-") as directory:
        run(Path(directory))


if __name__ == "__main__":
    main()
