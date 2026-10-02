from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Generic, NamedTuple, Protocol, TypeVar

from .backend import CasadiDMArray, CasadiMXArray, CasadiSXArray, RuntimeInput

if TYPE_CHECKING:
    import casadi as ca

ArrayT = TypeVar("ArrayT")
ArrayCovT = TypeVar("ArrayCovT", covariant=True)


class ContinuousResult(NamedTuple, Generic[ArrayT]):
    xdot: ArrayT
    xd_next: ArrayT
    y: ArrayT
    effects: ArrayT


class DiscreteResult(NamedTuple, Generic[ArrayT]):
    x_next: ArrayT
    xd_next: ArrayT
    y: ArrayT
    effects: ArrayT


class StepFn(Protocol[ArrayT]):
    def __call__(
        self,
        t0: float | RuntimeInput[ArrayT],
        x0: RuntimeInput[ArrayT],
        xd0: RuntimeInput[ArrayT],
        u: RuntimeInput[ArrayT],
        p: RuntimeInput[ArrayT],
    ) -> ContinuousResult[ArrayT]: ...


class DiscreteFn(Protocol[ArrayT]):
    def __call__(
        self,
        t0: float | RuntimeInput[ArrayT],
        x0: RuntimeInput[ArrayT],
        xd0: RuntimeInput[ArrayT],
        u: RuntimeInput[ArrayT],
        p: RuntimeInput[ArrayT],
    ) -> DiscreteResult[ArrayT]: ...


class ConstrainFn(Protocol[ArrayT]):
    def __call__(
        self,
        t0: float | RuntimeInput[ArrayT],
        x0: RuntimeInput[ArrayT],
        xd0: RuntimeInput[ArrayT],
        u: RuntimeInput[ArrayT],
        p: RuntimeInput[ArrayT],
    ) -> ArrayT: ...


class DefaultPFn(Protocol[ArrayCovT]):
    def __call__(self) -> ArrayCovT: ...


@dataclass(frozen=True)
class RuntimeFunctions(Generic[ArrayT]):
    continuous_fn: StepFn[ArrayT]
    discrete_fn: DiscreteFn[ArrayT] | None = None
    constrain_fn: ConstrainFn[ArrayT] | None = None
    default_p_fn: DefaultPFn[ArrayT] | None = None


@dataclass(frozen=True)
class CasadiFunctionSet:
    numeric: RuntimeFunctions[CasadiDMArray]
    sx: RuntimeFunctions[CasadiSXArray]
    mx: RuntimeFunctions[CasadiMXArray]
    continuous: ca.Function
    constrain: ca.Function
    discrete: ca.Function
