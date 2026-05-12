from functools import partial
from typing import Callable, NamedTuple

import jax
import jax.numpy as jnp
import numpy as np
from fly_ruler_core import Compiler, CompilerSpec, System
from fly_ruler_std.backends import JaxBackend


class State(NamedTuple):
    step_count: jnp.ndarray
    t: jnp.ndarray
    x: jnp.ndarray
    xd: jnp.ndarray
    p: jnp.ndarray
    u: jnp.ndarray
    y: jnp.ndarray
    custom_data: dict[str, jnp.ndarray]


class FlyRulerEnv:
    def __init__(
        self,
    ):
        super().__init__()

    def reset(
        self,
        initial_x: jnp.ndarray,
        initial_xd: jnp.ndarray,
        initial_p: jnp.ndarray,
        initial_u: jnp.ndarray,
        custom_data: dict[str, jnp.ndarray],
    ) -> State:
        return State(
            step_count=jnp.array(0),
            t=jnp.array(0.0),
            x=initial_x,
            xd=initial_xd,
            p=initial_p,
            u=initial_u,
            y=jnp.zeros((1,)),  # 假设观测输出维度为1
            custom_data=custom_data,
        )

    def step(
        self, state: State, u: jnp.ndarray, step_fn: Callable[[State], State]
    ) -> State:
        # 更新控制输入
        new_state = state._replace(u=u)
        # 执行一步仿真
        new_state = step_fn(new_state)
        # 更新时间和步数
        new_state = new_state._replace(
            step_count=state.step_count + 1,
            t=state.t + 0.01,  # 假设时间步长为0.01s
        )
        return new_state
