from __future__ import annotations

from typing import Any

import jax.numpy as jnp
from fly_ruler_core import CompiledModel
from fly_ruler_std.backends import JAXBackend

from .env import FlyRulerEnv, FlyRulerVectorizedEnv


class JaxEnv(FlyRulerEnv[jnp.ndarray]):
    """单环境 JAX backend."""

    def __init__(self, model: CompiledModel[jnp.ndarray]):
        if model.backend is not JAXBackend:
            raise TypeError(f"JaxEnv requires JAXBackend, got {model.backend.__name__}")
        super().__init__(model, array_type=jnp.ndarray)

    def _init_step_fn(self, model: CompiledModel[Any]) -> tuple[Any, Any]:
        return model.discrete_fn, model.backend


class JaxVectorizedEnv(FlyRulerVectorizedEnv[jnp.ndarray]):
    """向量化 JAX backend，使用 jax.vmap."""

    def __init__(self, model: CompiledModel[jnp.ndarray], num_envs: int):
        if model.backend is not JAXBackend:
            raise TypeError(
                f"JaxVectorizedEnv requires JAXBackend, got {model.backend.__name__}"
            )
        super().__init__(model, num_envs=num_envs, array_type=jnp.ndarray)

    def _init_step_fn(self, model: CompiledModel[Any]) -> tuple[Any, Any]:
        import jax

        return (
            jax.vmap(model.discrete_fn, in_axes=(None, 0, 0, 0, 0)),
            model.backend,
        )
