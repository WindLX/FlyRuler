from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, TypeVar

from .backend_spec import Backend

ArrayT = TypeVar("ArrayT")


NameT = TypeVar("NameT", Literal["numpy"], Literal["jax"], Literal["casadi"])


@dataclass(frozen=True)
class _BuiltinTarget[NameT]:
    name: NameT


@dataclass(frozen=True)
class PythonTarget[ArrayT]:
    backend: Backend[ArrayT]


@dataclass(frozen=True)
class NativeTarget:
    build_type: Literal["Debug", "Release", "RelWithDebInfo", "MinSizeRel"] = "Release"

    def __post_init__(self) -> None:
        if self.build_type not in ("Debug", "Release", "RelWithDebInfo", "MinSizeRel"):
            raise ValueError(f"Unsupported native build type: {self.build_type!r}")


@dataclass(frozen=True)
class NativeBatchTarget:
    batch_size: int
    num_threads: int | None = None
    build_type: Literal["Debug", "Release", "RelWithDebInfo", "MinSizeRel"] = "Release"

    def __post_init__(self) -> None:
        if self.batch_size < 1:
            raise ValueError("NativeBatchTarget.batch_size must be at least 1.")
        if self.num_threads is not None and self.num_threads < 1:
            raise ValueError("NativeBatchTarget.num_threads must be at least 1.")
        if self.build_type not in ("Debug", "Release", "RelWithDebInfo", "MinSizeRel"):
            raise ValueError(f"Unsupported native build type: {self.build_type!r}")


@dataclass(frozen=True)
class CppTarget:
    project_name: str = "flyruler_model"


@dataclass(frozen=True)
class Px4Target:
    project_name: str = "flyruler_model"
    module_name: str = "flyruler_model"


numpy: _BuiltinTarget[Literal["numpy"]] = _BuiltinTarget("numpy")
jax: _BuiltinTarget[Literal["jax"]] = _BuiltinTarget("jax")
casadi: _BuiltinTarget[Literal["casadi"]] = _BuiltinTarget("casadi")

__all__ = [
    "numpy",
    "jax",
    "casadi",
    "PythonTarget",
    "NativeTarget",
    "NativeBatchTarget",
    "CppTarget",
    "Px4Target",
]
