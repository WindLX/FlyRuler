from __future__ import annotations

import warnings
from pathlib import Path
from typing import Any, NamedTuple

import jax
import jax.numpy as jnp
import numpy as np
from flax import nnx
from fly_ruler_std.runtime.env import State

from fly_ruler_rl import CheckpointManager, DoneInfo, TrainingProgress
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


def _assert_pytrees_equal(expected: object, actual: object) -> None:
    for expected_leaf, actual_leaf in zip(
        jax.tree.leaves(expected), jax.tree.leaves(actual), strict=True
    ):
        assert isinstance(expected_leaf, jax.Array)
        assert isinstance(actual_leaf, jax.Array)
        if jnp.issubdtype(expected_leaf.dtype, jax.dtypes.prng_key):
            np.testing.assert_array_equal(
                jax.random.key_data(actual_leaf), jax.random.key_data(expected_leaf)
            )
        else:
            np.testing.assert_array_equal(actual_leaf, expected_leaf)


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
        env,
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
        jax.random.key(1),
        actor_obs_dim=2,
        critic_obs_dim=2,
        action_dim=1,
        hidden_dim=8,
        num_blocks=1,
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


def test_ppo_multi_epoch_update_supports_asymmetric_observations() -> None:
    config = ppo.PPOConfig(update_epochs=3, mini_batch_size=4)
    train_state = ppo.create_train_state(
        jax.random.key(20),
        actor_obs_dim=3,
        critic_obs_dim=5,
        action_dim=2,
        hidden_dim=8,
        num_blocks=1,
        config=config,
    )
    batch = ppo.PPOBatch(
        actor_obs=jnp.zeros((12, 3)),
        critic_obs=jnp.zeros((12, 5)),
        actions=jnp.zeros((12, 2)),
        old_log_probs=jnp.zeros((12,)),
        advantages=jnp.linspace(-1.0, 1.0, 12),
        returns=jnp.ones((12,)),
        old_values=jnp.zeros((12,)),
    )

    update = jax.jit(
        lambda state, samples, key: ppo.update_epochs(
            state, samples, key, config=config
        )
    )
    _, metrics = update(train_state, batch, jax.random.key(21))

    assert np.isfinite(np.asarray(metrics.actor_loss))
    assert np.isfinite(np.asarray(metrics.critic_loss))
    assert np.isfinite(np.asarray(metrics.approx_kl))


