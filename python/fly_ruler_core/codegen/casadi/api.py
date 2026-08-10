"""Public dispatch for CasADi second-stage code generation.

Backend compilation and second-stage code generation are deliberately separate:
the former turns SystemIR into an executable CasADi ``CompiledModel``; the latter
turns that fixed symbolic model into a native Python extension or a source
project. This module only validates that boundary and selects a target. Native
artifact lifecycle lives in :mod:`.native`; C++ and PX4 project lifecycle lives
in :mod:`.project`.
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
    """Generate one target from a CasADi backend artifact.

    Native inherits CasADi's operation capability and numerical semantics; it
    is not an independent FlyRuler backend. Rejecting other models here avoids
    scattering backend checks throughout the generators.
    """
    if model.backend is not fr.backends.casadi and model.backend.name != "casadi":
        raise TypeError("codegen() requires a CasADi CompiledModel.")
    match spec:
        case NativeCodegenSpec():
            return codegen_native(model, spec)
        case CppProjectCodegenSpec() | Px4ModuleCodegenSpec():
            return codegen_project(model, spec)
