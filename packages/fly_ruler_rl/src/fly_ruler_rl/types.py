from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, NamedTuple, Protocol, TypeVar

import jax
import jax.numpy as jnp
from fly_ruler_std.runtime.env import State

Metrics = Mapping[str, jax.Array]
EnvInfoT_contra = TypeVar("EnvInfoT_contra", contravariant=True)


@dataclass(frozen=True)
class EnvSpec:
    """Static dimensions and bounds used by algorithms."""

    obs_dim: int
    action_dim: int
    action_low: jax.Array | None = None
    action_high: jax.Array | None = None
    obs_low: jax.Array | None = None
    obs_high: jax.Array | None = None

    def clip_action(self, action: jax.Array) -> jax.Array:
        if self.action_low is None or self.action_high is None:
            return action
        return jnp.clip(action, self.action_low, self.action_high)


class DoneInfo(NamedTuple):
    done: jax.Array
    success: jax.Array
    failure: jax.Array
    timeout: jax.Array

    @staticmethod
    def false() -> DoneInfo:
        value = jnp.asarray(False)
        return DoneInfo(done=value, success=value, failure=value, timeout=value)


class StepInfo(NamedTuple):
    reward: jax.Array
    done: DoneInfo
    metrics: dict[str, jax.Array]
    env_info: dict[str, Any]


class Transition(NamedTuple):
    obs: jax.Array
    action: jax.Array
    reward: jax.Array
    next_obs: jax.Array
    done: jax.Array
    success: jax.Array
    failure: jax.Array
    timeout: jax.Array
    metrics: dict[str, jax.Array]


class ObsFn(Protocol):
    def __call__(self, state: State[jax.Array]) -> jax.Array: ...


class RewardFn(Protocol[EnvInfoT_contra]):
    def __call__(
        self,
        state: State[jax.Array],
        action: jax.Array,
        next_state: State[jax.Array],
        info: EnvInfoT_contra,
    ) -> tuple[jax.Array, dict[str, jax.Array]]: ...


class DoneFn(Protocol[EnvInfoT_contra]):
    def __call__(
        self,
        state: State[jax.Array],
        action: jax.Array,
        next_state: State[jax.Array],
        info: EnvInfoT_contra,
    ) -> DoneInfo: ...


class ResetSampler(Protocol):
    def __call__(self, key: jax.Array) -> State[jax.Array]: ...


class PolicyFn(Protocol):
    def __call__(
        self, obs: jax.Array, key: jax.Array
    ) -> tuple[jax.Array, dict[str, jax.Array]]: ...


def y_observation(state: State[jax.Array]) -> jax.Array:
    """Default observation hook: use exported model outputs."""

    return jnp.asarray(state.y)


def x_observation(state: State[jax.Array]) -> jax.Array:
    """Observation hook for full continuous state."""

    return jnp.asarray(state.x)


def zero_reward(
    state: State[jax.Array],
    action: jax.Array,
    next_state: State[jax.Array],
    info: dict[str, Any],
) -> tuple[jax.Array, dict[str, jax.Array]]:
    del state, action, next_state, info
    reward = jnp.asarray(0.0)
    return reward, {"reward/total": reward}


def never_done(
    state: State[jax.Array],
    action: jax.Array,
    next_state: State[jax.Array],
    info: dict[str, Any],
) -> DoneInfo:
    del state, action, next_state, info
    return DoneInfo.false()
