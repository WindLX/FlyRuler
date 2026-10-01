"""从 CasADi 模型生成 native 模块或独立源码工程的公开入口。"""

from __future__ import annotations

from typing import TYPE_CHECKING, overload

from .casadi.project import CodegenProject
from .casadi.spec import (
    CodegenSpec,
    CppProjectCodegenSpec,
    NativeCodegenSpec,
    Px4ModuleCodegenSpec,
)
from .errors import BackendCapabilityError

if TYPE_CHECKING:
    import numpy as np
    from numpy.typing import NDArray

    from ..runtime import CompiledModel
    from ..runtime.backend import CasadiArray


@overload
def codegen(
    model: CompiledModel[CasadiArray], spec: NativeCodegenSpec
) -> CompiledModel[NDArray[np.float64]]: ...


@overload
def codegen(
    model: CompiledModel[CasadiArray],
    spec: CppProjectCodegenSpec | Px4ModuleCodegenSpec,
) -> CodegenProject: ...


def codegen(model: CompiledModel[CasadiArray], spec: CodegenSpec) -> object:
    """按代码生成规格产出 native 模块或可独立构建的源码工程。

    Args:
        model: 已完成第一阶段编译、带持久化 artifact 的 CasADi 模型。
        spec: 代码生成规格，决定产物是 native 模块、C++ 工程还是 PX4 模块。

    Returns:
        生成 native 模块时返回 NumPy 模型；生成源码工程时返回
        CodegenProject。具体返回类型由 `spec` 的重载决定。

    Raises:
        ImportError: 当前环境缺少 `casadi` 或 `pybind11`。
    """
    try:
        from .casadi.api import codegen as generate
    except ModuleNotFoundError as error:
        if error.name not in {"casadi", "pybind11"}:
            raise
        raise ImportError("Code generation requires 'fly-ruler'.") from error
    return generate(model, spec)


__all__ = [
    "BackendCapabilityError",
    "CodegenProject",
    "CodegenSpec",
    "CppProjectCodegenSpec",
    "NativeCodegenSpec",
    "Px4ModuleCodegenSpec",
    "codegen",
]
