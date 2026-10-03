from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal, NamedTuple

import jax
import jax.numpy as jnp
import optax
from flax import nnx

from fly_ruler_rl.nn import QNetwork, TanhGaussianActor


@dataclass(frozen=True)
class SACConfig:
    gamma: float = 0.99
    tau: float = 0.005
    actor_lr: float = 3e-4
    critic_lr: float = 3e-4
    alpha_lr: float = 3e-4
    target_entropy: float | None = None
    max_grad_norm: float = 1.0


class SACBatch(NamedTuple):
    obs: jax.Array
    actions: jax.Array
    rewards: jax.Array
    next_obs: jax.Array
    dones: jax.Array


class SACTrainState(NamedTuple):
    actor: TanhGaussianActor
    q1: QNetwork
    q2: QNetwork
    target_q1: QNetwork
    target_q2: QNetwork
    log_alpha: nnx.Param[jax.Array]
    actor_optimizer: nnx.Optimizer[Any]
    q1_optimizer: nnx.Optimizer[Any]
    q2_optimizer: nnx.Optimizer[Any]
    alpha_opt_state: optax.OptState


class SACMetrics(NamedTuple):
    actor_loss: jax.Array
    q1_loss: jax.Array
    q2_loss: jax.Array
    alpha_loss: jax.Array
    alpha: jax.Array
    entropy: jax.Array

    def as_dict(self) -> dict[str, jax.Array]:
        return {
            "sac/actor_loss": self.actor_loss,
            "sac/q1_loss": self.q1_loss,
            "sac/q2_loss": self.q2_loss,
            "sac/alpha_loss": self.alpha_loss,
            "sac/alpha": self.alpha,
            "sac/entropy": self.entropy,
        }


class ReplayBuffer(NamedTuple):
    obs: jax.Array
    actions: jax.Array
    rewards: jax.Array
    next_obs: jax.Array
    dones: jax.Array
    write_index: jax.Array
    length: jax.Array


def create_replay_buffer(
    capacity: int, obs_dim: int, action_dim: int, *, dtype: Any = jnp.float32
) -> ReplayBuffer:
    return ReplayBuffer(
        obs=jnp.zeros((capacity, obs_dim), dtype=dtype),
        actions=jnp.zeros((capacity, action_dim), dtype=dtype),
        rewards=jnp.zeros((capacity,), dtype=dtype),
        next_obs=jnp.zeros((capacity, obs_dim), dtype=dtype),
        dones=jnp.zeros((capacity,), dtype=dtype),
        write_index=jnp.asarray(0, dtype=jnp.int32),
        length=jnp.asarray(0, dtype=jnp.int32),
    )


def replay_add(buffer: ReplayBuffer, batch: SACBatch) -> ReplayBuffer:
    """写入一批经历；按缓存声明的 dtype 显式转换，支持 x64 与 jit。"""
    capacity = buffer.obs.shape[0]
    n = batch.obs.shape[0]
    indices = (buffer.write_index + jnp.arange(n)) % capacity
    return ReplayBuffer(
        obs=buffer.obs.at[indices].set(batch.obs.astype(buffer.obs.dtype)),
        actions=buffer.actions.at[indices].set(
            batch.actions.astype(buffer.actions.dtype)
        ),
        rewards=buffer.rewards.at[indices].set(
            batch.rewards.astype(buffer.rewards.dtype)
        ),
        next_obs=buffer.next_obs.at[indices].set(
            batch.next_obs.astype(buffer.next_obs.dtype)
        ),
        dones=buffer.dones.at[indices].set(batch.dones.astype(buffer.dones.dtype)),
        write_index=(buffer.write_index + n) % capacity,
        length=jnp.minimum(buffer.length + n, capacity),
    )


def replay_sample(buffer: ReplayBuffer, key: jax.Array, batch_size: int) -> SACBatch:
    indices = jax.random.randint(key, (batch_size,), 0, buffer.length)
    return SACBatch(
        obs=buffer.obs[indices],
        actions=buffer.actions[indices],
        rewards=buffer.rewards[indices],
        next_obs=buffer.next_obs[indices],
        dones=buffer.dones[indices],
    )


