from __future__ import annotations

import jax
import jax.numpy as jnp

from fly_ruler_rl import DoneInfo, State
from fly_ruler_rl.algorithms import ppo


class ToyEnvironment:
    def step(
        self, state: State[jax.Array], action: jax.Array
    ) -> tuple[State[jax.Array], dict[str, jax.Array]]:
        next_x = state.x + action
        return State(
            step_count=state.step_count + 1,
            t=state.t + 0.1,
            x=next_x,
            xd=state.xd,
            p=state.p,
            u=action,
            y=next_x,
            effects=state.effects,
        ), {"position": next_x}


def reset(key: jax.Array) -> State[jax.Array]:
    x = 0.05 * jax.random.normal(key, (1,))
    return State(
        step_count=jnp.asarray(0),
        t=jnp.asarray(0.0),
        x=x,
        xd=jnp.zeros((0,)),
        p=jnp.zeros((0,)),
        u=jnp.zeros((1,)),
        y=x,
        effects=jnp.zeros((0,)),
    )


def observation(state: State[jax.Array]) -> jax.Array:
    return state.y


def reward(
    state: State[jax.Array],
    action: jax.Array,
    next_state: State[jax.Array],
    info: dict[str, jax.Array],
) -> tuple[jax.Array, dict[str, jax.Array]]:
    del state, action, info
    value = -jnp.sum(jnp.square(next_state.y))
    return value, {"reward/position": value}


def done(
    state: State[jax.Array],
    action: jax.Array,
    next_state: State[jax.Array],
    info: dict[str, jax.Array],
) -> DoneInfo:
    del state, action, info
    timeout = next_state.step_count >= 8
    false = jnp.asarray(False)
    return DoneInfo(timeout, false, false, timeout)


environment = ToyEnvironment()
config = ppo.PPOConfig(update_epochs=1, mini_batch_size=4)
train_state = ppo.create_train_state(
    jax.random.key(0),
    actor_obs_dim=1,
    critic_obs_dim=1,
    action_dim=1,
    hidden_dim=8,
    num_blocks=1,
    config=config,
)
initial_states = jax.vmap(reset)(jax.random.split(jax.random.key(1), 2))
carry = ppo.PPOTrainingCarry(
    train_state=train_state,
    environment_state=initial_states,
    key=jax.random.key(2),
)
update = jax.jit(
    ppo.create_ppo_update_fn(
        environment,
        actor_obs_fn=observation,
        critic_obs_fn=observation,
        reward_fn=reward,
        done_fn=done,
        reset_sampler=reset,
        horizon=2,
        config=config,
    )
)
next_carry, output = update(carry)
assert next_carry.environment_state.x.shape == (2, 1)
assert jnp.isfinite(output.optimization.actor_loss)
