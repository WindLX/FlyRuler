"""CasADi 第二阶段代码生成的公开分发入口。

后端编译与第二阶段代码生成刻意分开：前者把 SystemIR 变成可执行的 CasADi
`CompiledModel`，后者把这个固定的符号模型变成 native Python 扩展或源码工程。
本模块只校验这道边界并选择目标。native 的 artifact 生命周期在 `native` 中，
C++ 与 PX4 工程的生命周期在 `project` 中。
"""

from __future__ import annotations

from typing import overload

import fly_ruler_core as fr
from fly_ruler_core import CompiledModel
from fly_ruler_core.runtime.backend import CasadiArray

from .native import NativeArray, codegen_native
from .project import CodegenProject, codegen_project
from .spec import (
    CodegenSpec,
    CppProjectCodegenSpec,
    NativeCodegenSpec,
    Px4ModuleCodegenSpec,
)


@overload
def codegen(
    model: CompiledModel[CasadiArray], spec: NativeCodegenSpec
) -> CompiledModel[NativeArray]: ...


@overload
def codegen(
    model: CompiledModel[CasadiArray],
    spec: CppProjectCodegenSpec | Px4ModuleCodegenSpec,
) -> CodegenProject: ...


def codegen(
    model: CompiledModel[CasadiArray], spec: CodegenSpec
) -> CompiledModel[NativeArray] | CodegenProject:
    """从 CasADi 后端 artifact 生成一个目标产物。

    native 模块沿用 CasADi 的算子能力与数值语义，本身不构成独立的 FlyRuler
    后端。在这里拒绝其它后端的模型，可以避免后端校验散落到各个生成器里。

    Args:
        model: CasADi 后端的已编译模型。
        spec: 目标规格，决定生成 native 模块还是 C++/PX4 源码工程。

    Returns:
        native 目标返回可加载的扩展模块模型，工程目标返回 CodegenProject。

    Raises:
        TypeError: `model` 不是 CasADi 后端的编译产物。
    """
    if model.backend is not fr.backends.casadi and model.backend.name != "casadi":
        raise TypeError("codegen() requires a CasADi CompiledModel.")
    match spec:
        case NativeCodegenSpec():
            return codegen_native(model, spec)
        case CppProjectCodegenSpec() | Px4ModuleCodegenSpec():
            return codegen_project(model, spec)


__all__ = ["codegen"]
