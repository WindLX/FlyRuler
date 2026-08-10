"""CasADi-derived native and source-project code generation."""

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
    """Generate a native module or standalone project from a CasADi model."""
    try:
        from .casadi.api import codegen as generate
    except ModuleNotFoundError as error:
        if error.name not in {"casadi", "pybind11"}:
            raise
        raise ImportError(
            "Code generation requires 'fly-ruler-core[casadi]'."
        ) from error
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
