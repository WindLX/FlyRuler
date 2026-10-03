"""Explicit feed-forward and recurrent Proximal Policy Optimization primitives.

The public update factories compose exactly one device-side update: collect a fixed
horizon, compute generalized advantage estimates, optimize shuffled minibatches, and
return every state needed by the next call.  Experiment lifecycle, logging,
checkpoint cadence, curriculum, and evaluation remain visible in the host script.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import NamedTuple, TypeVar

import jax
import jax.numpy as jnp
import optax
from flax import nnx
from fly_ruler_std.runtime.env import State

from fly_ruler_rl.nn import (
    RecurrentVisionStateActor,
    TanhGaussianActor,
    ValueNetwork,
    VisionStateActor,
)
from fly_ruler_rl.rollout import RolloutEnv, select_state
from fly_ruler_rl.types import DoneFn, ObsFn, ResetSampler, RewardFn

EnvInfoT = TypeVar("EnvInfoT")


@dataclass(frozen=True)
class PPOConfig:
    update_epochs: int = 4
    mini_batch_size: int = 256
    gamma: float = 0.99
    gae_lambda: float = 0.95
    clip_range: float = 0.2
    entropy_coef: float = 0.01
    value_clip_range: float | None = 0.2
    target_kl: float = 0.03
    actor_lr: float = 3e-4
    critic_lr: float = 3e-4
    weight_decay: float = 0.0
    max_grad_norm: float = 1.0


type PPOActor = TanhGaussianActor | VisionStateActor


class PPOTrainState(NamedTuple):
    actor: PPOActor
    critic: ValueNetwork
    actor_optimizer: nnx.Optimizer[PPOActor]
    critic_optimizer: nnx.Optimizer[ValueNetwork]


class RecurrentPPOTrainState(NamedTuple):
    actor: RecurrentVisionStateActor
    critic: ValueNetwork
    actor_optimizer: nnx.Optimizer[RecurrentVisionStateActor]
    critic_optimizer: nnx.Optimizer[ValueNetwork]


class PPOBatch(NamedTuple):
    actor_obs: jax.Array
    critic_obs: jax.Array
    actions: jax.Array
    old_log_probs: jax.Array
    advantages: jax.Array
    returns: jax.Array
    old_values: jax.Array


class PPOTransition(NamedTuple):
    actor_obs: jax.Array
    critic_obs: jax.Array
    action: jax.Array
    log_prob: jax.Array
    reward: jax.Array
    value: jax.Array
    next_value: jax.Array
    done: jax.Array
    success: jax.Array
    failure: jax.Array
    timeout: jax.Array


class PPORolloutCarry(NamedTuple):
    state: State[jax.Array]
    actor_obs: jax.Array
    critic_obs: jax.Array
    key: jax.Array


class PPORollout(NamedTuple):
    transitions: PPOTransition
    final_state: State[jax.Array]
    final_actor_obs: jax.Array
    final_critic_obs: jax.Array


class RecurrentPPOBatch(NamedTuple):
    actor_obs: jax.Array
    critic_obs: jax.Array
    actions: jax.Array
    old_log_probs: jax.Array
    advantages: jax.Array
    returns: jax.Array
    old_values: jax.Array
    dones: jax.Array
    initial_actor_hidden: jax.Array


class RecurrentPPORolloutCarry(NamedTuple):
    state: State[jax.Array]
    actor_obs: jax.Array
    critic_obs: jax.Array
    actor_hidden: jax.Array
    key: jax.Array


class RecurrentPPORollout(NamedTuple):
    transitions: PPOTransition
    initial_actor_hidden: jax.Array
    final_state: State[jax.Array]
    final_actor_obs: jax.Array
    final_critic_obs: jax.Array
    final_actor_hidden: jax.Array


class PPOMetrics(NamedTuple):
    actor_loss: jax.Array
    critic_loss: jax.Array
    entropy: jax.Array
    approx_kl: jax.Array
    clip_fraction: jax.Array
    explained_variance: jax.Array

    def as_dict(self) -> dict[str, jax.Array]:
        return {
            "ppo/actor_loss": self.actor_loss,
            "ppo/critic_loss": self.critic_loss,
            "ppo/entropy": self.entropy,
            "ppo/approx_kl": self.approx_kl,
            "ppo/clip_fraction": self.clip_fraction,
            "ppo/explained_variance": self.explained_variance,
        }


class PPORolloutMetrics(NamedTuple):
    reward_mean: jax.Array
    reward_std: jax.Array
    done_rate: jax.Array
    success_rate: jax.Array
    failure_rate: jax.Array
    timeout_rate: jax.Array

    def as_dict(self) -> dict[str, jax.Array]:
        return {
            "rollout/reward_mean": self.reward_mean,
            "rollout/reward_std": self.reward_std,
            "rollout/done_rate": self.done_rate,
            "rollout/success_rate": self.success_rate,
            "rollout/failure_rate": self.failure_rate,
            "rollout/timeout_rate": self.timeout_rate,
        }


class PPOUpdateOutput(NamedTuple):
    optimization: PPOMetrics
    rollout: PPORolloutMetrics


class PPOTrainingCarry(NamedTuple):
    train_state: PPOTrainState
    environment_state: State[jax.Array]
    key: jax.Array


class RecurrentPPOTrainingCarry(NamedTuple):
    train_state: RecurrentPPOTrainState
    environment_state: State[jax.Array]
    actor_hidden: jax.Array
    key: jax.Array


def create_train_state(
    key: jax.Array,
    *,
    actor_obs_dim: int,
    critic_obs_dim: int,
    action_dim: int,
    hidden_dim: int = 256,
    num_blocks: int = 2,
    log_std_init: float = -0.7,
    vision_depth_shape: tuple[int, int] | None = None,
    vision_state_dim: int | None = None,
    vision_encoder_channels: tuple[int, ...] = (16, 32, 64),
    vision_latent_dim: int = 128,
    network: str = "mlp",
    config: PPOConfig | None = None,
) -> PPOTrainState:
    cfg = config or PPOConfig()
    actor_key, critic_key = jax.random.split(key)
    actor: PPOActor
    if network == "vision":
        if vision_depth_shape is None or vision_state_dim is None:
            raise ValueError("vision actor requires depth shape and state dimension")
        expected_actor_obs_dim = (
            vision_depth_shape[0] * vision_depth_shape[1] + vision_state_dim
        )
        if actor_obs_dim != expected_actor_obs_dim:
            raise ValueError("vision actor observation dimension is inconsistent")
        actor = VisionStateActor(
            vision_depth_shape,
            vision_state_dim,
            action_dim,
            encoder_channels=vision_encoder_channels,
            latent_dim=vision_latent_dim,
            hidden_dim=hidden_dim,
            log_std_init=log_std_init,
            rngs=nnx.Rngs(params=actor_key),
        )
    else:
        actor = TanhGaussianActor(
            actor_obs_dim,
            action_dim,
            network="residual" if network == "residual" else "mlp",
            hidden_dim=hidden_dim,
            num_blocks=num_blocks,
            log_std_init=log_std_init,
            rngs=nnx.Rngs(params=actor_key),
        )
    critic = ValueNetwork(
        critic_obs_dim,
        network="residual" if network == "residual" else "mlp",
        hidden_dim=hidden_dim,
        num_blocks=num_blocks,
        rngs=nnx.Rngs(params=critic_key),
    )
    actor_tx = optax.chain(
        optax.clip_by_global_norm(cfg.max_grad_norm),
        optax.adamw(cfg.actor_lr, weight_decay=cfg.weight_decay),
    )
    critic_tx = optax.chain(
        optax.clip_by_global_norm(cfg.max_grad_norm),
        optax.adamw(cfg.critic_lr),
    )
    return PPOTrainState(
        actor=actor,
        critic=critic,
        actor_optimizer=nnx.Optimizer(actor, actor_tx, wrt=nnx.Param),
        critic_optimizer=nnx.Optimizer(critic, critic_tx, wrt=nnx.Param),
    )


def create_recurrent_train_state(
    key: jax.Array,
    *,
    actor_obs_dim: int,
    critic_obs_dim: int,
    action_dim: int,
    vision_depth_shape: tuple[int, int],
    vision_state_dim: int,
    vision_encoder_channels: tuple[int, ...] = (16, 32, 64),
    vision_latent_dim: int = 128,
    recurrent_dim: int = 128,
    hidden_dim: int = 256,
    log_std_init: float = -0.7,
    config: PPOConfig | None = None,
) -> RecurrentPPOTrainState:
    """Create a recurrent vision actor and privileged feed-forward critic."""

    expected_actor_obs_dim = (
        vision_depth_shape[0] * vision_depth_shape[1] + vision_state_dim
    )
    if actor_obs_dim != expected_actor_obs_dim:
        raise ValueError("recurrent vision actor observation dimension is inconsistent")
    cfg = config or PPOConfig()
    actor_key, critic_key = jax.random.split(key)
    actor = RecurrentVisionStateActor(
        vision_depth_shape,
        vision_state_dim,
        action_dim,
        encoder_channels=vision_encoder_channels,
        latent_dim=vision_latent_dim,
        recurrent_dim=recurrent_dim,
        hidden_dim=hidden_dim,
        log_std_init=log_std_init,
        rngs=nnx.Rngs(params=actor_key),
    )
    critic = ValueNetwork(
        critic_obs_dim,
        hidden_dim=hidden_dim,
        rngs=nnx.Rngs(params=critic_key),
    )
    actor_tx = optax.chain(
        optax.clip_by_global_norm(cfg.max_grad_norm),
        optax.adamw(cfg.actor_lr, weight_decay=cfg.weight_decay),
    )
    critic_tx = optax.chain(
        optax.clip_by_global_norm(cfg.max_grad_norm),
        optax.adamw(cfg.critic_lr),
    )
    return RecurrentPPOTrainState(
        actor=actor,
        critic=critic,
        actor_optimizer=nnx.Optimizer(actor, actor_tx, wrt=nnx.Param),
        critic_optimizer=nnx.Optimizer(critic, critic_tx, wrt=nnx.Param),
    )


def reset_optimizer_state(
    train_state: PPOTrainState, *, config: PPOConfig
) -> PPOTrainState:
    """Clear optimizer moments when switching from imitation to PPO losses."""

    actor_tx = optax.chain(
        optax.clip_by_global_norm(config.max_grad_norm),
        optax.adamw(config.actor_lr, weight_decay=config.weight_decay),
    )
    critic_tx = optax.chain(
        optax.clip_by_global_norm(config.max_grad_norm),
        optax.adamw(config.critic_lr),
    )
    return train_state._replace(
        actor_optimizer=nnx.Optimizer(train_state.actor, actor_tx, wrt=nnx.Param),
        critic_optimizer=nnx.Optimizer(train_state.critic, critic_tx, wrt=nnx.Param),
    )


def reset_recurrent_optimizer_state(
    train_state: RecurrentPPOTrainState, *, config: PPOConfig
) -> RecurrentPPOTrainState:
    """Clear recurrent actor and critic optimizer moments."""

    actor_tx = optax.chain(
        optax.clip_by_global_norm(config.max_grad_norm),
        optax.adamw(config.actor_lr, weight_decay=config.weight_decay),
    )
    critic_tx = optax.chain(
        optax.clip_by_global_norm(config.max_grad_norm),
        optax.adamw(config.critic_lr),
    )
    return train_state._replace(
        actor_optimizer=nnx.Optimizer(train_state.actor, actor_tx, wrt=nnx.Param),
        critic_optimizer=nnx.Optimizer(train_state.critic, critic_tx, wrt=nnx.Param),
    )


def behavior_cloning_epochs(
    train_state: PPOTrainState,
    observations: jax.Array,
    target_actions: jax.Array,
    key: jax.Array,
    *,
    epochs: int,
    mini_batch_size: int,
) -> tuple[PPOTrainState, jax.Array]:
    """Warm-start the PPO actor mean with shuffled supervised expert actions."""

    sample_count = observations.shape[0]
    if epochs <= 0:
        raise ValueError("behavior cloning epochs must be positive")
    if observations.ndim != 2 or target_actions.ndim != 2:
        raise ValueError("behavior cloning arrays must both be rank two")
    if target_actions.shape[0] != sample_count:
        raise ValueError("behavior cloning arrays must have equal sample counts")
    if sample_count == 0 or sample_count % mini_batch_size != 0:
        raise ValueError("behavior cloning mini_batch_size must divide the samples")
    minibatches_per_epoch = sample_count // mini_batch_size
    epoch_keys = jax.random.split(key, epochs)

    @nnx.scan(in_axes=(nnx.Carry, 0), out_axes=(nnx.Carry, 0))
    def clone_epoch(
        current_state: PPOTrainState, epoch_key: jax.Array
    ) -> tuple[PPOTrainState, jax.Array]:
        indices = jax.random.permutation(epoch_key, sample_count).reshape(
            (minibatches_per_epoch, mini_batch_size)
        )

        @nnx.scan(in_axes=(nnx.Carry, 0), out_axes=(nnx.Carry, 0))
        def clone_minibatch(
            minibatch_state: PPOTrainState, minibatch_indices: jax.Array
        ) -> tuple[PPOTrainState, jax.Array]:
            batch_observations = observations[minibatch_indices]
            batch_actions = target_actions[minibatch_indices]

            def loss_fn(actor: PPOActor) -> jax.Array:
                return jnp.mean(
                    jnp.square(actor.mean_action(batch_observations) - batch_actions)
                )

            loss, gradients = nnx.value_and_grad(loss_fn)(minibatch_state.actor)
            minibatch_state.actor_optimizer.update(minibatch_state.actor, gradients)
            return minibatch_state, loss

        next_state, losses = clone_minibatch(current_state, indices)
        return next_state, jnp.mean(losses)

    updated_state, losses = clone_epoch(train_state, epoch_keys)
    return updated_state, losses[-1]


def _evaluate_recurrent_actions(
    actor: RecurrentVisionStateActor,
    observations: jax.Array,
    actions: jax.Array,
    dones: jax.Array,
    initial_hidden: jax.Array,
) -> tuple[jax.Array, jax.Array]:
    """Evaluate batch-major sequences while resetting memory at episode ends."""

    time_major = jax.tree.map(
        lambda value: jnp.swapaxes(value, 0, 1),
        (observations, actions, dones),
    )

    def step(
        hidden: jax.Array,
        inputs: tuple[jax.Array, jax.Array, jax.Array],
    ) -> tuple[jax.Array, tuple[jax.Array, jax.Array]]:
        observation, action, done = inputs
        log_prob, entropy, next_hidden = actor.evaluate_actions(
            observation, hidden, action
        )
        next_hidden = jnp.where(done[..., None], 0.0, next_hidden)
        return next_hidden, (log_prob, entropy)

    _, (log_probs, entropies) = jax.lax.scan(step, initial_hidden, time_major)
    return jnp.swapaxes(log_probs, 0, 1), jnp.swapaxes(entropies, 0, 1)


def recurrent_behavior_cloning_epochs(
    train_state: RecurrentPPOTrainState,
    observations: jax.Array,
    target_actions: jax.Array,
    dones: jax.Array,
    key: jax.Array,
    *,
    epochs: int,
    mini_batch_size: int,
) -> tuple[RecurrentPPOTrainState, jax.Array]:
    """Train recurrent actor means with sequence-preserving truncated BPTT."""

    if observations.ndim != 3 or target_actions.ndim != 3 or dones.ndim != 2:
        raise ValueError("recurrent cloning expects (B,T,D), (B,T,A), and (B,T)")
    if (
        observations.shape[:2] != target_actions.shape[:2]
        or dones.shape != observations.shape[:2]
    ):
        raise ValueError(
            "recurrent cloning arrays must share batch and time dimensions"
        )
    if epochs <= 0:
        raise ValueError("behavior cloning epochs must be positive")
    sequence_count, sequence_steps = dones.shape
    if mini_batch_size % sequence_steps != 0:
        raise ValueError(
            "mini_batch_size must be divisible by recurrent sequence length"
        )
    sequences_per_minibatch = mini_batch_size // sequence_steps
    if sequences_per_minibatch == 0 or sequence_count % sequences_per_minibatch != 0:
        raise ValueError(
            "recurrent sequence count must divide into complete minibatches"
        )
    minibatches_per_epoch = sequence_count // sequences_per_minibatch
    epoch_keys = jax.random.split(key, epochs)

    @nnx.scan(in_axes=(nnx.Carry, 0), out_axes=(nnx.Carry, 0))
    def clone_epoch(
        current_state: RecurrentPPOTrainState, epoch_key: jax.Array
    ) -> tuple[RecurrentPPOTrainState, jax.Array]:
        indices = jax.random.permutation(epoch_key, sequence_count).reshape(
            (minibatches_per_epoch, sequences_per_minibatch)
        )

        @nnx.scan(in_axes=(nnx.Carry, 0), out_axes=(nnx.Carry, 0))
        def clone_minibatch(
            minibatch_state: RecurrentPPOTrainState,
            minibatch_indices: jax.Array,
        ) -> tuple[RecurrentPPOTrainState, jax.Array]:
            batch_observations = observations[minibatch_indices]
            batch_actions = target_actions[minibatch_indices]
            batch_dones = dones[minibatch_indices]

            def loss_fn(actor: RecurrentVisionStateActor) -> jax.Array:
                initial_hidden = actor.initial_hidden((sequences_per_minibatch,))
                time_major = jax.tree.map(
                    lambda value: jnp.swapaxes(value, 0, 1),
                    (batch_observations, batch_actions, batch_dones),
                )

                def step(
                    hidden: jax.Array,
                    inputs: tuple[jax.Array, jax.Array, jax.Array],
                ) -> tuple[jax.Array, jax.Array]:
                    observation, target_action, done = inputs
                    prediction, next_hidden = actor.mean_action(observation, hidden)
                    next_hidden = jnp.where(done[..., None], 0.0, next_hidden)
                    return next_hidden, jnp.mean(
                        jnp.square(prediction - target_action), axis=-1
                    )

                _, losses = jax.lax.scan(step, initial_hidden, time_major)
                return jnp.mean(losses)

            loss, gradients = nnx.value_and_grad(loss_fn)(minibatch_state.actor)
            minibatch_state.actor_optimizer.update(minibatch_state.actor, gradients)
            return minibatch_state, loss

        next_state, losses = clone_minibatch(current_state, indices)
        return next_state, jnp.mean(losses)

    updated_state, losses = clone_epoch(train_state, epoch_keys)
    return updated_state, losses[-1]


def calculate_gae(
    rewards: jax.Array,
    values: jax.Array,
    next_values: jax.Array,
    masks: jax.Array,
    *,
    gamma: float,
    gae_lambda: float,
) -> tuple[jax.Array, jax.Array]:
    """Compute generalized advantages by a reverse-time recurrence.

    For mask ``m_t`` (normally ``1 - done_t``), the temporal-difference residual and
    advantage are

    ``delta_t = r_t + gamma * m_t * V(s_{t+1}) - V(s_t)``
    ``A_t = delta_t + gamma * lambda * m_t * A_{t+1}``.

    The mask prevents returns from crossing an episode boundary inside a fixed-length
    auto-reset rollout.  Returns used by the critic are ``A_t + V(s_t)``.
    """

    def scan_fn(
        next_advantage: jax.Array,
        args: tuple[jax.Array, jax.Array, jax.Array, jax.Array],
    ) -> tuple[jax.Array, jax.Array]:
        reward, value, next_value, mask = args
        delta = reward + gamma * next_value * mask - value
        advantage = delta + gamma * gae_lambda * mask * next_advantage
        return advantage, advantage

    _, advantages = jax.lax.scan(
        scan_fn,
        jnp.asarray(0.0),
        (rewards[::-1], values[::-1], next_values[::-1], masks[::-1]),
    )
    advantages = advantages[::-1]
    return advantages, advantages + values


def create_ppo_rollout_fn(
    env: RolloutEnv[EnvInfoT],
    *,
    actor_obs_fn: ObsFn,
    critic_obs_fn: ObsFn,
    reward_fn: RewardFn[EnvInfoT],
    done_fn: DoneFn[EnvInfoT],
    reset_sampler: ResetSampler,
    horizon: int,
) -> Callable[[PPOTrainState, State[jax.Array], jax.Array], PPORollout]:
    """Create one auto-reset rollout with policy log-prob and value capture."""

    if horizon <= 0:
        raise ValueError("PPO rollout horizon must be positive")

    def rollout(
        train_state: PPOTrainState,
        initial_state: State[jax.Array],
        key: jax.Array,
    ) -> PPORollout:
        initial_carry = PPORolloutCarry(
            state=initial_state,
            actor_obs=actor_obs_fn(initial_state),
            critic_obs=critic_obs_fn(initial_state),
            key=key,
        )

        def scan_step(
            carry: PPORolloutCarry, _: None
        ) -> tuple[PPORolloutCarry, PPOTransition]:
            action_key, reset_key, next_key = jax.random.split(carry.key, 3)
            action, log_prob = train_state.actor.sample_action(
                carry.actor_obs, action_key
            )
            value = train_state.critic(carry.critic_obs)
            next_state_candidate, env_info = env.step(carry.state, action)
            reward, _reward_metrics = reward_fn(
                carry.state, action, next_state_candidate, env_info
            )
            done_info = done_fn(carry.state, action, next_state_candidate, env_info)
            next_actor_obs_candidate = actor_obs_fn(next_state_candidate)
            next_critic_obs_candidate = critic_obs_fn(next_state_candidate)
            next_value = train_state.critic(next_critic_obs_candidate)
            reset_state = reset_sampler(reset_key)
            reset_actor_obs = actor_obs_fn(reset_state)
            reset_critic_obs = critic_obs_fn(reset_state)
            next_state = select_state(reset_state, next_state_candidate, done_info.done)
            next_actor_obs = jnp.where(
                done_info.done, reset_actor_obs, next_actor_obs_candidate
            )
            next_critic_obs = jnp.where(
                done_info.done, reset_critic_obs, next_critic_obs_candidate
            )
            transition = PPOTransition(
                actor_obs=carry.actor_obs,
                critic_obs=carry.critic_obs,
                action=action,
                log_prob=log_prob,
                reward=reward,
                value=value,
                next_value=next_value,
                done=done_info.done,
                success=done_info.success,
                failure=done_info.failure,
                timeout=done_info.timeout,
            )
            return (
                PPORolloutCarry(
                    state=next_state,
                    actor_obs=next_actor_obs,
                    critic_obs=next_critic_obs,
                    key=next_key,
                ),
                transition,
            )

        final_carry, transitions = jax.lax.scan(
            scan_step, initial_carry, None, length=horizon
        )
        return PPORollout(
            transitions=transitions,
            final_state=final_carry.state,
            final_actor_obs=final_carry.actor_obs,
            final_critic_obs=final_carry.critic_obs,
        )

    return rollout


def batch_ppo_rollout(
    rollout_fn: Callable[[PPOTrainState, State[jax.Array], jax.Array], PPORollout],
    train_state: PPOTrainState,
    initial_states: State[jax.Array],
    keys: jax.Array,
) -> PPORollout:
    """Vectorize a single-environment PPO rollout over independent states."""

    return jax.vmap(rollout_fn, in_axes=(None, 0, 0))(train_state, initial_states, keys)


def create_recurrent_ppo_rollout_fn(
    env: RolloutEnv[EnvInfoT],
    *,
    actor_obs_fn: ObsFn,
    critic_obs_fn: ObsFn,
    reward_fn: RewardFn[EnvInfoT],
    done_fn: DoneFn[EnvInfoT],
    reset_sampler: ResetSampler,
    horizon: int,
) -> Callable[
    [RecurrentPPOTrainState, State[jax.Array], jax.Array, jax.Array],
    RecurrentPPORollout,
]:
    """Create an auto-reset rollout that explicitly carries recurrent memory."""

    if horizon <= 0:
        raise ValueError("PPO rollout horizon must be positive")

    def rollout(
        train_state: RecurrentPPOTrainState,
        initial_state: State[jax.Array],
        initial_actor_hidden: jax.Array,
        key: jax.Array,
    ) -> RecurrentPPORollout:
        initial_carry = RecurrentPPORolloutCarry(
            state=initial_state,
            actor_obs=actor_obs_fn(initial_state),
            critic_obs=critic_obs_fn(initial_state),
            actor_hidden=initial_actor_hidden,
            key=key,
        )

        def scan_step(
            carry: RecurrentPPORolloutCarry, _: None
        ) -> tuple[RecurrentPPORolloutCarry, PPOTransition]:
            action_key, reset_key, next_key = jax.random.split(carry.key, 3)
            action, log_prob, candidate_actor_hidden = train_state.actor.sample_action(
                carry.actor_obs, carry.actor_hidden, action_key
            )
            value = train_state.critic(carry.critic_obs)
            next_state_candidate, env_info = env.step(carry.state, action)
            reward, _reward_metrics = reward_fn(
                carry.state, action, next_state_candidate, env_info
            )
            done_info = done_fn(carry.state, action, next_state_candidate, env_info)
            next_actor_obs_candidate = actor_obs_fn(next_state_candidate)
            next_critic_obs_candidate = critic_obs_fn(next_state_candidate)
            next_value = train_state.critic(next_critic_obs_candidate)
            reset_state = reset_sampler(reset_key)
            reset_actor_obs = actor_obs_fn(reset_state)
            reset_critic_obs = critic_obs_fn(reset_state)
            next_state = select_state(reset_state, next_state_candidate, done_info.done)
            next_actor_obs = jnp.where(
                done_info.done, reset_actor_obs, next_actor_obs_candidate
            )
            next_critic_obs = jnp.where(
                done_info.done, reset_critic_obs, next_critic_obs_candidate
            )
            next_actor_hidden = jnp.where(
                done_info.done,
                jnp.zeros_like(candidate_actor_hidden),
                candidate_actor_hidden,
            )
            transition = PPOTransition(
                actor_obs=carry.actor_obs,
                critic_obs=carry.critic_obs,
                action=action,
                log_prob=log_prob,
                reward=reward,
                value=value,
                next_value=next_value,
                done=done_info.done,
                success=done_info.success,
                failure=done_info.failure,
                timeout=done_info.timeout,
            )
            return (
                RecurrentPPORolloutCarry(
                    state=next_state,
                    actor_obs=next_actor_obs,
                    critic_obs=next_critic_obs,
                    actor_hidden=next_actor_hidden,
                    key=next_key,
                ),
                transition,
            )

        final_carry, transitions = jax.lax.scan(
            scan_step, initial_carry, None, length=horizon
        )
        return RecurrentPPORollout(
            transitions=transitions,
            initial_actor_hidden=initial_actor_hidden,
            final_state=final_carry.state,
            final_actor_obs=final_carry.actor_obs,
            final_critic_obs=final_carry.critic_obs,
            final_actor_hidden=final_carry.actor_hidden,
        )

    return rollout


def batch_recurrent_ppo_rollout(
    rollout_fn: Callable[
        [RecurrentPPOTrainState, State[jax.Array], jax.Array, jax.Array],
        RecurrentPPORollout,
    ],
    train_state: RecurrentPPOTrainState,
    initial_states: State[jax.Array],
    initial_actor_hidden: jax.Array,
    keys: jax.Array,
) -> RecurrentPPORollout:
    """Vectorize recurrent rollouts without mixing independent memories."""

    return jax.vmap(rollout_fn, in_axes=(None, 0, 0, 0))(
        train_state, initial_states, initial_actor_hidden, keys
    )


def rollout_to_batch(rollout: PPORollout, *, config: PPOConfig) -> PPOBatch:
    """Compute GAE and flatten one or batched time-major transition set."""

    transitions = rollout.transitions
    masks = 1.0 - transitions.done.astype(transitions.reward.dtype)
    if transitions.reward.ndim == 1:
        advantages, returns = calculate_gae(
            transitions.reward,
            transitions.value,
            transitions.next_value,
            masks,
            gamma=config.gamma,
            gae_lambda=config.gae_lambda,
        )
    elif transitions.reward.ndim == 2:
        advantages, returns = jax.vmap(
            lambda rewards, values, next_values, current_masks: calculate_gae(
                rewards,
                values,
                next_values,
                current_masks,
                gamma=config.gamma,
                gae_lambda=config.gae_lambda,
            )
        )(
            transitions.reward,
            transitions.value,
            transitions.next_value,
            masks,
        )
    else:
        raise ValueError("PPO rollout rewards must have shape (T,) or (B, T)")
    return PPOBatch(
        actor_obs=transitions.actor_obs.reshape((-1, transitions.actor_obs.shape[-1])),
        critic_obs=transitions.critic_obs.reshape(
            (-1, transitions.critic_obs.shape[-1])
        ),
        actions=transitions.action.reshape((-1, transitions.action.shape[-1])),
        old_log_probs=transitions.log_prob.reshape((-1,)),
        advantages=advantages.reshape((-1,)),
        returns=returns.reshape((-1,)),
        old_values=transitions.value.reshape((-1,)),
    )


def recurrent_rollout_to_batch(
    rollout: RecurrentPPORollout, *, config: PPOConfig
) -> RecurrentPPOBatch:
    """Compute GAE while retaining batch-major temporal sequences for BPTT."""

    transitions = rollout.transitions
    if transitions.reward.ndim != 2:
        raise ValueError("batched recurrent PPO rewards must have shape (B,T)")
    masks = 1.0 - transitions.done.astype(transitions.reward.dtype)
    advantages, returns = jax.vmap(
        lambda rewards, values, next_values, current_masks: calculate_gae(
            rewards,
            values,
            next_values,
            current_masks,
            gamma=config.gamma,
            gae_lambda=config.gae_lambda,
        )
    )(
        transitions.reward,
        transitions.value,
        transitions.next_value,
        masks,
    )
    return RecurrentPPOBatch(
        actor_obs=transitions.actor_obs,
        critic_obs=transitions.critic_obs,
        actions=transitions.action,
        old_log_probs=transitions.log_prob,
        advantages=advantages,
        returns=returns,
        old_values=transitions.value,
        dones=transitions.done,
        initial_actor_hidden=rollout.initial_actor_hidden,
    )


def actor_loss(
    actor: PPOActor,
    obs: jax.Array,
    actions: jax.Array,
    old_log_probs: jax.Array,
    advantages: jax.Array,
    *,
    clip_range: float,
    entropy_coef: float,
) -> tuple[jax.Array, tuple[jax.Array, jax.Array, jax.Array]]:
    """Evaluate PPO's clipped surrogate objective and entropy bonus.

    ``ratio = exp(log pi_new - log pi_old)``.  Taking the worse of the unclipped and
    clipped objectives prevents a large policy-ratio change from improving the local
    surrogate.  The returned loss is minimized, hence the leading negative sign.
    """

    log_probs, entropy = actor.evaluate_actions(obs, actions)
    log_ratio = log_probs - old_log_probs
    ratio = jnp.exp(log_ratio)
    loss_unclipped = -advantages * ratio
    loss_clipped = -advantages * jnp.clip(ratio, 1.0 - clip_range, 1.0 + clip_range)
    policy_loss = jnp.mean(jnp.maximum(loss_unclipped, loss_clipped))
    entropy_mean = jnp.mean(entropy)
    approx_kl = jnp.mean((ratio - 1.0) - log_ratio)
    clip_fraction = jnp.mean((jnp.abs(ratio - 1.0) > clip_range).astype(jnp.float32))
    return policy_loss - entropy_coef * entropy_mean, (
        approx_kl,
        entropy_mean,
        clip_fraction,
    )


def critic_loss(
    critic: ValueNetwork,
    obs: jax.Array,
    returns: jax.Array,
    old_values: jax.Array,
    *,
    clip_range: float | None,
) -> tuple[jax.Array, jax.Array]:
    """Compute Huber value regression with optional PPO-style value clipping.

    When clipping is enabled, the maximum of unclipped and clipped losses is used, so
    clipping cannot make an already poor prediction appear artificially better.
    Explained variance is diagnostic only and does not affect gradients.
    """

    values = critic(obs)
    if clip_range is None:
        loss = optax.huber_loss(values, returns)
    else:
        clipped = old_values + jnp.clip(values - old_values, -clip_range, clip_range)
        loss = jnp.maximum(
            optax.huber_loss(values, returns),
            optax.huber_loss(clipped, returns),
        )
    loss_mean = jnp.mean(loss)
    var_returns = jnp.var(returns)
    explained_variance = jnp.where(
        var_returns < 1e-8,
        0.0,
        1.0 - jnp.var(returns - values) / var_returns,
    )
    return loss_mean, explained_variance


def update_minibatch(
    train_state: PPOTrainState,
    batch: PPOBatch,
    *,
    config: PPOConfig,
) -> tuple[PPOTrainState, PPOMetrics]:
    def actor_loss_fn(
        actor: PPOActor,
    ) -> tuple[jax.Array, tuple[jax.Array, jax.Array, jax.Array]]:
        return actor_loss(
            actor,
            batch.actor_obs,
            batch.actions,
            batch.old_log_probs,
            batch.advantages,
            clip_range=config.clip_range,
            entropy_coef=config.entropy_coef,
        )

    def critic_loss_fn(critic: ValueNetwork) -> tuple[jax.Array, jax.Array]:
        return critic_loss(
            critic,
            batch.critic_obs,
            batch.returns,
            batch.old_values,
            clip_range=config.value_clip_range,
        )

    actor_grad_fn = nnx.value_and_grad(actor_loss_fn, has_aux=True)
    (a_loss, actor_aux), actor_grads = actor_grad_fn(train_state.actor)
    critic_grad_fn = nnx.value_and_grad(critic_loss_fn, has_aux=True)
    (c_loss, exp_var), critic_grads = critic_grad_fn(train_state.critic)
    train_state.actor_optimizer.update(train_state.actor, actor_grads)
    train_state.critic_optimizer.update(train_state.critic, critic_grads)
    metrics = PPOMetrics(
        actor_loss=a_loss,
        critic_loss=c_loss,
        approx_kl=actor_aux[0],
        entropy=actor_aux[1],
        clip_fraction=actor_aux[2],
        explained_variance=exp_var,
    )
    return train_state, metrics


def update_epochs(
    train_state: PPOTrainState,
    batch: PPOBatch,
    key: jax.Array,
    *,
    config: PPOConfig,
) -> tuple[PPOTrainState, PPOMetrics]:
    """Run shuffled, normalized, multi-epoch PPO minibatch optimization."""

    sample_count = batch.actions.shape[0]
    if sample_count == 0:
        raise ValueError("PPO batch must contain at least one sample")
    if sample_count % config.mini_batch_size != 0:
        raise ValueError("PPO mini_batch_size must divide the flattened batch")
    normalized_advantages = (batch.advantages - jnp.mean(batch.advantages)) / (
        jnp.std(batch.advantages) + 1.0e-8
    )
    normalized_batch = batch._replace(advantages=normalized_advantages)
    epoch_keys = jax.random.split(key, config.update_epochs)
    minibatches_per_epoch = sample_count // config.mini_batch_size

    @nnx.scan(in_axes=(nnx.Carry, 0), out_axes=(nnx.Carry, 0))
    def update_epoch(
        current_state: PPOTrainState, epoch_key: jax.Array
    ) -> tuple[PPOTrainState, PPOMetrics]:
        permutation = jax.random.permutation(epoch_key, sample_count)
        minibatch_indices = permutation.reshape(
            (minibatches_per_epoch, config.mini_batch_size)
        )

        @nnx.scan(in_axes=(nnx.Carry, 0), out_axes=(nnx.Carry, 0))
        def update_one(
            minibatch_state: PPOTrainState, indices: jax.Array
        ) -> tuple[PPOTrainState, PPOMetrics]:
            minibatch = jax.tree.map(lambda value: value[indices], normalized_batch)
            return update_minibatch(minibatch_state, minibatch, config=config)

        next_state, minibatch_metrics = update_one(current_state, minibatch_indices)
        epoch_metrics = jax.tree.map(jnp.mean, minibatch_metrics)
        return next_state, epoch_metrics

    updated_state, epoch_metrics = update_epoch(train_state, epoch_keys)
    metrics = jax.tree.map(jnp.mean, epoch_metrics)
    return updated_state, metrics


def update_recurrent_minibatch(
    train_state: RecurrentPPOTrainState,
    batch: RecurrentPPOBatch,
    *,
    config: PPOConfig,
) -> tuple[RecurrentPPOTrainState, PPOMetrics]:
    """Update one set of intact recurrent sequences with truncated BPTT."""

    def actor_loss_fn(
        actor: RecurrentVisionStateActor,
    ) -> tuple[jax.Array, tuple[jax.Array, jax.Array, jax.Array]]:
        log_probs, entropy = _evaluate_recurrent_actions(
            actor,
            batch.actor_obs,
            batch.actions,
            batch.dones,
            batch.initial_actor_hidden,
        )
        log_ratio = log_probs - batch.old_log_probs
        ratio = jnp.exp(log_ratio)
        loss_unclipped = -batch.advantages * ratio
        loss_clipped = -batch.advantages * jnp.clip(
            ratio, 1.0 - config.clip_range, 1.0 + config.clip_range
        )
        policy_loss = jnp.mean(jnp.maximum(loss_unclipped, loss_clipped))
        entropy_mean = jnp.mean(entropy)
        approx_kl = jnp.mean((ratio - 1.0) - log_ratio)
        clip_fraction = jnp.mean(
            (jnp.abs(ratio - 1.0) > config.clip_range).astype(jnp.float32)
        )
        return policy_loss - config.entropy_coef * entropy_mean, (
            approx_kl,
            entropy_mean,
            clip_fraction,
        )

    def critic_loss_fn(critic: ValueNetwork) -> tuple[jax.Array, jax.Array]:
        critic_obs = batch.critic_obs.reshape((-1, batch.critic_obs.shape[-1]))
        return critic_loss(
            critic,
            critic_obs,
            batch.returns.reshape((-1,)),
            batch.old_values.reshape((-1,)),
            clip_range=config.value_clip_range,
        )

    actor_grad_fn = nnx.value_and_grad(actor_loss_fn, has_aux=True)
    (a_loss, actor_aux), actor_grads = actor_grad_fn(train_state.actor)
    critic_grad_fn = nnx.value_and_grad(critic_loss_fn, has_aux=True)
    (c_loss, exp_var), critic_grads = critic_grad_fn(train_state.critic)
    train_state.actor_optimizer.update(train_state.actor, actor_grads)
    train_state.critic_optimizer.update(train_state.critic, critic_grads)
    return train_state, PPOMetrics(
        actor_loss=a_loss,
        critic_loss=c_loss,
        approx_kl=actor_aux[0],
        entropy=actor_aux[1],
        clip_fraction=actor_aux[2],
        explained_variance=exp_var,
    )


def update_recurrent_epochs(
    train_state: RecurrentPPOTrainState,
    batch: RecurrentPPOBatch,
    key: jax.Array,
    *,
    config: PPOConfig,
) -> tuple[RecurrentPPOTrainState, PPOMetrics]:
    """Shuffle whole sequences and run multi-epoch recurrent PPO updates."""

    if batch.actions.ndim != 3:
        raise ValueError("recurrent PPO actions must have shape (B,T,A)")
    sequence_count, sequence_steps = batch.actions.shape[:2]
    if config.mini_batch_size % sequence_steps != 0:
        raise ValueError(
            "mini_batch_size must be divisible by recurrent sequence length"
        )
    sequences_per_minibatch = config.mini_batch_size // sequence_steps
    if sequences_per_minibatch == 0 or sequence_count % sequences_per_minibatch != 0:
        raise ValueError(
            "recurrent sequence count must divide into complete minibatches"
        )
    normalized_advantages = (batch.advantages - jnp.mean(batch.advantages)) / (
        jnp.std(batch.advantages) + 1.0e-8
    )
    normalized_batch = batch._replace(advantages=normalized_advantages)
    epoch_keys = jax.random.split(key, config.update_epochs)
    minibatches_per_epoch = sequence_count // sequences_per_minibatch

    @nnx.scan(in_axes=(nnx.Carry, 0), out_axes=(nnx.Carry, 0))
    def update_epoch(
        current_state: RecurrentPPOTrainState, epoch_key: jax.Array
    ) -> tuple[RecurrentPPOTrainState, PPOMetrics]:
        indices = jax.random.permutation(epoch_key, sequence_count).reshape(
            (minibatches_per_epoch, sequences_per_minibatch)
        )

        @nnx.scan(in_axes=(nnx.Carry, 0), out_axes=(nnx.Carry, 0))
        def update_one(
            minibatch_state: RecurrentPPOTrainState,
            minibatch_indices: jax.Array,
        ) -> tuple[RecurrentPPOTrainState, PPOMetrics]:
            minibatch = jax.tree.map(
                lambda value: value[minibatch_indices], normalized_batch
            )
            return update_recurrent_minibatch(minibatch_state, minibatch, config=config)

        next_state, minibatch_metrics = update_one(current_state, indices)
        return next_state, jax.tree.map(jnp.mean, minibatch_metrics)

    updated_state, epoch_metrics = update_epoch(train_state, epoch_keys)
    return updated_state, jax.tree.map(jnp.mean, epoch_metrics)


def create_ppo_update_fn(
    env: RolloutEnv[EnvInfoT],
    *,
    actor_obs_fn: ObsFn,
    critic_obs_fn: ObsFn,
    reward_fn: RewardFn[EnvInfoT],
    done_fn: DoneFn[EnvInfoT],
    reset_sampler: ResetSampler,
    horizon: int,
    config: PPOConfig,
) -> Callable[[PPOTrainingCarry], tuple[PPOTrainingCarry, PPOUpdateOutput]]:
    """Compose one feed-forward rollout and PPO optimization update.

    The input carry is the complete device-side continuation state.  PRNG is split
    into independent rollout, minibatch-shuffle, and next-update streams.  Returning
    the final auto-reset environment state and untouched next key makes snapshot
    boundaries coincide exactly with update boundaries.
    """

    rollout_fn = create_ppo_rollout_fn(
        env,
        actor_obs_fn=actor_obs_fn,
        critic_obs_fn=critic_obs_fn,
        reward_fn=reward_fn,
        done_fn=done_fn,
        reset_sampler=reset_sampler,
        horizon=horizon,
    )

    def update(carry: PPOTrainingCarry) -> tuple[PPOTrainingCarry, PPOUpdateOutput]:
        rollout_key, optimization_key, next_key = jax.random.split(carry.key, 3)
        num_environments = carry.environment_state.x.shape[0]
        rollout = batch_ppo_rollout(
            rollout_fn,
            carry.train_state,
            carry.environment_state,
            jax.random.split(rollout_key, num_environments),
        )
        batch = rollout_to_batch(rollout, config=config)
        train_state, optimization = update_epochs(
            carry.train_state, batch, optimization_key, config=config
        )
        transitions = rollout.transitions
        output = PPOUpdateOutput(
            optimization=optimization,
            rollout=PPORolloutMetrics(
                reward_mean=jnp.mean(transitions.reward),
                reward_std=jnp.std(transitions.reward),
                done_rate=jnp.mean(transitions.done),
                success_rate=jnp.mean(transitions.success),
                failure_rate=jnp.mean(transitions.failure),
                timeout_rate=jnp.mean(transitions.timeout),
            ),
        )
        return PPOTrainingCarry(
            train_state=train_state,
            environment_state=rollout.final_state,
            key=next_key,
        ), output

    return update


def create_recurrent_ppo_update_fn(
    env: RolloutEnv[EnvInfoT],
    *,
    actor_obs_fn: ObsFn,
    critic_obs_fn: ObsFn,
    reward_fn: RewardFn[EnvInfoT],
    done_fn: DoneFn[EnvInfoT],
    reset_sampler: ResetSampler,
    horizon: int,
    config: PPOConfig,
) -> Callable[
    [RecurrentPPOTrainingCarry],
    tuple[RecurrentPPOTrainingCarry, PPOUpdateOutput],
]:
    """Compose one recurrent rollout and sequence-preserving PPO update.

    Environment sequences stay intact during minibatching for truncated BPTT.  The
    rollout clears each actor hidden state on ``done`` and returns the resulting hidden
    array as part of the next carry, so resumed execution cannot leak memory across an
    episode boundary.
    """

    rollout_fn = create_recurrent_ppo_rollout_fn(
        env,
        actor_obs_fn=actor_obs_fn,
        critic_obs_fn=critic_obs_fn,
        reward_fn=reward_fn,
        done_fn=done_fn,
        reset_sampler=reset_sampler,
        horizon=horizon,
    )

    def update(
        carry: RecurrentPPOTrainingCarry,
    ) -> tuple[RecurrentPPOTrainingCarry, PPOUpdateOutput]:
        rollout_key, optimization_key, next_key = jax.random.split(carry.key, 3)
        num_environments = carry.environment_state.x.shape[0]
        rollout = batch_recurrent_ppo_rollout(
            rollout_fn,
            carry.train_state,
            carry.environment_state,
            carry.actor_hidden,
            jax.random.split(rollout_key, num_environments),
        )
        batch = recurrent_rollout_to_batch(rollout, config=config)
        train_state, optimization = update_recurrent_epochs(
            carry.train_state, batch, optimization_key, config=config
        )
        transitions = rollout.transitions
        output = PPOUpdateOutput(
            optimization=optimization,
            rollout=PPORolloutMetrics(
                reward_mean=jnp.mean(transitions.reward),
                reward_std=jnp.std(transitions.reward),
                done_rate=jnp.mean(transitions.done),
                success_rate=jnp.mean(transitions.success),
                failure_rate=jnp.mean(transitions.failure),
                timeout_rate=jnp.mean(transitions.timeout),
            ),
        )
        return RecurrentPPOTrainingCarry(
            train_state=train_state,
            environment_state=rollout.final_state,
            actor_hidden=rollout.final_actor_hidden,
            key=next_key,
        ), output

    return update
