from __future__ import annotations

from collections.abc import Callable
from typing import Any, NamedTuple, Protocol, cast

import jax
import jax.numpy as jnp

from .envs import State
from .types import DoneFn, ObsFn, PolicyFn, ResetSampler, RewardFn, Transition


class RolloutCarry(NamedTuple):
    state: State[jax.Array]
    obs: jax.Array
    key: jax.Array


class Rollout(NamedTuple):
    transitions: Transition
    final_state: State[jax.Array]
    final_obs: jax.Array


class RolloutEnv(Protocol):
    def step(
        self, state: State[jax.Array], action: jax.Array
    ) -> tuple[State[jax.Array], dict[str, Any]]: ...


def _select_state(
    when_true: State[jax.Array],
    when_false: State[jax.Array],
    pred: jax.Array,
) -> State[jax.Array]:
    return cast(
        State[jax.Array],
        jax.tree.map(lambda a, b: jnp.where(pred, a, b), when_true, when_false),
    )


def create_rollout_fn(
    env: RolloutEnv,
    *,
    obs_fn: ObsFn,
    reward_fn: RewardFn,
    done_fn: DoneFn,
    reset_sampler: ResetSampler,
    horizon: int,
) -> Callable[[State[jax.Array], jax.Array, PolicyFn], Rollout]:
    """Create a single-env JAX rollout function.

    The returned function is intentionally policy-function driven so PPO/SAC/DPC/PIDM
    can reuse the same environment unroll without baking algorithm state into this
    module.
    """

    def rollout(
        initial_state: State[jax.Array],
        key: jax.Array,
        policy_fn: PolicyFn,
    ) -> Rollout:
        initial_obs = obs_fn(initial_state)
        initial_carry = RolloutCarry(state=initial_state, obs=initial_obs, key=key)

        def scan_step(
            carry: RolloutCarry, _: jax.Array
        ) -> tuple[RolloutCarry, Transition]:
            action_key, env_key, reset_key, next_key = jax.random.split(carry.key, 4)
            action, policy_metrics = policy_fn(carry.obs, action_key)
            next_state_candidate, env_info = env.step(carry.state, action)
            reward, reward_metrics = reward_fn(
                carry.state, action, next_state_candidate, env_info
            )
            done_info = done_fn(carry.state, action, next_state_candidate, env_info)
            reset_state = reset_sampler(reset_key)
            next_state = _select_state(
                reset_state, next_state_candidate, done_info.done
            )
            next_obs_candidate = obs_fn(next_state_candidate)
            reset_obs = obs_fn(reset_state)
            next_obs = jnp.where(done_info.done, reset_obs, next_obs_candidate)
            metrics: dict[str, jax.Array] = {}
            metrics.update(policy_metrics)
            metrics.update(reward_metrics)
            transition = Transition(
                obs=carry.obs,
                action=action,
                reward=reward,
                next_obs=next_obs_candidate,
                done=done_info.done,
                success=done_info.success,
                failure=done_info.failure,
                timeout=done_info.timeout,
                metrics=metrics,
            )
            del env_key
            next_carry = RolloutCarry(state=next_state, obs=next_obs, key=next_key)
            return next_carry, transition

        final_carry, transitions = jax.lax.scan(
            scan_step,
            initial_carry,
            jnp.arange(horizon),
            length=horizon,
        )
        return Rollout(
            transitions=transitions,
            final_state=final_carry.state,
            final_obs=final_carry.obs,
        )

    return rollout


def batch_rollout(
    rollout_fn: Callable[[State[jax.Array], jax.Array, PolicyFn], Rollout],
    initial_states: State[jax.Array],
    keys: jax.Array,
    policy_fn: PolicyFn,
) -> Rollout:
    return jax.vmap(rollout_fn, in_axes=(0, 0, None))(initial_states, keys, policy_fn)


def make_fixed_reset_sampler(state: State[jax.Array]) -> ResetSampler:
    def reset_sampler(key: jax.Array) -> State[jax.Array]:
        del key
        return state

    return reset_sampler
