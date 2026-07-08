from __future__ import annotations

from typing import Any

import fly_ruler_core as fr
import jax.numpy as jnp
from fly_ruler_core import Backend, CompiledModel
from fly_ruler_core.artifacts import StepFn

from .base import FlyRulerEnv, FlyRulerVectorizedEnv, _one_step


class JaxEnv(FlyRulerEnv[jnp.ndarray]):
    """单环境 JAX backend."""

    def __init__(self, model: CompiledModel[jnp.ndarray]):
        if model.backend is not fr.backends.jax:
            raise TypeError(f"JaxEnv requires jax backend, got {model.backend.name}")
        super().__init__(model, array_type=jnp.ndarray)

    def _init_fns(
        self, model: CompiledModel[Any]
    ) -> tuple[StepFn[jnp.ndarray], Any, Backend[jnp.ndarray]]:
        def discrete_step(
            t: Any,
            x: jnp.ndarray,
            xd: jnp.ndarray,
            u: jnp.ndarray,
            p: jnp.ndarray,
        ) -> tuple[jnp.ndarray, jnp.ndarray, jnp.ndarray, jnp.ndarray]:
            return _one_step(model.discrete_fn, t, x, xd, u, p)

        return model.continuous_fn, discrete_step, fr.backends.jax


class JaxVectorizedEnv(FlyRulerVectorizedEnv[jnp.ndarray]):
    """向量化 JAX backend，使用 jax.vmap."""

    def __init__(self, model: CompiledModel[jnp.ndarray], num_envs: int):
        if model.backend is not fr.backends.jax:
            raise TypeError(
                f"JaxVectorizedEnv requires jax backend, got {model.backend.name}"
            )
        super().__init__(model, num_envs=num_envs, array_type=jnp.ndarray)

    def _init_fns(
        self, model: CompiledModel[Any]
    ) -> tuple[StepFn[jnp.ndarray], Any, Backend[jnp.ndarray]]:
        import jax

        def discrete_step(
            t: Any,
            x: jnp.ndarray,
            xd: jnp.ndarray,
            u: jnp.ndarray,
            p: jnp.ndarray,
        ) -> tuple[jnp.ndarray, jnp.ndarray, jnp.ndarray, jnp.ndarray]:
            return _one_step(model.discrete_fn, t, x, xd, u, p)

        return (
            jax.vmap(model.continuous_fn, in_axes=(None, 0, 0, 0, 0)),
            jax.vmap(discrete_step, in_axes=(None, 0, 0, 0, 0)),
            fr.backends.jax,
        )
