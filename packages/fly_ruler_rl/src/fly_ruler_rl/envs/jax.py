from __future__ import annotations

from typing import Any, cast

import fly_ruler_core as fr
import jax.numpy as jnp
from fly_ruler_core import Backend, CompiledModel
from fly_ruler_core.artifacts import StepFn

from .base import FlyRulerEnv, FlyRulerVectorizedEnv


class JaxEnv(FlyRulerEnv[jnp.ndarray]):
    """单环境 JAX backend."""

    def __init__(self, model: CompiledModel[jnp.ndarray]):
        if model.backend is not fr.backends.jax:
            raise TypeError(f"JaxEnv requires jax backend, got {model.backend.name}")
        super().__init__(model, array_type=jnp.ndarray)

    def _init_fns(
        self, model: CompiledModel[Any]
    ) -> tuple[StepFn[jnp.ndarray], Any, Backend[jnp.ndarray]]:
        return (
            cast(StepFn[jnp.ndarray], model.continuous_fn),
            cast(StepFn[jnp.ndarray], model.discrete_fn),
            fr.backends.jax,
        )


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

        return (
            jax.vmap(model.continuous_fn, in_axes=(None, 0, 0, 0, 0)),
            jax.vmap(model.discrete_fn, in_axes=(None, 0, 0, 0, 0)),
            fr.backends.jax,
        )
