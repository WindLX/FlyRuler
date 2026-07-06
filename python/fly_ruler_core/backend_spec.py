"""Backend interface objects shared by compiler and runtime.

This module is intentionally dependency-light: it must not import runtime
packages, code generation packages, or optional numerical libraries.  It is
the stable boundary object used by ``backends.py``, ``compiler.py`` and the
compiled model runtime.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Generic, NoReturn, Protocol, TypeVar

if TYPE_CHECKING:
    from .codegen.backend import CodeGenBackend
else:
    CodeGenBackend = Any

ArrayT = TypeVar("ArrayT")


class RuntimeOps(Protocol[ArrayT]):
    """Flat-vector operations required by ``CompiledModel``."""

    @staticmethod
    def vector(data: Any) -> ArrayT: ...

    @staticmethod
    def matrix(data: Any) -> ArrayT: ...

    @staticmethod
    def zeros(shape: tuple[int, ...]) -> ArrayT: ...

    @staticmethod
    def flatten(x: ArrayT) -> ArrayT: ...

    @staticmethod
    def reshape(x: ArrayT, shape: tuple[int, ...]) -> ArrayT: ...

    @staticmethod
    def concatenate(arrays: list[ArrayT], axis: int = 0) -> ArrayT: ...


@dataclass(frozen=True)
class Backend(Generic[ArrayT]):
    """A matched codegen + runtime backend pair."""

    name: str
    codegen_factory: Callable[[], CodeGenBackend]
    runtime_factory: Callable[[], type[RuntimeOps[ArrayT]]]
    _runtime: RuntimeOps[ArrayT] | None = field(default=None, init=False, repr=False)

    @property
    def runtime(self) -> RuntimeOps[ArrayT]:
        runtime = self._runtime
        if runtime is None:
            runtime = self.runtime_factory()()
            object.__setattr__(self, "_runtime", runtime)
        return runtime

    def vector(self, data: Any) -> ArrayT:
        return self.runtime.vector(data)

    def matrix(self, data: Any) -> ArrayT:
        return self.runtime.matrix(data)

    def zeros(self, shape: tuple[int, ...]) -> ArrayT:
        return self.runtime.zeros(shape)

    def flatten(self, x: ArrayT) -> ArrayT:
        return self.runtime.flatten(x)

    def reshape(self, x: ArrayT, shape: tuple[int, ...]) -> ArrayT:
        return self.runtime.reshape(x, shape)

    def concatenate(self, arrays: list[ArrayT], axis: int = 0) -> ArrayT:
        return self.runtime.concatenate(arrays, axis=axis)

    def create_codegen(self) -> CodeGenBackend:
        return self.codegen_factory()


@dataclass(frozen=True)
class MissingBackend(Generic[ArrayT]):
    """Placeholder for an optional backend whose package is not installed."""

    name: str

    def _raise(self) -> NoReturn:
        raise ImportError(
            f"Backend '{self.name}' is not available. "
            f"Install it with 'pip install fly-ruler-core[{self.name}]'."
        )

    @property
    def runtime(self) -> RuntimeOps[ArrayT]:
        self._raise()

    def vector(self, data: Any) -> ArrayT:
        self._raise()

    def matrix(self, data: Any) -> ArrayT:
        self._raise()

    def zeros(self, shape: tuple[int, ...]) -> ArrayT:
        self._raise()

    def flatten(self, x: ArrayT) -> ArrayT:
        self._raise()

    def reshape(self, x: ArrayT, shape: tuple[int, ...]) -> ArrayT:
        self._raise()

    def concatenate(self, arrays: list[ArrayT], axis: int = 0) -> ArrayT:
        self._raise()

    def create_codegen(self) -> CodeGenBackend:
        self._raise()


__all__ = ["Backend", "MissingBackend", "RuntimeOps"]
