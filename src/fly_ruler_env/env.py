from __future__ import annotations

from typing import Any, NamedTuple

import jax.numpy as jnp
import numpy as np
from fly_ruler_core import CompiledModel
from fly_ruler_std.backends import CasADiBackend, JAXBackend


class State(NamedTuple):
    """Environment state container with JAX arrays."""

    step_count: jnp.ndarray
    t: jnp.ndarray
    x: jnp.ndarray
    xd: jnp.ndarray
    p: jnp.ndarray
    u: jnp.ndarray
    y: jnp.ndarray
    monitor: jnp.ndarray
    custom_data: dict[str, jnp.ndarray] | None = None


class FlyRulerEnv:
    """Stateless single-environment RL interface.

    All array fields in :class:`State` are ``jnp.ndarray``.  When the
    underlying model uses a non-JAX backend (NumPy or CasADi) the
    environment transparently converts inputs/outputs to/from JAX.
    """

    _step_fn: Any
    _backend: Any

    def __init__(
        self,
        model: CompiledModel[Any],
        *,
        use_codegen: bool = False,
        codegen_config: Any | None = None,
    ):
        self._model = model
        self._dt = model.dt
        self._dims = model.layout.dimensions

        if use_codegen and model.backend is CasADiBackend:
            from fly_ruler_std.codegen import CodegenConfig, codegen

            config = (
                codegen_config
                if codegen_config is not None
                else CodegenConfig(batch_size=1)
            )
            native_model = codegen(model, config)
            self._step_fn = native_model.discrete_fn
            self._backend = native_model.backend  # NumpyBackend
        else:
            self._step_fn = model.discrete_fn
            self._backend = model.backend

    # ------------------------------------------------------------------
    # helpers
    # ------------------------------------------------------------------
    def _to_jax(self, value: Any) -> Any:
        """Convert any backend array to ``jnp.ndarray``."""
        if value is None:
            return None
        if isinstance(value, dict):
            return {k: self._to_jax(v) for k, v in value.items()}
        if isinstance(value, jnp.ndarray):
            return value
        return jnp.array(np.asarray(value))

    def _to_backend(self, value: Any) -> Any:
        """Convert ``jnp.ndarray`` to a backend-compatible array."""
        if value is None:
            return None
        if isinstance(value, dict):
            return {k: self._to_backend(v) for k, v in value.items()}
        if isinstance(value, jnp.ndarray):
            return np.asarray(value)
        return value

    # ------------------------------------------------------------------
    # public API
    # ------------------------------------------------------------------
    def reset(
        self,
        *,
        x: Any | None = None,
        xd: Any | None = None,
        p: Any | None = None,
        u: Any | None = None,
        custom_data: dict[str, Any] | None = None,
    ) -> State:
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

        x_b = self._to_backend(x)
        xd_b = self._to_backend(xd)
        p_b = self._to_backend(p)
        u_b = self._to_backend(u)

        t0 = backend.scalar(0.0)
        _x_next, _xd_next, y, monitor = self._step_fn(t0, x_b, xd_b, u_b, p_b)

        return State(
            step_count=jnp.array(0),
            t=jnp.array(0.0),
            x=self._to_jax(x),
            xd=self._to_jax(xd),
            p=self._to_jax(p),
            u=self._to_jax(u),
            y=self._to_jax(y),
            monitor=self._to_jax(monitor),
            custom_data=self._to_jax(custom_data) if custom_data is not None else {},
        )

    def step(self, state: State, u: Any) -> tuple[State, dict[str, Any]]:
        t = self._backend.scalar(float(state.t))
        x_next, xd_next, y, monitor = self._step_fn(
            t,
            self._to_backend(state.x),
            self._to_backend(state.xd),
            self._to_backend(u),
            self._to_backend(state.p),
        )

        return State(
            step_count=state.step_count + 1,
            t=state.t + self._dt,
            x=self._to_jax(x_next),
            xd=self._to_jax(xd_next),
            p=state.p,
            u=self._to_jax(u),
            y=self._to_jax(y),
            monitor=self._to_jax(monitor),
            custom_data=state.custom_data,
        ), {"monitor": self._to_jax(monitor)}


