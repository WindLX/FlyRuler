"""按需加载 JAX 的标量与向量环境。"""

from __future__ import annotations

from fly_ruler_core.runtime import providers
from fly_ruler_core.runtime.backend import JaxArray
from fly_ruler_core.runtime.instance import RuntimeInstance

from .base import (
    EnvironmentRuntime,
    FlyRulerEnv,
    FlyRulerVectorizedEnv,
    _register_state_pytree,
    scalar_runtime,
)


class JaxEnv(FlyRulerEnv[JaxArray]):
    """在 JAX backend 上执行单个模型环境，并注册 State PyTree。"""

    def __init__(self, model: RuntimeInstance[JaxArray]):
        """封装 JAX 编译模型。

        Args:
            model: 以 `targets.jax` 编译的模型。

        Raises:
            ImportError: 未安装 JAX 时提示安装 `fly-ruler[jax]`。
            TypeError: 模型 backend 不是 JAX backend 时抛出。
        """
        try:
            import jax
            import jax.numpy as jnp
        except ImportError as error:
            raise ImportError(
                "JaxEnv requires JAX; install it with 'pip install fly-ruler[jax]'."
            ) from error
        if model.backend is not providers.jax:
            raise TypeError(f"JaxEnv requires jax backend, got {model.backend.name}")
        _register_state_pytree()
        super().__init__(
            scalar_runtime(model, lambda value: jnp.asarray(value)),
            array_type=jax.Array,
        )


class JaxVectorizedEnv(FlyRulerVectorizedEnv[JaxArray]):
    """使用 `jax.vmap` 并行执行固定数量的 JAX 环境。"""

    def __init__(self, model: RuntimeInstance[JaxArray], num_envs: int):
        """封装 JAX 模型并按 `num_envs` 向量化函数。

        Args:
            model: 以 `targets.jax` 编译的单环境模型。
            num_envs: 并行环境数，必须大于零；值一仍使用批量二维布局。

        Raises:
            ImportError: 未安装 JAX 时提示安装 `fly-ruler[jax]`。
            TypeError: 模型 backend 不是 JAX backend 时抛出。
            ValueError: `num_envs` 无效时抛出。
        """
        try:
            import jax
            import jax.numpy as jnp
        except ImportError as error:
            raise ImportError(
                "JaxVectorizedEnv requires JAX; "
                "install it with 'pip install fly-ruler[jax]'."
            ) from error
        if model.backend is not providers.jax:
            raise TypeError(
                f"JaxVectorizedEnv requires jax backend, got {model.backend.name}"
            )
        _register_state_pytree()
        continuous_fn = jax.vmap(model.continuous_fn, in_axes=(None, 0, 0, 0, 0))
        discrete_fn = jax.vmap(model.discrete_fn, in_axes=(None, 0, 0, 0, 0))
        runtime = EnvironmentRuntime(
            description=model.description,
            continuous_fn=continuous_fn,
            discrete_fn=discrete_fn,
            backend=providers.jax,
            default_parameters=lambda: jnp.broadcast_to(
                model.p.default(), (num_envs, model.n_p)
            ),
            default_state=lambda: jnp.broadcast_to(
                model.x.build(), (num_envs, model.n_x)
            ),
            default_discrete_state=lambda: jnp.broadcast_to(
                model.xd.build(), (num_envs, model.n_xd)
            ),
            scalar=lambda value: jnp.asarray(value),
            dt=model.dt,
            batch_size=num_envs,
            owner=model.artifact,
        )
        super().__init__(runtime, num_envs=num_envs, array_type=jax.Array)
