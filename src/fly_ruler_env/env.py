from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Generic, TypeVar

import jax.numpy as jnp
import numpy as np
from fly_ruler_core import CompiledModel

ArrayT = TypeVar("ArrayT", np.ndarray, jnp.ndarray)


@dataclass(frozen=True)
class State(Generic[ArrayT]):
    """Environment state container.

    All array fields share the same concrete type *ArrayT* —
    ``np.ndarray`` for NumPy-backed environments or
    ``jnp.ndarray`` for JAX-backed environments.
    """

    step_count: ArrayT
    t: ArrayT
    x: ArrayT
    xd: ArrayT
    p: ArrayT
    u: ArrayT
    y: ArrayT
    monitor: ArrayT
    custom_data: dict[str, ArrayT] | None = None


# =====================================================================
# Single environment
# =====================================================================


class FlyRulerEnv(Generic[ArrayT], ABC):
    """Stateless single-environment RL interface.

    Subclasses decide the concrete array type and backend initialisation
    strategy by overriding :meth:`_init_step_fn`.
    """

    array_type: type[ArrayT]

    def __init__(self, model: CompiledModel[Any], array_type: type[ArrayT]):
        self._model = model
        self._dt = model.dt
        self._dims = model.layout.dimensions
        self.array_type = array_type
        self._step_fn, self._backend = self._init_step_fn(model)

    @abstractmethod
    def _init_step_fn(self, model: CompiledModel[Any]) -> tuple[Any, Any]:
        """Return *(step_fn, backend)* for this environment."""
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
        dims = self._dims
        backend = self._backend

        if x is None:
            x = backend.zeros((dims.n_continuous_states,))
        if xd is None:
            xd = backend.zeros((dims.n_discrete_states,))
        if p is None:
            p = backend.zeros((dims.n_parameters,))
        if u is None:
            u = backend.zeros((dims.n_inputs,))

        t0 = backend.scalar(0.0)
        _x_next, _xd_next, y, monitor = self._step_fn(t0, x, xd, u, p)

        return State(
            step_count=backend.scalar(0),
            t=backend.scalar(0.0),
            x=x,
            xd=xd,
            p=p,
            u=u,
            y=y,
            monitor=monitor,
            custom_data=custom_data,
        )

    def step(
        self, state: State[ArrayT], u: ArrayT
    ) -> tuple[State[ArrayT], dict[str, Any]]:
        t = self._backend.scalar(float(state.t))
        x_next, xd_next, y, monitor = self._step_fn(t, state.x, state.xd, u, state.p)

        return State(
            step_count=state.step_count + 1,
            t=state.t + self._dt,
            x=x_next,
            xd=xd_next,
            p=state.p,
            u=u,
            y=y,
            monitor=monitor,
            custom_data=state.custom_data,
        ), {"monitor": monitor}


# =====================================================================
# Vectorised environments
# =====================================================================


class FlyRulerVectorizedEnv(Generic[ArrayT], ABC):
    """Stateless vectorised RL environment.

    Subclasses decide the concrete array type and backend initialisation
    strategy by overriding :meth:`_init_step_fn`.
    """

    array_type: type[ArrayT]

    def __init__(
        self, model: CompiledModel[Any], num_envs: int, array_type: type[ArrayT]
    ):
        self._model = model
        self._dt = model.dt
        self._dims = model.layout.dimensions
        self._num_envs = num_envs
        self.array_type = array_type
        self._step_fn, self._backend = self._init_step_fn(model)

    @abstractmethod
    def _init_step_fn(self, model: CompiledModel[Any]) -> tuple[Any, Any]:
        """Return *(step_fn, backend)* for this vectorised environment."""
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
        dims = self._dims
        backend = self._backend
        n = self._num_envs

        if x is None:
            x = backend.zeros((n, dims.n_continuous_states))
        if xd is None:
            xd = backend.zeros((n, dims.n_discrete_states))
        if p is None:
            p = backend.zeros((n, dims.n_parameters))
        if u is None:
            u = backend.zeros((n, dims.n_inputs))

        t0 = backend.scalar(0.0)
        _x_next, _xd_next, y, monitor = self._step_fn(t0, x, xd, u, p)

        return State(
            step_count=backend.scalar(0),
            t=backend.scalar(0.0),
            x=x,
            xd=xd,
            p=p,
            u=u,
            y=y,
            monitor=monitor,
            custom_data=custom_data,
        )

    def step(
        self, state: State[ArrayT], u: ArrayT
    ) -> tuple[State[ArrayT], dict[str, Any]]:
        t = self._backend.scalar(float(state.t))
        x_next, xd_next, y, monitor = self._step_fn(t, state.x, state.xd, u, state.p)

        return State(
            step_count=state.step_count + 1,
            t=state.t + self._dt,
            x=x_next,
            xd=xd_next,
            p=state.p,
            u=u,
            y=y,
            monitor=monitor,
            custom_data=state.custom_data,
        ), {"monitor": monitor}
