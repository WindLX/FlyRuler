from __future__ import annotations

from dataclasses import dataclass
from typing import Any, NamedTuple

import jax
import jax.numpy as jnp
import optax
from flax import nnx

from fly_ruler_rl.nn import TanhGaussianActor, ValueNetwork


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


class PPOTrainState(NamedTuple):
    actor: TanhGaussianActor
    critic: ValueNetwork
    actor_optimizer: nnx.Optimizer[Any]
    critic_optimizer: nnx.Optimizer[Any]


class PPOBatch(NamedTuple):
    actor_obs: jax.Array
    critic_obs: jax.Array
    actions: jax.Array
    old_log_probs: jax.Array
    advantages: jax.Array
    returns: jax.Array
    old_values: jax.Array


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


def create_train_state(
    key: jax.Array,
    *,
    obs_dim: int,
    action_dim: int,
    hidden_dim: int = 256,
    num_blocks: int = 2,
    network: str = "mlp",
    config: PPOConfig | None = None,
) -> PPOTrainState:
    cfg = config or PPOConfig()
    actor_key, critic_key = jax.random.split(key)
    actor = TanhGaussianActor(
        obs_dim,
        action_dim,
        network="residual" if network == "residual" else "mlp",
        hidden_dim=hidden_dim,
        num_blocks=num_blocks,
        rngs=nnx.Rngs(params=actor_key),
    )
    critic = ValueNetwork(
        obs_dim,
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


def calculate_gae(
    rewards: jax.Array,
    values: jax.Array,
    next_values: jax.Array,
    masks: jax.Array,
    *,
    gamma: float,
    gae_lambda: float,
) -> tuple[jax.Array, jax.Array]:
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


def actor_loss(
    actor: TanhGaussianActor,
    obs: jax.Array,
    actions: jax.Array,
    old_log_probs: jax.Array,
    advantages: jax.Array,
    *,
    clip_range: float,
    entropy_coef: float,
) -> tuple[jax.Array, tuple[jax.Array, jax.Array, jax.Array]]:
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
    def actor_loss_fn(actor: TanhGaussianActor) -> tuple[jax.Array, Any]:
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
