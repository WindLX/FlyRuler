from __future__ import annotations

from typing import Literal

import jax
import jax.numpy as jnp
from flax import nnx
from flax.nnx import initializers as linits


class ResidualBlock(nnx.Module):
    def __init__(self, hidden_dim: int, *, rngs: nnx.Rngs):
        self.norm = nnx.LayerNorm(hidden_dim, rngs=rngs)
        self.linear1 = nnx.Linear(
            hidden_dim,
            hidden_dim * 4,
            kernel_init=linits.orthogonal(jnp.sqrt(2.0)),
            rngs=rngs,
        )
        self.linear2 = nnx.Linear(
            hidden_dim * 4,
            hidden_dim,
            kernel_init=linits.orthogonal(jnp.sqrt(2.0)),
            rngs=rngs,
        )

    def __call__(self, x: jax.Array) -> jax.Array:
        y = self.norm(x)
        y = nnx.silu(self.linear1(y))
        return x + self.linear2(y)


class MLP(nnx.Module):
    def __init__(
        self,
        in_dim: int,
        out_dim: int,
        *,
        hidden_dim: int = 256,
        num_layers: int = 2,
        output_scale: float = 1.0,
        rngs: nnx.Rngs,
    ):
        self.layers = nnx.List(
            [
                nnx.Linear(
                    in_dim if i == 0 else hidden_dim,
                    hidden_dim,
                    kernel_init=linits.orthogonal(jnp.sqrt(2.0)),
                    rngs=rngs,
                )
                for i in range(num_layers)
            ]
        )
        self.out = nnx.Linear(
            hidden_dim,
            out_dim,
            kernel_init=linits.orthogonal(output_scale),
            rngs=rngs,
        )

    def __call__(self, x: jax.Array) -> jax.Array:
        for layer in self.layers:
            x = nnx.silu(layer(x))
        return self.out(x)


class ResidualMLP(nnx.Module):
    def __init__(
        self,
        in_dim: int,
        out_dim: int,
        *,
        hidden_dim: int = 256,
        num_blocks: int = 2,
        output_scale: float = 1.0,
        rngs: nnx.Rngs,
    ):
        self.encoder = nnx.Linear(
            in_dim,
            hidden_dim,
            kernel_init=linits.orthogonal(jnp.sqrt(2.0)),
            rngs=rngs,
        )
        self.blocks = nnx.List(
            [ResidualBlock(hidden_dim, rngs=rngs) for _ in range(num_blocks)]
        )
        self.out = nnx.Linear(
            hidden_dim,
            out_dim,
            kernel_init=linits.orthogonal(output_scale),
            rngs=rngs,
        )

    def __call__(self, x: jax.Array) -> jax.Array:
        x = self.encoder(x)
        for block in self.blocks:
            x = block(x)
        return self.out(x)


class DeterministicController(nnx.Module):
    def __init__(
        self,
        obs_dim: int,
        action_dim: int,
        *,
        network: Literal["mlp", "residual"] = "mlp",
        hidden_dim: int = 256,
        num_blocks: int = 2,
        rngs: nnx.Rngs,
    ):
        self.net: MLP | ResidualMLP
        if network == "residual":
            self.net = ResidualMLP(
                obs_dim,
                action_dim,
                hidden_dim=hidden_dim,
                num_blocks=num_blocks,
                output_scale=0.01,
                rngs=rngs,
            )
        else:
            self.net = MLP(
                obs_dim,
                action_dim,
                hidden_dim=hidden_dim,
                num_layers=max(1, num_blocks),
                output_scale=0.01,
                rngs=rngs,
            )

    def __call__(self, obs: jax.Array) -> jax.Array:
        return jnp.tanh(self.net(obs))


