from __future__ import annotations

import fly_ruler_core as fr
import jax
import jax.numpy as jnp
from fly_ruler_core import CompiledModel, JaxArray

from .base import (
    EnvironmentRuntime,
    FlyRulerEnv,
    FlyRulerVectorizedEnv,
    scalar_runtime,
)


class JaxEnv(FlyRulerEnv[JaxArray]):
    """单环境 JAX backend."""

    def __init__(self, model: CompiledModel[JaxArray]):
        if model.backend is not fr.backends.jax:
            raise TypeError(f"JaxEnv requires jax backend, got {model.backend.name}")
        super().__init__(
            scalar_runtime(model, lambda value: jnp.asarray(value)),
            array_type=jax.Array,
        )


class JaxVectorizedEnv(FlyRulerVectorizedEnv[JaxArray]):
    """向量化 JAX backend，使用 jax.vmap."""

    def __init__(self, model: CompiledModel[JaxArray], num_envs: int):
        if model.backend is not fr.backends.jax:
            raise TypeError(
                f"JaxVectorizedEnv requires jax backend, got {model.backend.name}"
            )
        continuous_fn = jax.vmap(model.continuous_fn, in_axes=(None, 0, 0, 0, 0))
        discrete_fn = jax.vmap(model.discrete_fn, in_axes=(None, 0, 0, 0, 0))
        runtime = EnvironmentRuntime(
            description=model.description,
            continuous_fn=continuous_fn,
            discrete_fn=discrete_fn,
            backend=fr.backends.jax,
            default_parameters=lambda: jnp.broadcast_to(
                model.p.default(), (num_envs, model.n_p)
            ),
            scalar=lambda value: jnp.asarray(value),
            dt=model.dt,
            batch_size=num_envs,
        )
        super().__init__(runtime, num_envs=num_envs, array_type=jax.Array)
