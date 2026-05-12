"""Tests for FlyRulerEnv and FlyRulerVectorizedEnv."""

from __future__ import annotations

from typing import Any

import jax.numpy as jnp
import numpy as np

from fly_ruler_env import (
    JaxEnv,
    JaxVectorizedEnv,
    NumpyEnv,
    NumpyVectorizedEnv,
    State,
)


def _numeric_params(ss: Any) -> dict[str, np.ndarray]:
    """Return numeric parameter dict for a StateSpace block."""
    return {
        ss.A.path: np.array([[0.0, 1.0], [-4.0, -1.2]]),
        ss.B.path: np.array([[0.0], [1.0]]),
        ss.C.path: np.array([[1.0, 0.0]]),
        ss.D.path: np.array([[0.0]]),
    }


class TestFlyRulerEnv:
    """Tests for the single-environment interface."""

    def test_reset_step_numpy(self, numpy_model: tuple[Any, Any]) -> None:
        model, ss = numpy_model
        p = model.build_p(_numeric_params(ss))

        env = NumpyEnv(model)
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
        assert isinstance(state.monitor, np.ndarray)

        new_state, info = env.step(state, np.array([0.5]))
        assert new_state.step_count.item() == 1
        assert np.isclose(new_state.t.item(), 0.01)
        assert isinstance(new_state.x, np.ndarray)
        assert isinstance(new_state.monitor, np.ndarray)

    def test_reset_step_jax(self, jax_model: tuple[Any, Any]) -> None:
        model, ss = jax_model
        p = model.build_p(_numeric_params(ss))

        env = JaxEnv(model)
        state = env.reset(p=p)

        assert isinstance(state.x, jnp.ndarray)
        assert state.x.shape == (2,)
        assert isinstance(state.y, jnp.ndarray)
        assert state.y.shape == (1,)
        assert isinstance(state.monitor, jnp.ndarray)

        new_state, info = env.step(state, jnp.array([0.5]))
        assert new_state.step_count.item() == 1
        assert np.isclose(new_state.t.item(), 0.01)
        assert isinstance(new_state.monitor, jnp.ndarray)

    def test_codegen_casadi(self, casadi_model: tuple[Any, Any]) -> None:
        model, ss = casadi_model
        p = model.build_p(_numeric_params(ss))

        env = JaxEnv(model, use_codegen=True)
        state = env.reset(p=p)

        assert isinstance(state.x, jnp.ndarray)
        assert state.x.shape == (2,)
        assert isinstance(state.y, jnp.ndarray)
        assert state.y.shape == (1,)
        assert isinstance(state.monitor, jnp.ndarray)

        new_state, info = env.step(state, jnp.array([0.5]))
        assert new_state.step_count.item() == 1
        assert np.isclose(new_state.t.item(), 0.01)
        assert isinstance(new_state.monitor, jnp.ndarray)

    def test_default_initial_state(self, numpy_model: tuple[Any, Any]) -> None:
        """reset without arguments should zero-initialise all fields."""
        model, _ss = numpy_model
        env = NumpyEnv(model)
        state = env.reset()

        assert state.step_count.item() == 0
        assert state.t.item() == 0.0
        np.testing.assert_array_equal(np.asarray(state.x), np.zeros((2,)))
        np.testing.assert_array_equal(np.asarray(state.u), np.zeros((1,)))


class TestFlyRulerVectorizedEnv:
    """Tests for the vectorised environment interface."""

    def test_vectorized_jax(self, jax_model: tuple[Any, Any]) -> None:
        model, ss = jax_model
        p_single = model.build_p(_numeric_params(ss))
        p = jnp.tile(jnp.array(p_single), (4, 1))

        env = JaxVectorizedEnv(model, num_envs=4)
        state = env.reset(p=p)

        assert state.x.shape == (4, 2)
        assert state.y.shape == (4, 1)
        assert state.step_count.item() == 0
        assert isinstance(state.monitor, jnp.ndarray)

        new_state, info = env.step(state, jnp.ones((4, 1)) * 0.5)
        assert new_state.step_count.item() == 1
        assert np.isclose(new_state.t.item(), 0.01)
        assert new_state.x.shape == (4, 2)
        assert isinstance(new_state.monitor, jnp.ndarray)

    def test_vectorized_codegen_casadi(self, casadi_model: tuple[Any, Any]) -> None:
        model, ss = casadi_model
        p_single = model.build_p(_numeric_params(ss))
        p = np.tile(np.asarray(p_single), (4, 1))

        env = NumpyVectorizedEnv(model, num_envs=4, use_codegen=True)
        state = env.reset(p=p)

        assert state.x.shape == (4, 2)
        assert state.y.shape == (4, 1)
        assert state.step_count.item() == 0
        assert isinstance(state.monitor, np.ndarray)

        new_state, info = env.step(state, np.ones((4, 1)) * 0.5)
        assert new_state.step_count.item() == 1
        assert np.isclose(new_state.t.item(), 0.01)
        assert new_state.x.shape == (4, 2)
        assert isinstance(new_state.monitor, np.ndarray)