class TanhGaussianActor(nnx.Module):
    def __init__(
        self,
        obs_dim: int,
        action_dim: int,
        *,
        network: Literal["mlp", "residual"] = "mlp",
        hidden_dim: int = 256,
        num_blocks: int = 2,
        log_std_init: float = -0.7,
        log_std_min: float = -20.0,
        log_std_max: float = 2.0,
        rngs: nnx.Rngs,
    ):
        self.net: MLP | ResidualMLP
        self.log_std_min = log_std_min
        self.log_std_max = log_std_max
        self.log_std = nnx.Param(jnp.ones((action_dim,)) * log_std_init)
        if network == "residual":
            self.net = ResidualMLP(
                obs_dim,
                action_dim,
                hidden_dim=hidden_dim,
                num_blocks=num_blocks,
                output_scale=0.01,
                rngs=rngs,
            )
        else:
            self.net = MLP(
                obs_dim,
                action_dim,
                hidden_dim=hidden_dim,
                num_layers=max(1, num_blocks),
                output_scale=0.01,
                rngs=rngs,
            )

    def __call__(self, obs: jax.Array) -> tuple[jax.Array, jax.Array]:
        mean = self.net(obs)
        log_std = jnp.clip(self.log_std[...], self.log_std_min, self.log_std_max)
        return mean, jnp.exp(log_std)

    def sample_action(
        self, obs: jax.Array, key: jax.Array
    ) -> tuple[jax.Array, jax.Array]:
        mean, std = self(obs)
        raw_action = mean + std * jax.random.normal(key, mean.shape)
        action = jnp.tanh(raw_action)
        return action, tanh_gaussian_log_prob(raw_action, mean, std)

    def mean_action(self, obs: jax.Array) -> jax.Array:
        mean, _ = self(obs)
        return jnp.tanh(mean)

    def evaluate_actions(
        self, obs: jax.Array, actions: jax.Array
    ) -> tuple[jax.Array, jax.Array]:
        mean, std = self(obs)
        eps = 1e-6
        raw_action = jnp.arctanh(jnp.clip(actions, -1.0 + eps, 1.0 - eps))
        log_prob = tanh_gaussian_log_prob(raw_action, mean, std)
        entropy = jnp.sum(0.5 + 0.5 * jnp.log(2.0 * jnp.pi) + jnp.log(std), axis=-1)
        return log_prob, entropy


class VisionStateActor(nnx.Module):
    """Tanh-Gaussian actor fusing a depth image with a compact state vector."""

    def __init__(
        self,
        depth_shape: tuple[int, int],
        state_dim: int,
        action_dim: int,
        *,
        encoder_channels: tuple[int, ...] = (16, 32, 64),
        latent_dim: int = 128,
        hidden_dim: int = 256,
        log_std_init: float = -0.7,
        log_std_min: float = -20.0,
        log_std_max: float = 2.0,
        rngs: nnx.Rngs,
    ):
        if not encoder_channels:
            raise ValueError("vision encoder requires at least one convolution")
        self.depth_shape = depth_shape
        self.state_dim = state_dim
        self.log_std_min = log_std_min
        self.log_std_max = log_std_max
        self.log_std = nnx.Param(jnp.ones((action_dim,)) * log_std_init)
        channels = (1, *encoder_channels)
        self.convolutions = nnx.List(
            [
                nnx.Conv(
                    channels[index],
                    channels[index + 1],
                    kernel_size=(5, 5),
                    strides=(2, 2),
                    padding="SAME",
                    kernel_init=linits.orthogonal(jnp.sqrt(2.0)),
                    rngs=rngs,
                )
                for index in range(len(encoder_channels))
            ]
        )
        encoded_height, encoded_width = depth_shape
        for _ in encoder_channels:
            encoded_height = (encoded_height + 1) // 2
            encoded_width = (encoded_width + 1) // 2
        flattened_depth_dim = encoded_height * encoded_width * encoder_channels[-1]
        self.depth_projection = nnx.Linear(
            flattened_depth_dim,
            latent_dim,
            kernel_init=linits.orthogonal(jnp.sqrt(2.0)),
            rngs=rngs,
        )
        self.state_encoder = MLP(
            state_dim,
            latent_dim,
            hidden_dim=latent_dim,
            num_layers=2,
            output_scale=2.0**0.5,
            rngs=rngs,
        )
        self.fusion = MLP(
            2 * latent_dim,
            action_dim,
            hidden_dim=hidden_dim,
            num_layers=2,
            output_scale=0.01,
            rngs=rngs,
        )

    def __call__(self, obs: jax.Array) -> tuple[jax.Array, jax.Array]:
        depth_pixels = self.depth_shape[0] * self.depth_shape[1]
        depth = obs[..., :depth_pixels].reshape((*obs.shape[:-1], *self.depth_shape, 1))
        state = obs[..., depth_pixels : depth_pixels + self.state_dim]
        for convolution in self.convolutions:
            depth = nnx.silu(convolution(depth))
        depth = depth.reshape((*depth.shape[:-3], -1))
        depth_latent = nnx.silu(self.depth_projection(depth))
        state_latent = nnx.silu(self.state_encoder(state))
        mean = self.fusion(jnp.concatenate([depth_latent, state_latent], axis=-1))
        log_std = jnp.clip(self.log_std[...], self.log_std_min, self.log_std_max)
        return mean, jnp.exp(log_std)

    def sample_action(
        self, obs: jax.Array, key: jax.Array
    ) -> tuple[jax.Array, jax.Array]:
        mean, std = self(obs)
        raw_action = mean + std * jax.random.normal(key, mean.shape)
        return jnp.tanh(raw_action), tanh_gaussian_log_prob(raw_action, mean, std)

    def mean_action(self, obs: jax.Array) -> jax.Array:
        mean, _ = self(obs)
        return jnp.tanh(mean)

    def evaluate_actions(
        self, obs: jax.Array, actions: jax.Array
    ) -> tuple[jax.Array, jax.Array]:
        mean, std = self(obs)
        eps = 1.0e-6
        raw_action = jnp.arctanh(jnp.clip(actions, -1.0 + eps, 1.0 - eps))
        log_prob = tanh_gaussian_log_prob(raw_action, mean, std)
        entropy = jnp.sum(0.5 + 0.5 * jnp.log(2.0 * jnp.pi) + jnp.log(std), axis=-1)
        return log_prob, entropy


