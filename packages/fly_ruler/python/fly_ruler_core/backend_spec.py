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
from typing import TYPE_CHECKING, Generic, NoReturn, Protocol, TypeVar

from ._core import PyCompiledPlan
from .artifacts import GeneratedModule, ResourceMap
from .basic import SO3Integrator

ArrayT = TypeVar("ArrayT")

if TYPE_CHECKING:
    from .runtime.backend import BuildValue, NumpyArray


class BackendGenerator(Protocol[ArrayT]):
    """Internal compiler boundary implemented by Python module generators."""

    def compile(
        self,
        plan: PyCompiledPlan,
        resource_map: ResourceMap | None = None,
        dt: float = 0.01,
        integrator: str = "euler",
        so3_integrator: SO3Integrator = "rkmk",
    ) -> GeneratedModule[ArrayT]: ...

    def restore(
        self,
        plan: PyCompiledPlan,
        source_code: str,
        resource_map: ResourceMap | None = None,
    ) -> GeneratedModule[ArrayT]: ...


class RuntimeOps(Protocol[ArrayT]):
    """Array operations required at the compiled-model runtime boundary.

    Most methods keep values backend-native. ``to_numpy`` is the deliberate
    ownership boundary used by host-side solvers, recorders, and user code.
    Keeping it here gives CasADi and JAX one explicit place to define symbolic
    rejection and writable-copy semantics.
    """

    @staticmethod
    def array(data: BuildValue[ArrayT], shape: tuple[int, ...]) -> ArrayT: ...

    @staticmethod
    def zeros(shape: tuple[int, ...]) -> ArrayT: ...

    @staticmethod
    def flatten(x: ArrayT) -> ArrayT: ...

    @staticmethod
    def reshape(x: ArrayT, shape: tuple[int, ...]) -> ArrayT: ...

    @staticmethod
    def slice(x: ArrayT, start: int, stop: int) -> ArrayT: ...

    @staticmethod
    def size(x: ArrayT) -> int: ...

    @staticmethod
    def concatenate(arrays: list[ArrayT], axis: int = 0) -> ArrayT: ...

    @staticmethod
    def to_numpy(data: BuildValue[ArrayT], *, copy: bool = True) -> NumpyArray: ...


@dataclass(frozen=True)
class Backend(Generic[ArrayT]):
    """A matched codegen + runtime backend pair."""

    name: str
    codegen_factory: Callable[[], BackendGenerator[ArrayT]]
    runtime_factory: Callable[[], type[RuntimeOps[ArrayT]]]
    _runtime: RuntimeOps[ArrayT] | None = field(default=None, init=False, repr=False)

    @property
    def runtime(self) -> RuntimeOps[ArrayT]:
        runtime = self._runtime
        if runtime is None:
            runtime = self.runtime_factory()()
            object.__setattr__(self, "_runtime", runtime)
        return runtime

    def array(self, data: BuildValue[ArrayT], shape: tuple[int, ...]) -> ArrayT:
        return self.runtime.array(data, shape)

    def zeros(self, shape: tuple[int, ...]) -> ArrayT:
        return self.runtime.zeros(shape)

    def flatten(self, x: ArrayT) -> ArrayT:
        return self.runtime.flatten(x)

    def reshape(self, x: ArrayT, shape: tuple[int, ...]) -> ArrayT:
        return self.runtime.reshape(x, shape)

    def slice(self, x: ArrayT, start: int, stop: int) -> ArrayT:
        return self.runtime.slice(x, start, stop)

    def size(self, x: ArrayT) -> int:
        return self.runtime.size(x)

    def concatenate(self, arrays: list[ArrayT], axis: int = 0) -> ArrayT:
        return self.runtime.concatenate(arrays, axis=axis)

    def to_numpy(self, data: BuildValue[ArrayT], *, copy: bool = True) -> NumpyArray:
        return self.runtime.to_numpy(data, copy=copy)

    def create_codegen(self) -> BackendGenerator[ArrayT]:
        return self.codegen_factory()


@dataclass(frozen=True)
class MissingBackend(Generic[ArrayT]):
    """Placeholder for an optional backend whose package is not installed."""

    name: str

    def _raise(self) -> NoReturn:
        install_target = (
            "fly-ruler" if self.name == "casadi" else f"fly-ruler[{self.name}]"
        )
        raise ImportError(
            f"Backend '{self.name}' is not available. "
            f"Install it with 'pip install {install_target}'."
        )

    @property
    def runtime(self) -> RuntimeOps[ArrayT]:
        self._raise()

    def array(self, data: BuildValue[ArrayT], shape: tuple[int, ...]) -> ArrayT:
        self._raise()

    def zeros(self, shape: tuple[int, ...]) -> ArrayT:
        self._raise()

    def flatten(self, x: ArrayT) -> ArrayT:
        self._raise()

    def reshape(self, x: ArrayT, shape: tuple[int, ...]) -> ArrayT:
        self._raise()

    def slice(self, x: ArrayT, start: int, stop: int) -> ArrayT:
        self._raise()

    def size(self, x: ArrayT) -> int:
        self._raise()

    def concatenate(self, arrays: list[ArrayT], axis: int = 0) -> ArrayT:
        self._raise()

    def to_numpy(self, data: BuildValue[ArrayT], *, copy: bool = True) -> NumpyArray:
        self._raise()

    def create_codegen(self) -> BackendGenerator[ArrayT]:
        self._raise()


__all__ = ["Backend", "BackendGenerator", "MissingBackend", "RuntimeOps"]