def test_ppo_multi_epoch_update_rejects_partial_minibatch() -> None:
    config = ppo.PPOConfig(update_epochs=1, mini_batch_size=5)
    train_state = ppo.create_train_state(
        jax.random.key(22),
        actor_obs_dim=2,
        critic_obs_dim=2,
        action_dim=1,
        hidden_dim=8,
        num_blocks=1,
        config=config,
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

    with np.testing.assert_raises_regex(ValueError, "mini_batch_size"):
        ppo.update_epochs(train_state, batch, jax.random.key(23), config=config)


def test_ppo_behavior_cloning_warm_start_reduces_actor_error() -> None:
    train_state = ppo.create_train_state(
        jax.random.key(30),
        actor_obs_dim=2,
        critic_obs_dim=2,
        action_dim=1,
        hidden_dim=16,
        num_blocks=1,
    )
    observations = jax.random.normal(jax.random.key(31), (64, 2))
    targets = jnp.tanh(observations[:, :1] - 0.5 * observations[:, 1:])
    initial_error = jnp.mean(
        jnp.square(train_state.actor.mean_action(observations) - targets)
    )
    clone = jax.jit(
        lambda state: ppo.behavior_cloning_epochs(
            state,
            observations,
            targets,
            jax.random.key(32),
            epochs=200,
            mini_batch_size=16,
        )
    )
    updated_state, final_loss = clone(train_state)
    final_error = jnp.mean(
        jnp.square(updated_state.actor.mean_action(observations) - targets)
    )

    assert np.asarray(final_loss) < np.asarray(initial_error)
    assert np.asarray(final_error) < 0.1 * np.asarray(initial_error)

    predictions_before_reset = updated_state.actor.mean_action(observations)
    reset_state = ppo.reset_optimizer_state(updated_state, config=ppo.PPOConfig())
    np.testing.assert_allclose(
        reset_state.actor.mean_action(observations), predictions_before_reset
    )


def test_ppo_batched_rollout_builds_complete_asymmetric_batch() -> None:
    env = ToyEnv()
    initial = _state()
    batched_initial = jax.tree.map(lambda value: jnp.stack([value, value]), initial)

    def critic_obs(state: State[jax.Array]) -> jax.Array:
        return jnp.concatenate([state.y, jnp.atleast_1d(state.t)])

    config = ppo.PPOConfig(update_epochs=2, mini_batch_size=4)
    train_state = ppo.create_train_state(
        jax.random.key(24),
        actor_obs_dim=2,
        critic_obs_dim=3,
        action_dim=1,
        hidden_dim=8,
        num_blocks=1,
        config=config,
    )
    rollout_fn = ppo.create_ppo_rollout_fn(
        env,
        actor_obs_fn=_obs,
        critic_obs_fn=critic_obs,
        reward_fn=zero_reward,
        done_fn=_done,
        reset_sampler=make_fixed_reset_sampler(initial),
        horizon=4,
    )
    collect = jax.jit(
        lambda state, initial_states, keys: ppo.batch_ppo_rollout(
            rollout_fn, state, initial_states, keys
        )
    )
    rollout = collect(
        train_state,
        batched_initial,
        jax.random.split(jax.random.key(25), 2),
    )
    batch = ppo.rollout_to_batch(rollout, config=config)

    assert batch.actor_obs.shape == (8, 2)
    assert batch.critic_obs.shape == (8, 3)
    assert batch.actions.shape == (8, 1)
    assert batch.old_log_probs.shape == (8,)
    assert batch.advantages.shape == (8,)
    assert int(jnp.sum(rollout.transitions.done)) == 2


def test_ppo_vision_actor_supports_asymmetric_jitted_update() -> None:
    config = ppo.PPOConfig(update_epochs=2, mini_batch_size=4)
    train_state = ppo.create_train_state(
        jax.random.key(40),
        actor_obs_dim=8 * 8 + 3,
        critic_obs_dim=7,
        action_dim=4,
        hidden_dim=32,
        network="vision",
        vision_depth_shape=(8, 8),
        vision_state_dim=3,
        vision_encoder_channels=(4, 8),
        vision_latent_dim=16,
        config=config,
    )
    actor_observations = jax.random.uniform(jax.random.key(41), (8, 67))
    actions, log_prob = jax.vmap(train_state.actor.sample_action)(
        actor_observations, jax.random.split(jax.random.key(42), 8)
    )
    batch = ppo.PPOBatch(
        actor_obs=actor_observations,
        critic_obs=jnp.zeros((8, 7)),
        actions=actions,
        old_log_probs=log_prob,
        advantages=jnp.linspace(-1.0, 1.0, 8),
        returns=jnp.ones((8,)),
        old_values=jnp.zeros((8,)),
    )
    update = jax.jit(
        lambda state: ppo.update_epochs(state, batch, jax.random.key(43), config=config)
    )
    _, metrics = update(train_state)

    assert actions.shape == (8, 4)
    assert np.isfinite(np.asarray(metrics.actor_loss))
    assert np.isfinite(np.asarray(metrics.critic_loss))


def test_recurrent_vision_ppo_preserves_sequences_and_resets_hidden() -> None:
    env = ToyEnv()
    initial = _state()
    batched_initial = jax.tree.map(lambda value: jnp.stack([value, value]), initial)

    def vision_obs(state: State[jax.Array]) -> jax.Array:
        return jnp.concatenate([jnp.zeros((64,)), state.y])

    config = ppo.PPOConfig(update_epochs=2, mini_batch_size=6)
    train_state = ppo.create_recurrent_train_state(
        jax.random.key(44),
        actor_obs_dim=66,
        critic_obs_dim=2,
        action_dim=1,
        vision_depth_shape=(8, 8),
        vision_state_dim=2,
        vision_encoder_channels=(4, 8),
        vision_latent_dim=8,
        recurrent_dim=6,
        hidden_dim=12,
        config=config,
    )
    rollout_fn = ppo.create_recurrent_ppo_rollout_fn(
        env,
        actor_obs_fn=vision_obs,
        critic_obs_fn=_obs,
        reward_fn=zero_reward,
        done_fn=_done,
        reset_sampler=make_fixed_reset_sampler(initial),
        horizon=3,
    )
    collect = jax.jit(
        lambda state, states, hidden, keys: ppo.batch_recurrent_ppo_rollout(
            rollout_fn, state, states, hidden, keys
        )
    )
    rollout = collect(
        train_state,
        batched_initial,
        train_state.actor.initial_hidden((2,)),
        jax.random.split(jax.random.key(45), 2),
    )
    batch = ppo.recurrent_rollout_to_batch(rollout, config=config)

    assert batch.actor_obs.shape == (2, 3, 66)
    assert batch.actions.shape == (2, 3, 1)
    assert batch.initial_actor_hidden.shape == (2, 6)
    np.testing.assert_allclose(rollout.final_actor_hidden, 0.0)
    assert int(jnp.sum(batch.dones)) == 2

    update = jax.jit(
        lambda state, samples: ppo.update_recurrent_epochs(
            state, samples, jax.random.key(46), config=config
        )
    )
    _, metrics = update(train_state, batch)
    assert np.isfinite(np.asarray(metrics.actor_loss))
    assert np.isfinite(np.asarray(metrics.critic_loss))


def test_recurrent_behavior_cloning_rejects_time_shuffling_minibatch() -> None:
    train_state = ppo.create_recurrent_train_state(
        jax.random.key(47),
        actor_obs_dim=66,
        critic_obs_dim=2,
        action_dim=1,
        vision_depth_shape=(8, 8),
        vision_state_dim=2,
        vision_encoder_channels=(4,),
        vision_latent_dim=8,
        recurrent_dim=6,
        hidden_dim=12,
    )
    with np.testing.assert_raises_regex(ValueError, "sequence length"):
        ppo.recurrent_behavior_cloning_epochs(
            train_state,
            jnp.zeros((2, 3, 66)),
            jnp.zeros((2, 3, 1)),
            jnp.zeros((2, 3), dtype=bool),
            jax.random.key(48),
            epochs=1,
            mini_batch_size=4,
        )


class _FeedForwardResumeRuntime(NamedTuple):
    environment_state: State[jax.Array]
    key: jax.Array
    progress: TrainingProgress


class _RecurrentResumeRuntime(NamedTuple):
    environment_state: State[jax.Array]
    actor_hidden: jax.Array
    key: jax.Array
    progress: TrainingProgress


def test_feed_forward_ppo_update_is_exact_across_snapshot_resume(
    tmp_path: Path,
) -> None:
    env = ToyEnv()
    initial = _state()
    initial_states = jax.tree.map(lambda value: jnp.stack([value, value]), initial)
    config = ppo.PPOConfig(update_epochs=1, mini_batch_size=4)

    def create_carry() -> ppo.PPOTrainingCarry:
        return ppo.PPOTrainingCarry(
            train_state=ppo.create_train_state(
                jax.random.key(60),
                actor_obs_dim=2,
                critic_obs_dim=2,
                action_dim=1,
                hidden_dim=8,
                num_blocks=1,
                config=config,
            ),
            environment_state=initial_states,
            key=jax.random.key(61),
        )

    update = jax.jit(
        ppo.create_ppo_update_fn(
            env,
            actor_obs_fn=_obs,
            critic_obs_fn=_obs,
            reward_fn=zero_reward,
            done_fn=_done,
            reset_sampler=make_fixed_reset_sampler(initial),
            horizon=2,
            config=config,
        )
    )
    uninterrupted = create_carry()
    uninterrupted_outputs: ppo.PPOUpdateOutput | None = None
    for _ in range(3):
        uninterrupted, uninterrupted_outputs = update(uninterrupted)

    interrupted = create_carry()
    interrupted, _ = update(interrupted)
    runtime = _FeedForwardResumeRuntime(
        environment_state=interrupted.environment_state,
        key=interrupted.key,
        progress=TrainingProgress(1, 4, 0.5),
    )
    manager = CheckpointManager(tmp_path, config_sha256="c" * 64)
    snapshot = manager.save_snapshot("training", 1, interrupted.train_state, runtime)
    template = create_carry()
    restored = manager.restore_snapshot(
        snapshot,
        template.train_state,
        _FeedForwardResumeRuntime(
            environment_state=template.environment_state,
            key=template.key,
            progress=TrainingProgress(0, 0, 0.0),
        ),
    )
    resumed = ppo.PPOTrainingCarry(
        train_state=restored.train_state,
        environment_state=restored.runtime_state.environment_state,
        key=restored.runtime_state.key,
    )
    resumed_outputs: ppo.PPOUpdateOutput | None = None
    for _ in range(2):
        resumed, resumed_outputs = update(resumed)
    manager.close()

    _assert_pytrees_equal(uninterrupted, resumed)
    assert uninterrupted_outputs is not None and resumed_outputs is not None
    _assert_pytrees_equal(uninterrupted_outputs, resumed_outputs)
    verification_rollout = ppo.create_ppo_rollout_fn(
        env,
        actor_obs_fn=_obs,
        critic_obs_fn=_obs,
        reward_fn=zero_reward,
        done_fn=_done,
        reset_sampler=make_fixed_reset_sampler(initial),
        horizon=2,
    )
    _assert_pytrees_equal(
        ppo.batch_ppo_rollout(
            verification_rollout,
            uninterrupted.train_state,
            uninterrupted.environment_state,
            jax.random.split(uninterrupted.key, 2),
        ),
        ppo.batch_ppo_rollout(
            verification_rollout,
            resumed.train_state,
            resumed.environment_state,
            jax.random.split(resumed.key, 2),
        ),
    )


def test_recurrent_ppo_update_is_exact_across_snapshot_resume(
    tmp_path: Path,
) -> None:
    env = ToyEnv()
    initial = _state()
    initial_states = jax.tree.map(lambda value: jnp.stack([value, value]), initial)

    def vision_obs(state: State[jax.Array]) -> jax.Array:
        return jnp.concatenate([jnp.zeros((64,)), state.y])

    config = ppo.PPOConfig(update_epochs=1, mini_batch_size=4)

    def create_carry() -> ppo.RecurrentPPOTrainingCarry:
        train_state = ppo.create_recurrent_train_state(
            jax.random.key(62),
            actor_obs_dim=66,
            critic_obs_dim=2,
            action_dim=1,
            vision_depth_shape=(8, 8),
            vision_state_dim=2,
            vision_encoder_channels=(4,),
            vision_latent_dim=8,
            recurrent_dim=6,
            hidden_dim=12,
            config=config,
        )
        return ppo.RecurrentPPOTrainingCarry(
            train_state=train_state,
            environment_state=initial_states,
            actor_hidden=train_state.actor.initial_hidden((2,)),
            key=jax.random.key(63),
        )

    update = jax.jit(
        ppo.create_recurrent_ppo_update_fn(
            env,
            actor_obs_fn=vision_obs,
            critic_obs_fn=_obs,
            reward_fn=zero_reward,
            done_fn=_done,
            reset_sampler=make_fixed_reset_sampler(initial),
            horizon=2,
            config=config,
        )
    )
    uninterrupted = create_carry()
    uninterrupted_outputs: ppo.PPOUpdateOutput | None = None
    for _ in range(3):
        uninterrupted, uninterrupted_outputs = update(uninterrupted)

    interrupted = create_carry()
    interrupted, _ = update(interrupted)
    runtime = _RecurrentResumeRuntime(
        environment_state=interrupted.environment_state,
        actor_hidden=interrupted.actor_hidden,
        key=interrupted.key,
        progress=TrainingProgress(1, 4, 0.5),
    )
    manager = CheckpointManager(tmp_path, config_sha256="d" * 64)
    snapshot = manager.save_snapshot(
        "recurrent_training", 1, interrupted.train_state, runtime
    )
    template = create_carry()
    restored = manager.restore_snapshot(
        snapshot,
        template.train_state,
        _RecurrentResumeRuntime(
            environment_state=template.environment_state,
            actor_hidden=template.actor_hidden,
            key=template.key,
            progress=TrainingProgress(0, 0, 0.0),
        ),
    )
    resumed = ppo.RecurrentPPOTrainingCarry(
        train_state=restored.train_state,
        environment_state=restored.runtime_state.environment_state,
        actor_hidden=restored.runtime_state.actor_hidden,
        key=restored.runtime_state.key,
    )
    resumed_outputs: ppo.PPOUpdateOutput | None = None
    for _ in range(2):
        resumed, resumed_outputs = update(resumed)
    manager.close()

    _assert_pytrees_equal(uninterrupted, resumed)
    assert uninterrupted_outputs is not None and resumed_outputs is not None
    _assert_pytrees_equal(uninterrupted_outputs, resumed_outputs)
    verification_rollout = ppo.create_recurrent_ppo_rollout_fn(
        env,
        actor_obs_fn=vision_obs,
        critic_obs_fn=_obs,
        reward_fn=zero_reward,
        done_fn=_done,
        reset_sampler=make_fixed_reset_sampler(initial),
        horizon=2,
    )
    _assert_pytrees_equal(
        ppo.batch_recurrent_ppo_rollout(
            verification_rollout,
            uninterrupted.train_state,
            uninterrupted.environment_state,
            uninterrupted.actor_hidden,
            jax.random.split(uninterrupted.key, 2),
        ),
        ppo.batch_recurrent_ppo_rollout(
            verification_rollout,
            resumed.train_state,
            resumed.environment_state,
            resumed.actor_hidden,
            jax.random.split(resumed.key, 2),
        ),
    )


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
    tau = 0.25
    target_before = [
        np.asarray(value).copy()
        for value in jax.tree.leaves(nnx.state(train_state.target_q1, nnx.Param))
    ]
    train_state, metrics = sac.update_minibatch(
        train_state,
        sample,
        jax.random.key(4),
        config=sac.SACConfig(tau=tau),
    )

    assert np.isfinite(np.asarray(metrics.actor_loss))
    assert np.isfinite(np.asarray(metrics.q1_loss))
    assert np.isfinite(np.asarray(metrics.alpha))
    critic_after = jax.tree.leaves(nnx.state(train_state.q1, nnx.Param))
    target_after = jax.tree.leaves(nnx.state(train_state.target_q1, nnx.Param))
    for before, critic, target in zip(
        target_before, critic_after, target_after, strict=True
    ):
        np.testing.assert_allclose(
            np.asarray(target),
            (1.0 - tau) * before + tau * np.asarray(critic),
            rtol=1.0e-6,
            atol=1.0e-7,
        )


def test_sac_update_is_jittable() -> None:
    config = sac.SACConfig()
    train_state = sac.create_train_state(
        jax.random.key(30), obs_dim=2, action_dim=1, hidden_dim=8, num_blocks=1
    )
    batch = sac.SACBatch(
        obs=jnp.zeros((8, 2)),
        actions=jnp.zeros((8, 1)),
        rewards=jnp.ones((8,)),
        next_obs=jnp.ones((8, 2)) * 0.1,
        dones=jnp.zeros((8,)),
    )

    update = jax.jit(
        lambda state, samples, key: sac.update_minibatch(
            state, samples, key, config=config
        )
    )
    _, metrics = update(train_state, batch, jax.random.key(31))

    assert np.isfinite(np.asarray(metrics.actor_loss))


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


def test_sac_replay_x64_input_uses_declared_storage_dtype_without_warning() -> None:
    with jax.enable_x64(), warnings.catch_warnings():
        warnings.simplefilter("error", FutureWarning)
        for dtype in (jnp.float32, jnp.float64):
            buffer = sac.create_replay_buffer(4, 2, 1, dtype=dtype)
            batch = sac.SACBatch(
                obs=jnp.full((2, 2), 1.25, dtype=jnp.float64),
                actions=jnp.full((2, 1), 0.5, dtype=jnp.float64),
                rewards=jnp.full((2,), 2.0, dtype=jnp.float64),
                next_obs=jnp.full((2, 2), 3.0, dtype=jnp.float64),
                dones=jnp.ones((2,), dtype=jnp.float64),
            )
            for add in (sac.replay_add, jax.jit(sac.replay_add)):
                result = add(buffer, batch)
                for stored, expected in zip(result[:5], batch, strict=True):
                    assert stored.dtype == dtype
                    np.testing.assert_array_equal(stored[:2], expected)
                assert int(result.length) == 2
