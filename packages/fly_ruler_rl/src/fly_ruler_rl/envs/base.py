from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Generic, TypeVar, cast

import jax
import jax.numpy as jnp
import numpy as np
from fly_ruler_core import Backend, CompiledModel
from fly_ruler_core.artifacts import StepFn

ArrayT = TypeVar("ArrayT", np.ndarray, jnp.ndarray)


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


def _scalar(backend: Backend[ArrayT], value: float | int) -> ArrayT:
    if backend.name == "jax":
        return cast(ArrayT, cast(object, jnp.asarray(value)))
    return cast(ArrayT, cast(object, np.asarray(value)))


class FlyRulerEnv(Generic[ArrayT], ABC):
    """Stateless single-environment RL interface."""

    array_type: type[ArrayT]

    def __init__(self, model: CompiledModel[Any], array_type: type[ArrayT]):
        self._model = model
        self._dt = model.dt
        self.array_type = array_type
        self._continuous_fn: StepFn[ArrayT]
        self._discrete_step: Any
        self._backend: Backend[ArrayT]
        self._continuous_fn, self._discrete_step, self._backend = self._init_fns(model)

    @abstractmethod
    def _init_fns(
        self, model: CompiledModel[Any]
    ) -> tuple[StepFn[ArrayT], Any, Backend[ArrayT]]:
        """Return ``(continuous_fn, discrete_step, backend)``."""
        ...

    def reset(
        self,
        *,
        x: ArrayT | None = None,
        xd: ArrayT | None = None,
        p: ArrayT | None = None,
        u: ArrayT | None = None,
        custom_data: dict[str, ArrayT] | None = None,
    ) -> State[ArrayT]:
        backend = self._backend

        if x is None:
            x = backend.zeros((self._model.n_x,))
        if xd is None:
            xd = backend.zeros((self._model.n_xd,))
        if p is None:
            p = self._model.p.default()
        if u is None:
            u = backend.zeros((self._model.n_u,))

        t0 = _scalar(backend, 0.0)
        _xdot, _xd_next, y, effects = self._continuous_fn(t0, x, xd, u, p)

        return State(
            step_count=_scalar(backend, 0),
            t=t0,
            x=x,
            xd=xd,
            p=p,
            u=u,
            y=y,
            effects=effects,
            custom_data=custom_data,
        )

    def step(
        self, state: State[ArrayT], u: ArrayT
    ) -> tuple[State[ArrayT], dict[str, Any]]:
        t_next = state.t + self._dt
        x_next, xd_next, y, effects = self._discrete_step(
            state.t, state.x, state.xd, u, state.p
        )

        return State(
            step_count=state.step_count + 1,
            t=t_next,
            x=x_next,
            xd=xd_next,
            p=state.p,
            u=u,
            y=y,
            effects=effects,
            custom_data=state.custom_data,
        ), {"effects": effects}


class FlyRulerVectorizedEnv(Generic[ArrayT], ABC):
    """Stateless vectorized RL environment."""

    array_type: type[ArrayT]

    def __init__(
        self, model: CompiledModel[Any], num_envs: int, array_type: type[ArrayT]
    ):
        self._model = model
        self._dt = model.dt
        self._num_envs = num_envs
        self.array_type = array_type
        self._continuous_fn: StepFn[ArrayT]
        self._discrete_step: Any
        self._backend: Backend[ArrayT]
        self._continuous_fn, self._discrete_step, self._backend = self._init_fns(model)

    @abstractmethod
    def _init_fns(
        self, model: CompiledModel[Any]
    ) -> tuple[StepFn[ArrayT], Any, Backend[ArrayT]]:
        """Return ``(continuous_fn, discrete_step, backend)``."""
        ...

    def reset(
        self,
        *,
        x: ArrayT | None = None,
        xd: ArrayT | None = None,
        p: ArrayT | None = None,
        u: ArrayT | None = None,
        custom_data: dict[str, ArrayT] | None = None,
    ) -> State[ArrayT]:
        backend = self._backend
        n = self._num_envs

        if x is None:
            x = backend.zeros((n, self._model.n_x))
        if xd is None:
            xd = backend.zeros((n, self._model.n_xd))
        if p is None:
            p_single = self._model.p.default()
            p = backend.concatenate([p_single for _ in range(n)], axis=0)
            p = backend.reshape(p, (n, self._model.n_p))
        if u is None:
            u = backend.zeros((n, self._model.n_u))

        t0 = _scalar(backend, 0.0)
        _xdot, _xd_next, y, effects = self._continuous_fn(t0, x, xd, u, p)

        return State(
            step_count=_scalar(backend, 0),
            t=t0,
            x=x,
            xd=xd,
            p=p,
            u=u,
            y=y,
            effects=effects,
            custom_data=custom_data,
        )

    def step(
        self, state: State[ArrayT], u: ArrayT
    ) -> tuple[State[ArrayT], dict[str, Any]]:
        t_next = state.t + self._dt
        x_next, xd_next, y, effects = self._discrete_step(
            state.t, state.x, state.xd, u, state.p
        )

        return State(
            step_count=state.step_count + 1,
            t=t_next,
            x=x_next,
            xd=xd_next,
            p=state.p,
            u=u,
            y=y,
            effects=effects,
            custom_data=state.custom_data,
        ), {"effects": effects}
