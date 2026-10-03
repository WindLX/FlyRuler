"""Model-agnostic JAX rollout with explicit PRNG and auto-reset semantics.

For each step, the policy acts on the current observation, the environment produces a
candidate next state, and the task decides whether that candidate terminates the
episode. A terminal candidate is stored in the transition, while the scan carry moves
to a freshly sampled reset state. Keeping those two states distinct is required for
correct terminal auditing and for continuing a fixed-length vectorized rollout.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import NamedTuple, Protocol, TypeVar, cast

import jax
import jax.numpy as jnp
from fly_ruler_std.runtime.env import State

from .types import DoneFn, ObsFn, PolicyFn, ResetSampler, RewardFn, Transition

EnvInfoT = TypeVar("EnvInfoT", covariant=True)


class RolloutCarry(NamedTuple):
    """Dynamic state carried between iterations of ``jax.lax.scan``."""

    state: State[jax.Array]
    obs: jax.Array
    key: jax.Array


class Rollout(NamedTuple):
    """Transitions collected over one horizon and the state used by the next call."""

    transitions: Transition
    final_state: State[jax.Array]
    final_obs: jax.Array


class RolloutEnv(Protocol[EnvInfoT]):
    """Minimum environment contract required by the generic rollout."""

    def step(
        self, state: State[jax.Array], action: jax.Array
    ) -> tuple[State[jax.Array], EnvInfoT]: ...


def select_state(
    when_true: State[jax.Array],
    when_false: State[jax.Array],
    predicate: jax.Array,
) -> State[jax.Array]:
    """Select matching leaves from two shape-identical State PyTrees.

    This is shared with PPO because a Python branch cannot depend on a traced done
    value. Both states must have identical PyTree structure and leaf shapes.
    """

    return cast(
        State[jax.Array],
        jax.tree.map(
            lambda true_value, false_value: jnp.where(
                predicate, true_value, false_value
            ),
            when_true,
            when_false,
        ),
    )


def create_rollout_fn(
    env: RolloutEnv[EnvInfoT],
    *,
    obs_fn: ObsFn,
    reward_fn: RewardFn[EnvInfoT],
    done_fn: DoneFn[EnvInfoT],
    reset_sampler: ResetSampler,
    horizon: int,
) -> Callable[[State[jax.Array], jax.Array, PolicyFn], Rollout]:
    """Create a fixed-horizon, single-environment JAX rollout.

    The returned function splits one key per step into policy, reset, and next-step
    keys. The environment contract itself is deterministic; stochastic dynamics must
    therefore carry their own key in ``State.custom_data``.

    Raises:
        ValueError: If ``horizon`` is not positive.
    """

    if horizon <= 0:
        raise ValueError("rollout horizon must be positive")

    def rollout(
        initial_state: State[jax.Array],
        key: jax.Array,
        policy_fn: PolicyFn,
    ) -> Rollout:
        initial_carry = RolloutCarry(initial_state, obs_fn(initial_state), key)

        def scan_step(carry: RolloutCarry, _: None) -> tuple[RolloutCarry, Transition]:
            action_key, reset_key, next_key = jax.random.split(carry.key, 3)
            action, policy_metrics = policy_fn(carry.obs, action_key)
            candidate_state, env_info = env.step(carry.state, action)
            reward, reward_metrics = reward_fn(
                carry.state, action, candidate_state, env_info
            )
            duplicate_metrics = policy_metrics.keys() & reward_metrics.keys()
            if duplicate_metrics:
                raise ValueError(
                    f"policy and reward metrics overlap: {sorted(duplicate_metrics)}"
                )
            done = done_fn(carry.state, action, candidate_state, env_info)
            reset_state = reset_sampler(reset_key)
            candidate_obs = obs_fn(candidate_state)
            reset_obs = obs_fn(reset_state)

            # Transition.next_obs describes the action's actual terminal candidate.
            # The scan carry instead uses the reset state when the episode ended.
            next_state = select_state(reset_state, candidate_state, done.done)
            next_obs = jnp.where(done.done, reset_obs, candidate_obs)
            transition = Transition(
                obs=carry.obs,
                action=action,
                reward=reward,
                next_obs=candidate_obs,
                done=done.done,
                success=done.success,
                failure=done.failure,
                timeout=done.timeout,
                metrics={**policy_metrics, **reward_metrics},
            )
            return RolloutCarry(next_state, next_obs, next_key), transition

        final_carry, transitions = jax.lax.scan(
            scan_step,
            initial_carry,
            xs=None,
            length=horizon,
        )
        return Rollout(transitions, final_carry.state, final_carry.obs)

    return rollout


def make_fixed_reset_sampler(state: State[jax.Array]) -> ResetSampler:
    """Adapt one constant state to the keyed ``ResetSampler`` protocol."""

    def reset_sampler(key: jax.Array) -> State[jax.Array]:
        del key
        return state

    return reset_sampler
