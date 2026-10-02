"""Tests for FlyRulerEnv and FlyRulerVectorizedEnv."""

from __future__ import annotations

from typing import cast

import jax
import jax.numpy as jnp
import numpy as np
import pytest
from fly_ruler_core import (
    CasadiModel,
    CompiledModel,
    JaxArray,
    NumpyArray,
    VariableInfo,
)
from fly_ruler_core.targets import NativeBatchTarget
from numpy.typing import ArrayLike

from fly_ruler_rl import (
    CasADiEnv,
    CasADiVectorizedEnv,
    JaxEnv,
    JaxVectorizedEnv,
    NumpyEnv,
    State,
)


def _numeric_params() -> dict[str | VariableInfo, ArrayLike]:
    """Return numeric parameter dict for the test StateSpace block."""
    return {
        "Root.plant::A": np.array([[0.0, 1.0], [-4.0, -1.2]]),
        "Root.plant::B": np.array([[0.0], [1.0]]),
        "Root.plant::C": np.array([[1.0, 0.0]]),
        "Root.plant::D": np.array([[0.0]]),
    }


class TestFlyRulerEnv:
    """Tests for the single-environment interface."""

    def test_reset_step_numpy(self, numpy_model: CompiledModel[NumpyArray]) -> None:
        p = numpy_model.p.build(_numeric_params())

        env = NumpyEnv(numpy_model)
        state = env.reset(p=p)

        assert isinstance(state, State)
        assert isinstance(state.step_count, np.ndarray)
        assert state.step_count.item() == 0
        assert isinstance(state.t, np.ndarray)
        assert state.t.item() == 0.0
        assert isinstance(state.x, np.ndarray)
        assert state.x.shape == (2,)
        assert isinstance(state.y, np.ndarray)
        assert state.y.shape == (1,)
        assert isinstance(state.effects, np.ndarray)

        new_state, info = env.step(state, np.array([0.5]))
        assert new_state.step_count.item() == 1
        assert np.isclose(new_state.t.item(), 0.01)
        assert isinstance(new_state.x, np.ndarray)
        assert isinstance(new_state.effects, np.ndarray)
        assert info["effects"] is new_state.effects

    def test_reset_step_jax(self, jax_model: CompiledModel[JaxArray]) -> None:
        p = jax_model.p.build(_numeric_params())

        env = JaxEnv(jax_model)
        state = env.reset(p=p)

        assert isinstance(state.x, jnp.ndarray)
        assert state.x.shape == (2,)
        assert isinstance(state.y, jnp.ndarray)
        assert state.y.shape == (1,)
        assert isinstance(state.effects, jnp.ndarray)

        new_state, info = env.step(state, jnp.array([0.5]))
        assert new_state.step_count.item() == 1
        assert np.isclose(new_state.t.item(), 0.01)
        assert isinstance(new_state.effects, jnp.ndarray)
        assert info["effects"] is new_state.effects

    def test_codegen_casadi(self, casadi_model: CasadiModel) -> None:
        p = casadi_model.to_numpy(casadi_model.p.build(_numeric_params())).reshape(-1)

        env = CasADiEnv(casadi_model)
        state = env.reset(p=p)

        assert isinstance(state.x, np.ndarray)
        assert state.x.shape == (2,)
        assert isinstance(state.y, np.ndarray)
        assert state.y.shape == (1,)
        assert isinstance(state.effects, np.ndarray)

        new_state, info = env.step(state, np.array([0.5]))
        assert new_state.step_count.item() == 1
        assert np.isclose(new_state.t.item(), 0.01)
        assert isinstance(new_state.effects, np.ndarray)
        assert info["effects"] is new_state.effects

    def test_default_initial_state(
        self, numpy_model: CompiledModel[NumpyArray]
    ) -> None:
        """reset without arguments should zero-initialize state and input."""
        env = NumpyEnv(numpy_model)
        state = env.reset()

        assert state.step_count.item() == 0
        assert state.t.item() == 0.0
        np.testing.assert_array_equal(np.asarray(state.x), np.zeros((2,)))
        np.testing.assert_array_equal(np.asarray(state.u), np.zeros((1,)))


