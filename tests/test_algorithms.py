from __future__ import annotations

from pathlib import Path
from typing import Any

import jax
import jax.numpy as jnp
import numpy as np

from fly_ruler_rl import DoneInfo, ExperimentLogger, State
from fly_ruler_rl.algorithms import dpc, pidm, ppo, sac
from fly_ruler_rl.rollout import create_rollout_fn, make_fixed_reset_sampler
from fly_ruler_rl.types import zero_reward


def _state(x: jax.Array | None = None) -> State[jax.Array]:
    value = jnp.zeros((2,)) if x is None else x
    return State(
        step_count=jnp.asarray(0),
        t=jnp.asarray(0.0),
        x=value,
        xd=jnp.zeros((0,)),
        p=jnp.zeros((0,)),
        u=jnp.zeros((1,)),
        y=value,
        effects=jnp.zeros((0,)),
    )


class ToyEnv:
    def step(
        self, state: State[jax.Array], action: jax.Array
    ) -> tuple[State[jax.Array], dict[str, Any]]:
        next_x = state.x + jnp.array([action[0], -0.1 * state.x[1]])
        next_state = State(
            step_count=state.step_count + 1,
            t=state.t + 0.1,
            x=next_x,
            xd=state.xd,
            p=state.p,
            u=action,
            y=next_x,
            effects=state.effects,
        )
        return next_state, {"effects": next_state.effects}


def _obs(state: State[jax.Array]) -> jax.Array:
    return state.y


def _done(
    state: State[jax.Array],
    action: jax.Array,
    next_state: State[jax.Array],
    info: dict[str, Any],
) -> DoneInfo:
    del state, action, info
    timeout = next_state.step_count >= 3
    value = jnp.asarray(False)
    return DoneInfo(done=timeout, success=value, failure=value, timeout=timeout)


def test_rollout_hooks_are_jittable() -> None:
    env = ToyEnv()
    initial = _state()
    rollout_fn = create_rollout_fn(
        env,  # type: ignore[arg-type]
        obs_fn=_obs,
        reward_fn=zero_reward,
        done_fn=_done,
        reset_sampler=make_fixed_reset_sampler(initial),
        horizon=4,
    )

    def policy(
        obs: jax.Array, key: jax.Array
    ) -> tuple[jax.Array, dict[str, jax.Array]]:
        del obs, key
        return jnp.array([0.1]), {}

    rollout = jax.jit(lambda key: rollout_fn(initial, key, policy))(jax.random.key(0))

    assert rollout.transitions.obs.shape == (4, 2)
    assert rollout.transitions.action.shape == (4, 1)
    assert rollout.transitions.done.shape == (4,)


def test_ppo_gae_and_update_are_finite() -> None:
    rewards = jnp.ones((4,))
    values = jnp.zeros((4,))
    next_values = jnp.zeros((4,))
    masks = jnp.ones((4,))
    advantages, returns = ppo.calculate_gae(
        rewards,
        values,
        next_values,
        masks,
        gamma=0.99,
        gae_lambda=0.95,
    )
    assert advantages.shape == (4,)
    assert returns.shape == (4,)

    train_state = ppo.create_train_state(
        jax.random.key(1), obs_dim=2, action_dim=1, hidden_dim=8, num_blocks=1
    )
    batch = ppo.PPOBatch(
        actor_obs=jnp.zeros((8, 2)),
        critic_obs=jnp.zeros((8, 2)),
        actions=jnp.zeros((8, 1)),
        old_log_probs=jnp.zeros((8,)),
        advantages=jnp.ones((8,)),
        returns=jnp.ones((8,)),
        old_values=jnp.zeros((8,)),
    )
    _, metrics = ppo.update_minibatch(train_state, batch, config=ppo.PPOConfig())

    assert np.isfinite(np.asarray(metrics.actor_loss))
    assert np.isfinite(np.asarray(metrics.critic_loss))


def test_sac_replay_and_update_are_finite() -> None:
    buffer = sac.create_replay_buffer(capacity=16, obs_dim=2, action_dim=1)
    batch = sac.SACBatch(
        obs=jnp.zeros((8, 2)),
        actions=jnp.zeros((8, 1)),
        rewards=jnp.ones((8,)),
        next_obs=jnp.ones((8, 2)) * 0.1,
        dones=jnp.zeros((8,)),
    )
    buffer = sac.replay_add(buffer, batch)
    sample = sac.replay_sample(buffer, jax.random.key(2), 4)

    assert sample.obs.shape == (4, 2)
    assert sample.actions.shape == (4, 1)

    train_state = sac.create_train_state(
        jax.random.key(3), obs_dim=2, action_dim=1, hidden_dim=8, num_blocks=1
    )
    _, metrics = sac.update_minibatch(
        train_state,
        sample,
        jax.random.key(4),
        config=sac.SACConfig(),
    )

    assert np.isfinite(np.asarray(metrics.actor_loss))
    assert np.isfinite(np.asarray(metrics.q1_loss))
    assert np.isfinite(np.asarray(metrics.alpha))


def test_dpc_pidm_train_steps_are_finite() -> None:
    env = ToyEnv()
    initial = _state()

    dpc_state = dpc.create_train_state(
        jax.random.key(5), obs_dim=2, action_dim=1, hidden_dim=8, num_blocks=1
    )
    dpc_step = dpc.create_train_step(
        env,
        obs_fn=_obs,
        reward_fn=zero_reward,
        done_fn=_done,
        reset_sampler=make_fixed_reset_sampler(initial),
        loss_fn=dpc.mse_observation_loss(jnp.zeros((2,))),
        config=dpc.DPCConfig(horizon=4),
    )
    _, _, dpc_outputs = dpc_step(dpc_state, initial, jax.random.key(6))

    pidm_state = pidm.create_train_state(
        jax.random.key(7), obs_dim=2, action_dim=1, hidden_dim=8, num_blocks=1
    )
    pidm_step = pidm.create_train_step(
        env,
        obs_fn=_obs,
        reward_fn=zero_reward,
        done_fn=_done,
        reset_sampler=make_fixed_reset_sampler(initial),
        loss_fn=pidm.finite_difference_matching_loss(jnp.zeros((2,))),
        config=pidm.PIDMConfig(horizon=4),
    )
    _, _, pidm_outputs = pidm_step(pidm_state, initial, jax.random.key(8))

    assert np.isfinite(np.asarray(dpc_outputs.loss))
    assert np.isfinite(np.asarray(pidm_outputs.loss))


def test_experiment_logger_outputs_files(tmp_path: Path) -> None:
    with ExperimentLogger(
        tmp_path,
        run_name="smoke",
        config={"algorithm": "ppo"},
        seed=123,
        use_tensorboard=True,
    ) as logger:
        logger.log_metrics(1, {"train/loss": jnp.asarray(1.25)})
        logger.register_checkpoint(tmp_path / "fake.ckpt", 1, kind="test")

    run_dir = tmp_path / "smoke"
    assert (run_dir / "metrics.jsonl").exists()
    assert (run_dir / "metrics.csv").exists()
    assert (run_dir / "config.toml").exists()
    assert (run_dir / "run_manifest.json").exists()
    assert list(run_dir.glob("events.out.tfevents.*"))
