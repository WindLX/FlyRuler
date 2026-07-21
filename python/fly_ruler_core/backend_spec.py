"""Typed boundary joining one generator dialect with one runtime array ABI.

This module is intentionally dependency-light: it imports neither optional
numerical libraries nor concrete generator implementations. ``backends.py``
constructs a :class:`Backend` from two lazy factories, Compiler asks it for a
generator, and VariableView delegates flat-vector packing to its runtime side.
Keeping those factories together prevents a CasADi-generated module from being
paired accidentally with NumPy's matrix conversion rules.

``MissingBackend`` preserves importability of the public namespace when an
extra is absent, but it is not a fallback backend. Every operation raises an
installation error immediately; FlyRuler never changes numerical semantics by
silently selecting another backend.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Generic, NoReturn, Protocol, TypeVar

from ._core import PyCompiledPlan
from .artifacts import GeneratedModule, ResourceMap
from .basic import SO3Integrator

ArrayT = TypeVar("ArrayT")


class BackendGenerator(Protocol):
    """Internal compiler boundary implemented by Python module generators."""

    def compile(
        self,
        plan: PyCompiledPlan,
        resource_map: ResourceMap | None = None,
        dt: float = 0.01,
        integrator: str = "euler",
        so3_integrator: SO3Integrator = "rkmk",
    ) -> GeneratedModule[object]: ...

    def restore(
        self,
        plan: PyCompiledPlan,
        source_code: str,
        resource_map: ResourceMap | None = None,
    ) -> GeneratedModule[object]: ...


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
    codegen_factory: Callable[[], BackendGenerator]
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

    def create_codegen(self) -> BackendGenerator:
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

    def create_codegen(self) -> BackendGenerator:
        self._raise()


__all__ = ["Backend", "BackendGenerator", "MissingBackend", "RuntimeOps"]