class TestFlyRulerVectorizedEnv:
    """Tests for the vectorized environment interface."""

    def test_vectorized_jax(self, jax_model: CompiledModel[JaxArray]) -> None:
        p_single = jax_model.p.build(_numeric_params())
        p = jnp.tile(jnp.asarray(p_single), (4, 1))

        env = JaxVectorizedEnv(jax_model, num_envs=4)
        state = env.reset(p=p)

        assert state.x.shape == (4, 2)
        assert state.y.shape == (4, 1)
        assert state.step_count.item() == 0
        assert isinstance(state.effects, jnp.ndarray)

        new_state, info = env.step(state, jnp.ones((4, 1)) * 0.5)
        assert new_state.step_count.item() == 1
        assert np.isclose(new_state.t.item(), 0.01)
        assert new_state.x.shape == (4, 2)
        assert isinstance(new_state.effects, jnp.ndarray)
        assert info["effects"] is new_state.effects

    def test_vectorized_codegen_casadi(self, casadi_model: CasadiModel) -> None:
        p_single = casadi_model.to_numpy(casadi_model.p.build(_numeric_params()))
        p = np.tile(p_single.reshape(-1), (4, 1))

        env = CasADiVectorizedEnv(casadi_model, num_envs=4)
        state = env.reset(p=p)

        assert state.x.shape == (4, 2)
        assert state.y.shape == (4, 1)
        assert state.step_count.item() == 0
        assert isinstance(state.effects, np.ndarray)

        new_state, info = env.step(state, np.ones((4, 1)) * 0.5)
        assert new_state.step_count.item() == 1
        assert np.isclose(new_state.t.item(), 0.01)
        assert new_state.x.shape == (4, 2)
        assert isinstance(new_state.effects, np.ndarray)
        assert info["effects"] is new_state.effects

    def test_vectorized_native_batch_size_one(self, casadi_model: CasadiModel) -> None:
        p = casadi_model.to_numpy(casadi_model.p.build(_numeric_params())).reshape(
            (1, -1)
        )
        env = CasADiVectorizedEnv(casadi_model, num_envs=1)
        state = env.reset(p=p)

        assert state.x.shape == (1, 2)
        assert state.y.shape == (1, 1)
        new_state, info = env.step(state, np.array([[0.5]]))
        assert new_state.x.shape == (1, 2)
        assert new_state.y.shape == (1, 1)
        assert info["effects"] is new_state.effects

    def test_vectorized_native_batch_target_size_must_match(
        self, casadi_model: CasadiModel
    ) -> None:
        with pytest.raises(ValueError, match="does not match num_envs"):
            CasADiVectorizedEnv(
                casadi_model,
                num_envs=4,
                target=NativeBatchTarget(batch_size=1),
            )


def test_state_custom_data_is_dynamic_batched_pytree_data() -> None:
    num_envs = 3
    state = State(
        step_count=jnp.arange(num_envs),
        t=jnp.arange(num_envs, dtype=jnp.float32),
        x=jnp.zeros((num_envs, 2)),
        xd=jnp.zeros((num_envs, 0)),
        p=jnp.zeros((num_envs, 0)),
        u=jnp.zeros((num_envs, 1)),
        y=jnp.zeros((num_envs, 2)),
        effects=jnp.zeros((num_envs, 0)),
        custom_data={"gate_index": jnp.arange(num_envs)},
    )

    gate_indices = jax.vmap(
        lambda item: cast(dict[str, jax.Array], item.custom_data)["gate_index"]
    )(state)

    assert gate_indices.shape == (num_envs,)
    np.testing.assert_array_equal(np.asarray(gate_indices), np.arange(num_envs))
