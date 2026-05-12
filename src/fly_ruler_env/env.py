from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Generic, TypeVar

import jax.numpy as jnp
import numpy as np
from fly_ruler_core import CompiledModel
from fly_ruler_std.backends import CasADiBackend, JAXBackend
from fly_ruler_std.codegen import CodegenConfig, codegen

ArrayT = TypeVar("ArrayT", np.ndarray, jnp.ndarray)


@dataclass(frozen=True)
class State(Generic[ArrayT]):
    """Environment state container.

    All array fields share the same concrete type *ArrayT* —
    ``np.ndarray`` for :class:`NumpyEnv` / :class:`NumpyVectorizedEnv`
    or ``jnp.ndarray`` for :class:`JaxEnv` / :class:`JaxVectorizedEnv`.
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


class FlyRulerEnv(Generic[ArrayT]):
    """Stateless single-environment RL interface.

    Subclasses decide the concrete array type and backend initialisation
    strategy by overriding :meth:`_init_step_fn`.
    """

    _step_fn: Any
    _backend: Any

    def __init__(
        self,
        model: CompiledModel[Any],
        *,
        array_type: type[ArrayT],
    ):
        self._model = model
        self._dt = model.dt
        self._dims = model.layout.dimensions
        self.array_type: type[ArrayT] = array_type
        self._step_fn, self._backend = self._init_step_fn(model)

    def _init_step_fn(self, model: CompiledModel[Any]) -> tuple[Any, Any]:
        """Return *(step_fn, backend)* for this environment.

        Must be implemented by subclasses.
        """
        raise NotImplementedError

    # ------------------------------------------------------------------
    # helpers
    # ------------------------------------------------------------------
    def _to_env_array(self, value: Any) -> ArrayT:
        if self.array_type is np.ndarray:
            return np.asarray(value)  # type: ignore[return-value]
        return jnp.array(np.asarray(value))  # type: ignore[return-value]

    def _to_env_dict(self, value: dict[str, Any]) -> dict[str, ArrayT]:
        return {k: self._to_env_array(v) for k, v in value.items()}

    def _to_backend(self, value: ArrayT | None) -> Any:
        if value is None:
            return None
        if isinstance(value, dict):
            return {k: self._to_backend(v) for k, v in value.items()}
        if isinstance(value, (np.ndarray, jnp.ndarray)):
            return np.asarray(value)
        return value

    def _env_scalar(self, value: int | float) -> ArrayT:
        if self.array_type is np.ndarray:
            return np.array(value)  # type: ignore[return-value]
        return jnp.array(value)  # type: ignore[return-value]

    # ------------------------------------------------------------------
    # public API
    # ------------------------------------------------------------------
    def reset(
        self,
        *,
        x: ArrayT | None = None,
        xd: ArrayT | None = None,
        p: ArrayT | None = None,
        u: ArrayT | None = None,
        custom_data: dict[str, Any] | None = None,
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

        x_b = self._to_backend(x)
        xd_b = self._to_backend(xd)
        p_b = self._to_backend(p)
        u_b = self._to_backend(u)

        t0 = backend.scalar(0.0)
        _x_next, _xd_next, y, monitor = self._step_fn(t0, x_b, xd_b, u_b, p_b)

        cd: dict[str, ArrayT] | None = None
        if custom_data is not None:
            cd = self._to_env_dict(custom_data)

        return State(
            step_count=self._env_scalar(0),
            t=self._env_scalar(0.0),
            x=self._to_env_array(x),
            xd=self._to_env_array(xd),
            p=self._to_env_array(p),
            u=self._to_env_array(u),
            y=self._to_env_array(y),
            monitor=self._to_env_array(monitor),
            custom_data=cd,
        )

    def step(
        self, state: State[ArrayT], u: ArrayT
    ) -> tuple[State[ArrayT], dict[str, Any]]:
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
            x=self._to_env_array(x_next),
            xd=self._to_env_array(xd_next),
            p=state.p,
            u=self._to_env_array(u),
            y=self._to_env_array(y),
            monitor=self._to_env_array(monitor),
            custom_data=state.custom_data,
        ), {"monitor": self._to_env_array(monitor)}


class NumpyEnv(FlyRulerEnv[np.ndarray]):
    """CPU-based single environment returning NumPy arrays."""

    def __init__(
        self,
        model: CompiledModel[Any],
        use_codegen: bool = False,
        codegen_config: CodegenConfig | None = None,
    ):
        self._use_codegen = use_codegen
        self._codegen_config = codegen_config
        super().__init__(model, array_type=np.ndarray)

    def _init_step_fn(self, model: CompiledModel[Any]) -> tuple[Any, Any]:
        if self._use_codegen and model.backend is CasADiBackend:
            config = (
                self._codegen_config
                if self._codegen_config is not None
                else CodegenConfig(batch_size=1)
            )
            native_model = codegen(model, config)
            return native_model.discrete_fn, native_model.backend
        return model.discrete_fn, model.backend


class JaxEnv(FlyRulerEnv[jnp.ndarray]):
    """JAX-based single environment returning JAX arrays."""

    def __init__(
        self,
        model: CompiledModel[Any],
    ):
        super().__init__(model, array_type=jnp.ndarray)

    def _init_step_fn(self, model: CompiledModel[Any]) -> tuple[Any, Any]:
        if self._use_codegen and model.backend is CasADiBackend:
            config = (
                self._codegen_config
                if self._codegen_config is not None
                else CodegenConfig(batch_size=1)
            )
            native_model = codegen(model, config)
            return native_model.discrete_fn, native_model.backend
        return model.discrete_fn, model.backend


# =====================================================================
# Vectorised environments
# =====================================================================


class FlyRulerVectorizedEnv(Generic[ArrayT]):
    """Stateless vectorised RL environment.

    Subclasses decide the concrete array type and backend initialisation
    strategy by overriding :meth:`_init_step_fn`.
    """

    _step_fn: Any
    _backend: Any

    def __init__(
        self,
        model: CompiledModel[Any],
        *,
        num_envs: int,
        array_type: type[ArrayT],
    ):
        self._model = model
        self._dt = model.dt
        self._dims = model.layout.dimensions
        self._num_envs = num_envs
        self.array_type: type[ArrayT] = array_type
        self._step_fn, self._backend = self._init_step_fn(model)

    def _init_step_fn(self, model: CompiledModel[Any]) -> tuple[Any, Any]:
        """Return *(step_fn, backend)* for this vectorised environment."""
        raise NotImplementedError

    # ------------------------------------------------------------------
    # helpers (same as FlyRulerEnv)
    # ------------------------------------------------------------------
    def _to_env_array(self, value: Any) -> ArrayT:
        if self.array_type is np.ndarray:
            return np.asarray(value)  # type: ignore[return-value]
        return jnp.array(np.asarray(value))  # type: ignore[return-value]

    def _to_env_dict(self, value: dict[str, Any]) -> dict[str, ArrayT]:
        return {k: self._to_env_array(v) for k, v in value.items()}

    def _to_backend(self, value: ArrayT | None) -> Any:
        if value is None:
            return None
        if isinstance(value, dict):
            return {k: self._to_backend(v) for k, v in value.items()}
        if isinstance(value, (np.ndarray, jnp.ndarray)):
            return np.asarray(value)
        return value

    def _env_scalar(self, value: int | float) -> ArrayT:
        if self.array_type is np.ndarray:
            return np.array(value)  # type: ignore[return-value]
        return jnp.array(value)  # type: ignore[return-value]

    # ------------------------------------------------------------------
    # public API
    # ------------------------------------------------------------------
    def reset(
        self,
        *,
        x: ArrayT | None = None,
        xd: ArrayT | None = None,
        p: ArrayT | None = None,
        u: ArrayT | None = None,
        custom_data: dict[str, Any] | None = None,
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

        x_b = self._to_backend(x)
        xd_b = self._to_backend(xd)
        p_b = self._to_backend(p)
        u_b = self._to_backend(u)

        t0 = backend.scalar(0.0)
        _x_next, _xd_next, y, monitor = self._step_fn(t0, x_b, xd_b, u_b, p_b)

        cd: dict[str, ArrayT] | None = None
        if custom_data is not None:
            cd = self._to_env_dict(custom_data)

        return State(
            step_count=self._env_scalar(0),
            t=self._env_scalar(0.0),
            x=self._to_env_array(x),
            xd=self._to_env_array(xd),
            p=self._to_env_array(p),
            u=self._to_env_array(u),
            y=self._to_env_array(y),
            monitor=self._to_env_array(monitor),
            custom_data=cd,
        )

    def step(
        self, state: State[ArrayT], u: ArrayT
    ) -> tuple[State[ArrayT], dict[str, Any]]:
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
                x=self._to_env_array(x_next),
                xd=self._to_env_array(xd_next),
                p=state.p,
                u=self._to_env_array(u),
                y=self._to_env_array(y),
                monitor=self._to_env_array(monitor),
                custom_data=state.custom_data,
            ),
            {"monitor": self._to_env_array(monitor)},
        )


class NumpyVectorizedEnv(FlyRulerVectorizedEnv[np.ndarray]):
    """CPU-based vectorised environment returning NumPy arrays.

    Requires ``CasADiBackend`` with ``use_codegen=True``.
    """

    def __init__(
        self,
        model: CompiledModel[Any],
        *,
        num_envs: int,
        use_codegen: bool = True,
        codegen_config: CodegenConfig | None = None,
    ):
        self._use_codegen = use_codegen
        self._codegen_config = codegen_config
        super().__init__(model, num_envs=num_envs, array_type=np.ndarray)

    def _init_step_fn(self, model: CompiledModel[Any]) -> tuple[Any, Any]:
        if not (model.backend is CasADiBackend and self._use_codegen):
            raise TypeError(
                "NumpyVectorizedEnv requires CasADiBackend with use_codegen=True"
            )
        config = (
            self._codegen_config
            if self._codegen_config is not None
            else CodegenConfig(vectorize=True, batch_size=self._num_envs)
        )
        native_model = codegen(model, config)
        return native_model.discrete_fn, native_model.backend


class JaxVectorizedEnv(FlyRulerVectorizedEnv[jnp.ndarray]):
    """JAX-based vectorised environment returning JAX arrays.

    Uses ``jax.vmap`` over the model's ``discrete_fn``.
    """

    def __init__(
        self,
        model: CompiledModel[Any],
        *,
        num_envs: int,
    ):
        super().__init__(model, num_envs=num_envs, array_type=jnp.ndarray)

    def _init_step_fn(self, model: CompiledModel[Any]) -> tuple[Any, Any]:
        if model.backend is not JAXBackend:
            raise TypeError(
                f"JaxVectorizedEnv requires JAXBackend, got {model.backend.__name__}"
            )
        import jax

        return (
            jax.vmap(model.discrete_fn, in_axes=(None, 0, 0, 0, 0)),
            model.backend,
        )
