from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, Generic, TypeVar

if TYPE_CHECKING:
    from ..runtime.functions import CasadiFunctionSet, RuntimeFunctions

ArrayT = TypeVar("ArrayT")

type ResourceMap = Mapping[str, Mapping[str, object]]


@dataclass(frozen=True)
class BackendProgram(Generic[ArrayT]):
    source_code: str
    runtime_functions: RuntimeFunctions[ArrayT]
    casadi_functions: CasadiFunctionSet | None = None
