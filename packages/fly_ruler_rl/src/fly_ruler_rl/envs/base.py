from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from tempfile import TemporaryDirectory
from typing import Generic, TypeVar

import jax
from fly_ruler_core import Backend, BatchModel, CompiledModel, JaxArray, NumpyArray
from fly_ruler_core.runtime.functions import DiscreteFn, StepFn
from fly_ruler_core.runtime.model import ModelDescription

ArrayT = TypeVar("ArrayT", NumpyArray, JaxArray)
ScalarFactory = Callable[[float | int], ArrayT]


@jax.tree_util.register_pytree_node_class
@dataclass(frozen=True)
class State(Generic[ArrayT]):
    """Environment state container.

    All array fields share the same concrete type *ArrayT* —
    ``np.ndarray`` for NumPy/CasADi-native environments or
    ``jnp.ndarray`` for JAX-backed environments.
    """

    step_count: ArrayT
    t: ArrayT
    x: ArrayT
    xd: ArrayT
    p: ArrayT
    u: ArrayT
    y: ArrayT
    effects: ArrayT
    custom_data: dict[str, ArrayT] | None = None

    def tree_flatten(
        self,
    ) -> tuple[
        tuple[
            ArrayT,
            ArrayT,
            ArrayT,
            ArrayT,
            ArrayT,
            ArrayT,
            ArrayT,
            ArrayT,
            dict[str, ArrayT],
        ],
        bool,
    ]:
        children = (
            self.step_count,
            self.t,
            self.x,
            self.xd,
            self.p,
            self.u,
            self.y,
            self.effects,
            {} if self.custom_data is None else self.custom_data,
        )
        return children, self.custom_data is not None

    @classmethod
    def tree_unflatten(
        cls,
        has_custom_data: bool,
        children: tuple[
            ArrayT,
            ArrayT,
            ArrayT,
            ArrayT,
            ArrayT,
            ArrayT,
            ArrayT,
            ArrayT,
            dict[str, ArrayT],
        ],
    ) -> State[ArrayT]:
        step_count, t, x, xd, p, u, y, effects, custom_data = children
        return cls(
            step_count=step_count,
            t=t,
            x=x,
            xd=xd,
            p=p,
            u=u,
            y=y,
            effects=effects,
            custom_data=custom_data if has_custom_data else None,
        )


@dataclass(frozen=True)
class EnvironmentRuntime(Generic[ArrayT]):
    description: ModelDescription
    continuous_fn: StepFn[ArrayT]
    discrete_fn: DiscreteFn[ArrayT]
    backend: Backend[ArrayT]
    default_parameters: Callable[[], ArrayT]
    scalar: ScalarFactory[ArrayT]
    dt: float
    batch_size: int | None = None
    owner: TemporaryDirectory[str] | None = None

    def __post_init__(self) -> None:
        if self.batch_size is not None and self.batch_size < 1:
            raise ValueError("EnvironmentRuntime.batch_size must be at least 1")


def scalar_runtime[ArrayT: (NumpyArray, JaxArray)](
    model: CompiledModel[ArrayT],
    scalar: ScalarFactory[ArrayT],
    *,
    owner: TemporaryDirectory[str] | None = None,
) -> EnvironmentRuntime[ArrayT]:
    return EnvironmentRuntime(
        description=model.description,
        continuous_fn=model.continuous_fn,
        discrete_fn=model.discrete_fn,
        backend=model.backend,
        default_parameters=model.p.default,
        scalar=scalar,
        dt=model.dt,
        owner=owner,
    )


def batch_runtime(
    model: BatchModel, scalar: ScalarFactory[NumpyArray]
) -> EnvironmentRuntime[NumpyArray]:
    return EnvironmentRuntime(
        description=model.description,
        continuous_fn=model.continuous_fn,
        discrete_fn=model.discrete_fn,
        backend=model.backend,
        default_parameters=model.p.default,
        scalar=scalar,
        dt=model.dt,
        batch_size=model.batch_size,
        owner=model._runtime_owner,
    )