def create_train_state(
    key: jax.Array,
    *,
    obs_dim: int,
    action_dim: int,
    hidden_dim: int = 256,
    num_blocks: int = 2,
    network: str = "mlp",
    config: SACConfig | None = None,
) -> SACTrainState:
    cfg = config or SACConfig()
    keys = jax.random.split(key, 5)
    net_name: Literal["mlp", "residual"] = (
        "residual" if network == "residual" else "mlp"
    )
    actor = TanhGaussianActor(
        obs_dim,
        action_dim,
        network=net_name,
        hidden_dim=hidden_dim,
        num_blocks=num_blocks,
        rngs=nnx.Rngs(params=keys[0]),
    )
    q1 = QNetwork(
        obs_dim,
        action_dim,
        network=net_name,
        hidden_dim=hidden_dim,
        num_blocks=num_blocks,
        rngs=nnx.Rngs(params=keys[1]),
    )
    q2 = QNetwork(
        obs_dim,
        action_dim,
        network=net_name,
        hidden_dim=hidden_dim,
        num_blocks=num_blocks,
        rngs=nnx.Rngs(params=keys[2]),
    )
    target_q1 = QNetwork(
        obs_dim,
        action_dim,
        network=net_name,
        hidden_dim=hidden_dim,
        num_blocks=num_blocks,
        rngs=nnx.Rngs(params=keys[1]),
    )
    target_q2 = QNetwork(
        obs_dim,
        action_dim,
        network=net_name,
        hidden_dim=hidden_dim,
        num_blocks=num_blocks,
        rngs=nnx.Rngs(params=keys[2]),
    )
    log_alpha = nnx.Param(jnp.asarray(0.0))
    actor_tx = optax.chain(
        optax.clip_by_global_norm(cfg.max_grad_norm), optax.adam(cfg.actor_lr)
    )
    critic_tx = optax.chain(
        optax.clip_by_global_norm(cfg.max_grad_norm), optax.adam(cfg.critic_lr)
    )
    alpha_tx = optax.adam(cfg.alpha_lr)
    return SACTrainState(
        actor=actor,
        q1=q1,
        q2=q2,
        target_q1=target_q1,
        target_q2=target_q2,
        log_alpha=log_alpha,
        actor_optimizer=nnx.Optimizer(actor, actor_tx, wrt=nnx.Param),
        q1_optimizer=nnx.Optimizer(q1, critic_tx, wrt=nnx.Param),
        q2_optimizer=nnx.Optimizer(q2, critic_tx, wrt=nnx.Param),
        alpha_opt_state=alpha_tx.init(log_alpha[...]),
    )


def critic_targets(
    train_state: SACTrainState,
    batch: SACBatch,
    key: jax.Array,
    *,
    config: SACConfig,
) -> jax.Array:
    next_actions, next_log_probs = train_state.actor.sample_action(batch.next_obs, key)
    target_q = jnp.minimum(
        train_state.target_q1(batch.next_obs, next_actions),
        train_state.target_q2(batch.next_obs, next_actions),
    )
    alpha = jnp.exp(train_state.log_alpha[...])
    return batch.rewards + config.gamma * (1.0 - batch.dones) * (
        target_q - alpha * next_log_probs
    )


def update_minibatch(
    train_state: SACTrainState,
    batch: SACBatch,
    key: jax.Array,
    *,
    config: SACConfig,
) -> tuple[SACTrainState, SACMetrics]:
    target_entropy = (
        -float(batch.actions.shape[-1])
        if config.target_entropy is None
        else config.target_entropy
    )
    target = jax.lax.stop_gradient(
        critic_targets(train_state, batch, key, config=config)
    )

    def q_loss_fn(q: QNetwork) -> jax.Array:
        q_value = q(batch.obs, batch.actions)
        return jnp.mean(optax.squared_error(q_value, target))

    q1_loss, q1_grads = nnx.value_and_grad(q_loss_fn)(train_state.q1)
    q2_loss, q2_grads = nnx.value_and_grad(q_loss_fn)(train_state.q2)
    train_state.q1_optimizer.update(train_state.q1, q1_grads)
    train_state.q2_optimizer.update(train_state.q2, q2_grads)
    q1_state = nnx.state(train_state.q1, nnx.Param)
    q2_state = nnx.state(train_state.q2, nnx.Param)
    target_q1_state = nnx.state(train_state.target_q1, nnx.Param)
    target_q2_state = nnx.state(train_state.target_q2, nnx.Param)
    nnx.update(
        train_state.target_q1,
        jax.tree.map(
            lambda target, source: optax.incremental_update(source, target, config.tau),
            target_q1_state,
            q1_state,
        ),
    )
    nnx.update(
        train_state.target_q2,
        jax.tree.map(
            lambda target, source: optax.incremental_update(source, target, config.tau),
            target_q2_state,
            q2_state,
        ),
    )

    def actor_loss_fn(actor: TanhGaussianActor) -> tuple[jax.Array, jax.Array]:
        actor_actions, log_probs = actor.sample_action(batch.obs, key)
        q_value = jnp.minimum(
            train_state.q1(batch.obs, actor_actions),
            train_state.q2(batch.obs, actor_actions),
        )
        alpha = jnp.exp(train_state.log_alpha[...])
        return jnp.mean(alpha * log_probs - q_value), -jnp.mean(log_probs)

    actor_grad_fn = nnx.value_and_grad(actor_loss_fn, has_aux=True)
    (a_loss, entropy), actor_grads = actor_grad_fn(train_state.actor)
    train_state.actor_optimizer.update(train_state.actor, actor_grads)

    def alpha_loss_fn(log_alpha_value: jax.Array) -> jax.Array:
        _, log_probs = train_state.actor.sample_action(batch.obs, key)
        return -jnp.mean(jnp.exp(log_alpha_value) * (log_probs + target_entropy))

    alpha_loss, alpha_grads = jax.value_and_grad(alpha_loss_fn)(
        train_state.log_alpha[...]
    )
    updates, alpha_opt_state = optax.adam(config.alpha_lr).update(
        alpha_grads, train_state.alpha_opt_state
    )
    updated_log_alpha = optax.apply_updates(train_state.log_alpha[...], updates)
    train_state.log_alpha[...] = updated_log_alpha
    train_state = train_state._replace(alpha_opt_state=alpha_opt_state)
    metrics = SACMetrics(
        actor_loss=a_loss,
        q1_loss=q1_loss,
        q2_loss=q2_loss,
        alpha_loss=alpha_loss,
        alpha=jnp.exp(train_state.log_alpha[...]),
        entropy=entropy,
    )
    return train_state, metrics
