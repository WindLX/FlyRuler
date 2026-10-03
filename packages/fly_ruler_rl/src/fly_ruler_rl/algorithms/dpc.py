from __future__ import annotations

from dataclasses import dataclass
from typing import Any, NamedTuple, Protocol, TypeVar

import jax
import jax.numpy as jnp
import optax
from flax import nnx
from fly_ruler_std.runtime.env import State

from fly_ruler_rl.nn import DeterministicController
from fly_ruler_rl.rollout import Rollout, RolloutEnv, create_rollout_fn
from fly_ruler_rl.types import DoneFn, ObsFn, ResetSampler, RewardFn

EnvInfoT = TypeVar("EnvInfoT")


@dataclass(frozen=True)
class DPCConfig:
    learning_rate: float = 3e-4
    weight_decay: float = 1e-4
    max_grad_norm: float = 1.0
    horizon: int = 64


class TrajectoryLossFn(Protocol):
    def __call__(self, rollout: Rollout) -> tuple[jax.Array, dict[str, jax.Array]]: ...


class DPCTrainState(NamedTuple):
    controller: DeterministicController
    optimizer: nnx.Optimizer[Any]


class DPCTrainOutputs(NamedTuple):
    loss: jax.Array
    metrics: dict[str, jax.Array]
    rollout: Rollout


def create_train_state(
    key: jax.Array,
    *,
    obs_dim: int,
    action_dim: int,
    hidden_dim: int = 256,
    num_blocks: int = 2,
    network: str = "mlp",
    config: DPCConfig | None = None,
) -> DPCTrainState:
    cfg = config or DPCConfig()
    controller = DeterministicController(
        obs_dim,
        action_dim,
        network="residual" if network == "residual" else "mlp",
        hidden_dim=hidden_dim,
        num_blocks=num_blocks,
        rngs=nnx.Rngs(params=key),
    )
    tx = optax.chain(
        optax.clip_by_global_norm(cfg.max_grad_norm),
        optax.adamw(cfg.learning_rate, weight_decay=cfg.weight_decay),
    )
    return DPCTrainState(
        controller=controller,
        optimizer=nnx.Optimizer(controller, tx, wrt=nnx.Param),
    )


def create_train_step(
    env: RolloutEnv[EnvInfoT],
    *,
    obs_fn: ObsFn,
    reward_fn: RewardFn[EnvInfoT],
    done_fn: DoneFn[EnvInfoT],
    reset_sampler: ResetSampler,
    loss_fn: TrajectoryLossFn,
    config: DPCConfig,
) -> Any:
    rollout_fn = create_rollout_fn(
        env,
        obs_fn=obs_fn,
        reward_fn=reward_fn,
        done_fn=done_fn,
        reset_sampler=reset_sampler,
        horizon=config.horizon,
    )

    @nnx.jit
    def train_step(
        train_state: DPCTrainState,
        initial_state: State[jax.Array],
        key: jax.Array,
    ) -> tuple[DPCTrainState, State[jax.Array], DPCTrainOutputs]:
        optimizer = train_state.optimizer

        def objective(
            controller: DeterministicController,
        ) -> tuple[jax.Array, DPCTrainOutputs]:
            def bound_policy(
                obs: jax.Array, key: jax.Array
            ) -> tuple[jax.Array, dict[str, jax.Array]]:
                del key
                action = controller(obs)
                return action, {"policy/action_norm": jnp.linalg.norm(action)}

            rollout = rollout_fn(initial_state, key, bound_policy)
            loss, metrics = loss_fn(rollout)
            metrics = dict(metrics)
            metrics["train/loss"] = loss
            return loss, DPCTrainOutputs(loss=loss, metrics=metrics, rollout=rollout)

        grad_fn = nnx.value_and_grad(objective, has_aux=True)
        (loss, outputs), grads = grad_fn(train_state.controller)
        del loss
        optimizer.update(train_state.controller, grads)
        rollout = outputs.rollout
        return train_state, rollout.final_state, outputs

    return train_step


def mse_observation_loss(target_obs: jax.Array) -> TrajectoryLossFn:
    def loss_fn(rollout: Rollout) -> tuple[jax.Array, dict[str, jax.Array]]:
        error = rollout.transitions.next_obs - target_obs
        loss = jnp.mean(jnp.square(error))
        return loss, {"dpc/obs_mse": loss}

    return loss_fn