class FlyRulerEnv(Generic[ArrayT]):
    """Stateless single-environment RL interface."""

    array_type: type[ArrayT]

    def __init__(self, runtime: EnvironmentRuntime[ArrayT], array_type: type[ArrayT]):
        if runtime.batch_size is not None:
            raise ValueError("FlyRulerEnv requires a scalar runtime")
        self._runtime: EnvironmentRuntime[ArrayT] = runtime
        self.array_type = array_type

    def reset(
        self,
        *,
        x: ArrayT | None = None,
        xd: ArrayT | None = None,
        p: ArrayT | None = None,
        u: ArrayT | None = None,
        custom_data: dict[str, ArrayT] | None = None,
    ) -> State[ArrayT]:
        backend = self._runtime.backend
        spaces = self._runtime.description.spaces

        if x is None:
            x = backend.zeros((spaces["x"].total_size,))
        if xd is None:
            xd = backend.zeros((spaces["xd"].total_size,))
        if p is None:
            p = self._runtime.default_parameters()
        if u is None:
            u = backend.zeros((spaces["u"].total_size,))

        t0 = self._runtime.scalar(0.0)
        result = self._runtime.continuous_fn(t0, x, xd, u, p)

        return State(
            step_count=self._runtime.scalar(0),
            t=t0,
            x=x,
            xd=xd,
            p=p,
            u=u,
            y=result.y,
            effects=result.effects,
            custom_data=custom_data,
        )

    def step(
        self, state: State[ArrayT], u: ArrayT
    ) -> tuple[State[ArrayT], dict[str, ArrayT]]:
        t_next = state.t + self._runtime.dt
        result = self._runtime.discrete_fn(state.t, state.x, state.xd, u, state.p)

        return State(
            step_count=state.step_count + 1,
            t=t_next,
            x=result.x_next,
            xd=result.xd_next,
            p=state.p,
            u=u,
            y=result.y,
            effects=result.effects,
            custom_data=state.custom_data,
        ), {"effects": result.effects}


class FlyRulerVectorizedEnv(Generic[ArrayT]):
    """Stateless vectorized RL environment."""

    array_type: type[ArrayT]

    def __init__(
        self,
        runtime: EnvironmentRuntime[ArrayT],
        num_envs: int,
        array_type: type[ArrayT],
    ):
        if num_envs < 1:
            raise ValueError("num_envs must be at least 1")
        if runtime.batch_size != num_envs:
            raise ValueError(
                f"runtime batch size {runtime.batch_size} does not match "
                f"num_envs {num_envs}"
            )
        self._runtime: EnvironmentRuntime[ArrayT] = runtime
        self._num_envs = num_envs
        self.array_type = array_type

    def reset(
        self,
        *,
        x: ArrayT | None = None,
        xd: ArrayT | None = None,
        p: ArrayT | None = None,
        u: ArrayT | None = None,
        custom_data: dict[str, ArrayT] | None = None,
    ) -> State[ArrayT]:
        backend = self._runtime.backend
        n = self._num_envs
        spaces = self._runtime.description.spaces

        if x is None:
            x = backend.zeros((n, spaces["x"].total_size))
        if xd is None:
            xd = backend.zeros((n, spaces["xd"].total_size))
        if p is None:
            p = self._runtime.default_parameters()
        if u is None:
            u = backend.zeros((n, spaces["u"].total_size))

        t0 = self._runtime.scalar(0.0)
        result = self._runtime.continuous_fn(t0, x, xd, u, p)

        return State(
            step_count=self._runtime.scalar(0),
            t=t0,
            x=x,
            xd=xd,
            p=p,
            u=u,
            y=result.y,
            effects=result.effects,
            custom_data=custom_data,
        )

    def step(
        self, state: State[ArrayT], u: ArrayT
    ) -> tuple[State[ArrayT], dict[str, ArrayT]]:
        t_next = state.t + self._runtime.dt
        result = self._runtime.discrete_fn(state.t, state.x, state.xd, u, state.p)

        return State(
            step_count=state.step_count + 1,
            t=t_next,
            x=result.x_next,
            xd=result.xd_next,
            p=state.p,
            u=u,
            y=result.y,
            effects=result.effects,
            custom_data=state.custom_data,
        ), {"effects": result.effects}
