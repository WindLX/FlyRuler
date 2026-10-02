"""通过公开 Backend 协议接入一组 NumPy 运行时操作。

运行：``python packages/fly_ruler/examples/core/extensions.py [--output 目录]``。
示例用公开 ``BackendGenerator`` 包装已有生成器，用独立的 ``RuntimeOps``
实现适配器，然后把它作为 ``PythonTarget`` 交给 ``Compiler``。编译结果提供
真实 artifact、变量布局与可调用函数；这些只读元数据在模型生命周期内读取。
"""

from __future__ import annotations

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import fly_ruler_core as fr
import numpy as np
from fly_ruler_core._core import PyCompiledPlan
from fly_ruler_core.backend_spec import BackendGenerator
from fly_ruler_core.basic import SO3Integrator
from fly_ruler_core.codegen import BackendProgram, ResourceMap
from fly_ruler_core.runtime.backend import BuildValue, NumpyArray
from fly_ruler_core.runtime.model import ModelDescription


class NumpyRuntimeAdapter:
    """给 NumPy 数组实现 Backend 所需的打包操作。"""

    @staticmethod
    def array(data: BuildValue[NumpyArray], shape: tuple[int, ...]) -> NumpyArray:
        value = np.asarray(data, dtype=np.float64)
        expected_size = int(np.prod(shape, dtype=np.int64))
        if value.size != expected_size:
            raise ValueError(
                f"expected {expected_size} values for shape {shape}, got {value.size}"
            )
        return value.reshape(shape)

    @staticmethod
    def zeros(shape: tuple[int, ...]) -> NumpyArray:
        return np.zeros(shape, dtype=np.float64)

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

    @staticmethod
    def to_numpy(data: BuildValue[NumpyArray], *, copy: bool = True) -> NumpyArray:
        return np.array(data, dtype=np.float64, copy=copy)


class NumpyGeneratorAdapter:
    """保留标准 NumPy 代码生成语义的 BackendGenerator 适配层。"""

    def __init__(self, delegate: BackendGenerator[NumpyArray]) -> None:
        self._delegate = delegate

    def compile(
        self,
        plan: PyCompiledPlan,
        description: ModelDescription,
        resource_map: ResourceMap | None = None,
        dt: float = 0.01,
        integrator: str = "euler",
        so3_integrator: SO3Integrator = "rkmk",
    ) -> BackendProgram[NumpyArray]:
        return self._delegate.compile(
            plan,
            description,
            resource_map,
            dt,
            integrator,
            so3_integrator,
        )

    def restore(
        self,
        plan: PyCompiledPlan,
        description: ModelDescription,
        source_code: str,
        resource_map: ResourceMap | None = None,
        dt: float = 0.01,
        build_casadi_functions: bool = True,
    ) -> BackendProgram[NumpyArray]:
        return self._delegate.restore(
            plan,
            description,
            source_code,
            resource_map,
            dt,
            build_casadi_functions,
        )


def numpy_adapter_backend() -> fr.Backend[NumpyArray]:
    """创建包装公开 NumPy 生成器与自定义运行时操作的 backend。"""
    standard = fr.backends.numpy
    return fr.Backend(
        name="numpy-adapter",
        codegen_factory=lambda: NumpyGeneratorAdapter(standard.codegen_factory()),
        runtime_factory=lambda: NumpyRuntimeAdapter,
    )


@fr.block
def Plant() -> None:
    command = fr.input("command", 1)
    state = fr.state("state", 1)
    fr.dynamics({state: command - 2.0 * state})
    fr.output("response", state + command)


@fr.system
def System() -> None:
    command = fr.input("command", 1)
    plant = Plant("plant")
    command >> plant.command
    fr.export(response=plant.response)


def run(output: Path) -> None:
    output.mkdir(parents=True, exist_ok=True)
    backend = numpy_adapter_backend()
    generator: BackendGenerator[NumpyArray] = backend.create_codegen()
    if not isinstance(generator, NumpyGeneratorAdapter):
        raise RuntimeError("Backend.create_codegen returned an unexpected generator")
    optional_roles = (
        fr.ArtifactFile.CONTINUOUS_FUNCTION,
        fr.ArtifactFile.DISCRETE_FUNCTION,
        fr.ArtifactFile.CONSTRAIN_FUNCTION,
        fr.ArtifactFile.GENERATED_C_SOURCE,
        fr.ArtifactFile.GENERATED_C_HEADER,
        fr.ArtifactFile.README,
        fr.ArtifactFile.CONFIGURE_LOG,
        fr.ArtifactFile.BUILD_LOG,
    )
    print(
        "可请求的 artifact 角色（按 target 能力选择；本例不假定它们存在）："
        + ", ".join(role.value for role in optional_roles)
    )
    compiler = fr.Compiler(
        fr.CompilerSpec(artifact_dir=output / "artifacts", cache_policy="rebuild")
    )
    model = compiler.compile(
        System.build("Root"), target=fr.targets.PythonTarget(backend)
    )
    artifact = model.artifact
    if artifact is None:
        raise RuntimeError("compiler did not publish the configured artifact")
    try:
        artifact.file(fr.ArtifactFile.BUILD_LOG)
    except KeyError as error:
        print(f"当前 PythonTarget artifact 不含 BUILD_LOG：{error}")
    else:
        raise RuntimeError("PythonTarget unexpectedly published a native build log")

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
    for row in model.x.layout_rows():
        print(f"state-layout={row.path} shape={row.dim} slice={row.start}:{row.stop}")
    print(f"artifact={artifact.path}")
    print(f"layout-file={artifact.file(fr.ArtifactFile.LAYOUT)}")
    print(f"runtime-zeros={backend.zeros((2,)).tolist()}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="保留编译产物的目录")
    args = parser.parse_args()
    if args.output is not None:
        run(args.output)
        return
    with TemporaryDirectory(prefix="flyruler-extensions-") as directory:
        run(Path(directory))


if __name__ == "__main__":
    main()