class RecurrentVisionStateActor(nnx.Module):
    """Tanh-Gaussian depth/state actor with explicit recurrent policy memory."""

    def __init__(
        self,
        depth_shape: tuple[int, int],
        state_dim: int,
        action_dim: int,
        *,
        encoder_channels: tuple[int, ...] = (16, 32, 64),
        latent_dim: int = 128,
        recurrent_dim: int = 128,
        hidden_dim: int = 256,
        log_std_init: float = -0.7,
        log_std_min: float = -20.0,
        log_std_max: float = 2.0,
        rngs: nnx.Rngs,
    ):
        if not encoder_channels:
            raise ValueError("vision encoder requires at least one convolution")
        self.depth_shape = depth_shape
        self.state_dim = state_dim
        self.recurrent_dim = recurrent_dim
        self.log_std_min = log_std_min
        self.log_std_max = log_std_max
        self.log_std = nnx.Param(jnp.ones((action_dim,)) * log_std_init)
        channels = (1, *encoder_channels)
        self.convolutions = nnx.List(
            [
                nnx.Conv(
                    channels[index],
                    channels[index + 1],
                    kernel_size=(5, 5),
                    strides=(2, 2),
                    padding="SAME",
                    kernel_init=linits.orthogonal(jnp.sqrt(2.0)),
                    rngs=rngs,
                )
                for index in range(len(encoder_channels))
            ]
        )
        encoded_height, encoded_width = depth_shape
        for _ in encoder_channels:
            encoded_height = (encoded_height + 1) // 2
            encoded_width = (encoded_width + 1) // 2
        flattened_depth_dim = encoded_height * encoded_width * encoder_channels[-1]
        self.depth_projection = nnx.Linear(
            flattened_depth_dim,
            latent_dim,
            kernel_init=linits.orthogonal(jnp.sqrt(2.0)),
            rngs=rngs,
        )
        self.state_encoder = MLP(
            state_dim,
            latent_dim,
            hidden_dim=latent_dim,
            num_layers=2,
            output_scale=2.0**0.5,
            rngs=rngs,
        )
        self.fusion = nnx.Linear(
            2 * latent_dim,
            hidden_dim,
            kernel_init=linits.orthogonal(jnp.sqrt(2.0)),
            rngs=rngs,
        )
        self.recurrent = nnx.GRUCell(hidden_dim, recurrent_dim, rngs=rngs)
        self.action_head = nnx.Linear(
            recurrent_dim,
            action_dim,
            kernel_init=linits.orthogonal(0.01),
            rngs=rngs,
        )

    def initial_hidden(self, batch_shape: tuple[int, ...] = ()) -> jax.Array:
        """Return a deterministic zero carry for one or more environments."""

        return jnp.zeros((*batch_shape, self.recurrent_dim), dtype=jnp.float32)

    def __call__(
        self, obs: jax.Array, hidden: jax.Array
    ) -> tuple[jax.Array, jax.Array, jax.Array]:
        # FlyRuler environments commonly run in float64 for numerical model
        # fidelity, while neural-network parameters and recurrent memory use
        # float32. Letting a float64 observation enter the GRU promotes its
        # next carry to float64, which violates lax.scan's invariant that the
        # input and output carry have exactly the same dtype. Cast once at the
        # policy boundary so the entire recurrent network follows the explicit
        # hidden-state dtype on CPU and GPU alike.
        obs = obs.astype(hidden.dtype)
        depth_pixels = self.depth_shape[0] * self.depth_shape[1]
        depth = obs[..., :depth_pixels].reshape((*obs.shape[:-1], *self.depth_shape, 1))
        state = obs[..., depth_pixels : depth_pixels + self.state_dim]
        for convolution in self.convolutions:
            depth = nnx.silu(convolution(depth))
        depth = depth.reshape((*depth.shape[:-3], -1))
        depth_latent = nnx.silu(self.depth_projection(depth))
        state_latent = nnx.silu(self.state_encoder(state))
        fused = nnx.silu(
            self.fusion(jnp.concatenate([depth_latent, state_latent], axis=-1))
        )
        next_hidden, recurrent_output = self.recurrent(hidden, fused)
        mean = self.action_head(recurrent_output)
        log_std = jnp.clip(self.log_std[...], self.log_std_min, self.log_std_max)
        return mean, jnp.exp(log_std), next_hidden

    def sample_action(
        self, obs: jax.Array, hidden: jax.Array, key: jax.Array
    ) -> tuple[jax.Array, jax.Array, jax.Array]:
        mean, std, next_hidden = self(obs, hidden)
        raw_action = mean + std * jax.random.normal(key, mean.shape)
        return (
            jnp.tanh(raw_action),
            tanh_gaussian_log_prob(raw_action, mean, std),
            next_hidden,
        )

    def mean_action(
        self, obs: jax.Array, hidden: jax.Array
    ) -> tuple[jax.Array, jax.Array]:
        mean, _, next_hidden = self(obs, hidden)
        return jnp.tanh(mean), next_hidden

    def evaluate_actions(
        self, obs: jax.Array, hidden: jax.Array, actions: jax.Array
    ) -> tuple[jax.Array, jax.Array, jax.Array]:
        mean, std, next_hidden = self(obs, hidden)
        eps = 1.0e-6
        raw_action = jnp.arctanh(jnp.clip(actions, -1.0 + eps, 1.0 - eps))
        log_prob = tanh_gaussian_log_prob(raw_action, mean, std)
        entropy_scalar = jnp.sum(
            0.5 + 0.5 * jnp.log(2.0 * jnp.pi) + jnp.log(std), axis=-1
        )
        entropy = jnp.broadcast_to(entropy_scalar, log_prob.shape)
        return log_prob, entropy, next_hidden


