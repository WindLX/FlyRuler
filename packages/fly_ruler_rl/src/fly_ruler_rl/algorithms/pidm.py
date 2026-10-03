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
class PIDMConfig:
    learning_rate: float = 3e-4
    weight_decay: float = 1e-4
    max_grad_norm: float = 1.0
    horizon: int = 64


class DynamicsMatchingLossFn(Protocol):
    def __call__(self, rollout: Rollout) -> tuple[jax.Array, dict[str, jax.Array]]: ...


class PIDMTrainState(NamedTuple):
    controller: DeterministicController
    optimizer: nnx.Optimizer[Any]


class PIDMTrainOutputs(NamedTuple):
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
    config: PIDMConfig | None = None,
) -> PIDMTrainState:
    cfg = config or PIDMConfig()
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
    return PIDMTrainState(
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
    loss_fn: DynamicsMatchingLossFn,
    config: PIDMConfig,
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
        train_state: PIDMTrainState,
        initial_state: State[jax.Array],
        key: jax.Array,
    ) -> tuple[PIDMTrainState, State[jax.Array], PIDMTrainOutputs]:
        def objective(
            controller: DeterministicController,
        ) -> tuple[jax.Array, PIDMTrainOutputs]:
            def policy_fn(
                obs: jax.Array, key: jax.Array
            ) -> tuple[jax.Array, dict[str, jax.Array]]:
                del key
                action = controller(obs)
                return action, {"policy/action_norm": jnp.linalg.norm(action)}

            rollout = rollout_fn(initial_state, key, policy_fn)
            loss, metrics = loss_fn(rollout)
            metrics = dict(metrics)
            metrics["train/loss"] = loss
            return loss, PIDMTrainOutputs(loss=loss, metrics=metrics, rollout=rollout)

        grad_fn = nnx.value_and_grad(objective, has_aux=True)
        (loss, outputs), grads = grad_fn(train_state.controller)
        del loss
        train_state.optimizer.update(train_state.controller, grads)
        return train_state, outputs.rollout.final_state, outputs

    return train_step


def finite_difference_matching_loss(target_delta: jax.Array) -> DynamicsMatchingLossFn:
    def loss_fn(rollout: Rollout) -> tuple[jax.Array, dict[str, jax.Array]]:
        delta = rollout.transitions.next_obs - rollout.transitions.obs
        loss = jnp.mean(jnp.square(delta - target_delta))
        action_reg = jnp.mean(jnp.square(rollout.transitions.action))
        total = loss + 1e-3 * action_reg
        return total, {
            "pidm/dynamics_mse": loss,
            "pidm/action_reg": action_reg,
        }

    return loss_fn