class FlyRulerVectorizedEnv:
    """Stateless vectorised RL environment.

    * JAX backend – uses ``jax.vmap`` over :meth:`FlyRulerEnv.step`.
    * CasADi backend – compiles a native OpenMP batch module via codegen.
    """

    _step_fn: Any
    _backend: Any

    def __init__(
        self,
        model: CompiledModel[Any],
        *,
        num_envs: int,
        use_codegen: bool = False,
        codegen_config: Any | None = None,
    ):
        self._model = model
        self._dt = model.dt
        self._dims = model.layout.dimensions
        self._num_envs = num_envs

        if model.backend is JAXBackend:
            import jax

            self._step_fn = jax.vmap(model.discrete_fn, in_axes=(None, 0, 0, 0, 0))
            self._backend = model.backend
        elif model.backend is CasADiBackend and use_codegen:
            from fly_ruler_std.codegen import CodegenConfig, codegen

            config = (
                codegen_config
                if codegen_config is not None
                else CodegenConfig(vectorize=True, batch_size=num_envs)
            )
            native_model = codegen(model, config)
            self._step_fn = native_model.discrete_fn
            self._backend = native_model.backend  # NumpyBackend
        else:
            raise TypeError(
                f"FlyRulerVectorizedEnv requires JAXBackend or CasADiBackend with "
                f"use_codegen=True, got {model.backend.__name__}"
            )

    # ------------------------------------------------------------------
    # helpers (same as FlyRulerEnv)
    # ------------------------------------------------------------------
    def _to_jax(self, value: Any) -> Any:
        if value is None:
            return None
        if isinstance(value, dict):
            return {k: self._to_jax(v) for k, v in value.items()}
        if isinstance(value, jnp.ndarray):
            return value
        return jnp.array(np.asarray(value))

    def _to_backend(self, value: Any) -> Any:
        if value is None:
            return None
        if isinstance(value, dict):
            return {k: self._to_backend(v) for k, v in value.items()}
        if isinstance(value, jnp.ndarray):
            return np.asarray(value)
        return value

    # ------------------------------------------------------------------
    # public API
    # ------------------------------------------------------------------
    def reset(
        self,
        *,
        x: Any | None = None,
        xd: Any | None = None,
        p: Any | None = None,
        u: Any | None = None,
        custom_data: dict[str, Any] | None = None,
    ) -> State:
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

        x_b = self._to_backend(x)
        xd_b = self._to_backend(xd)
        p_b = self._to_backend(p)
        u_b = self._to_backend(u)

        t0 = backend.scalar(0.0)
        _x_next, _xd_next, y, monitor = self._step_fn(t0, x_b, xd_b, u_b, p_b)

        return State(
            step_count=jnp.array(0),
            t=jnp.array(0.0),
            x=self._to_jax(x),
            xd=self._to_jax(xd),
            p=self._to_jax(p),
            u=self._to_jax(u),
            y=self._to_jax(y),
            monitor=self._to_jax(monitor),
            custom_data=self._to_jax(custom_data) if custom_data is not None else {},
        )

    def step(self, state: State, u: Any) -> tuple[State, dict[str, Any]]:
        t = self._backend.scalar(float(state.t))
        x_next, xd_next, y, monitor = self._step_fn(
            t,
            self._to_backend(state.x),
            self._to_backend(state.xd),
            self._to_backend(u),
            self._to_backend(state.p),
        )

        return (
            State(
                step_count=state.step_count + 1,
                t=state.t + self._dt,
                x=self._to_jax(x_next),
                xd=self._to_jax(xd_next),
                p=state.p,
                u=self._to_jax(u),
                y=self._to_jax(y),
                monitor=self._to_jax(monitor),
                custom_data=state.custom_data,
            ),
            {},
        )