class ValueNetwork(nnx.Module):
    def __init__(
        self,
        obs_dim: int,
        *,
        network: Literal["mlp", "residual"] = "mlp",
        hidden_dim: int = 256,
        num_blocks: int = 2,
        rngs: nnx.Rngs,
    ):
        self.net: MLP | ResidualMLP
        if network == "residual":
            self.net = ResidualMLP(
                obs_dim,
                1,
                hidden_dim=hidden_dim,
                num_blocks=num_blocks,
                output_scale=1.0,
                rngs=rngs,
            )
        else:
            self.net = MLP(
                obs_dim,
                1,
                hidden_dim=hidden_dim,
                num_layers=max(1, num_blocks),
                output_scale=1.0,
                rngs=rngs,
            )

    def __call__(self, obs: jax.Array) -> jax.Array:
        return self.net(obs).squeeze(-1)


class QNetwork(nnx.Module):
    def __init__(
        self,
        obs_dim: int,
        action_dim: int,
        *,
        network: Literal["mlp", "residual"] = "mlp",
        hidden_dim: int = 256,
        num_blocks: int = 2,
        rngs: nnx.Rngs,
    ):
        self.net: MLP | ResidualMLP
        in_dim = obs_dim + action_dim
        if network == "residual":
            self.net = ResidualMLP(
                in_dim,
                1,
                hidden_dim=hidden_dim,
                num_blocks=num_blocks,
                output_scale=1.0,
                rngs=rngs,
            )
        else:
            self.net = MLP(
                in_dim,
                1,
                hidden_dim=hidden_dim,
                num_layers=max(1, num_blocks),
                output_scale=1.0,
                rngs=rngs,
            )

    def __call__(self, obs: jax.Array, action: jax.Array) -> jax.Array:
        return self.net(jnp.concatenate([obs, action], axis=-1)).squeeze(-1)


def tanh_gaussian_log_prob(
    raw_action: jax.Array, mean: jax.Array, std: jax.Array
) -> jax.Array:
    log_prob_gauss = -0.5 * (
        jnp.square((raw_action - mean) / std)
        + 2.0 * jnp.log(std)
        + jnp.log(2.0 * jnp.pi)
    )
    log_det_jacobian = 2.0 * (
        jnp.log(2.0) - raw_action - jax.nn.softplus(-2.0 * raw_action)
    )
    return jnp.sum(log_prob_gauss - log_det_jacobian, axis=-1)
