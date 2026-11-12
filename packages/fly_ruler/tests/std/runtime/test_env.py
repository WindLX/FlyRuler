"""Tests for FlyRulerEnv and FlyRulerVectorizedEnv."""

from __future__ import annotations

import subprocess
import sys
from typing import cast

import jax
import jax.numpy as jnp
import numpy as np
import pytest
from fly_ruler_core import OperationContext, runtime, targets
from fly_ruler_core import api as fr
from fly_ruler_core import compiler as compilation
from fly_ruler_core.api.types import ModelDeclaration
from fly_ruler_core.model.description import VariableInfo
from fly_ruler_core.runtime.backend import JaxArray, NumpyArray
from fly_ruler_core.runtime.instance import CasadiModel, RuntimeInstance
from fly_ruler_core.targets import NativeBatchTarget
from fly_ruler_std.blocks.discrete import Delay, DelayConfig
from fly_ruler_std.runtime.env import (
    CasADiEnv,
    CasADiVectorizedEnv,
    JaxEnv,
    JaxVectorizedEnv,
    NumpyEnv,
    State,
)
from numpy.typing import ArrayLike


def _numeric_params() -> dict[str | VariableInfo, ArrayLike]:
    """Return numeric parameter dict for the test StateSpace block."""
    return {
        "Root.plant::A": np.array([[0.0, 1.0], [-4.0, -1.2]]),
        "Root.plant::B": np.array([[0.0], [1.0]]),
        "Root.plant::C": np.array([[1.0, 0.0]]),
        "Root.plant::D": np.array([[0.0]]),
    }


def _default_state_builder() -> ModelDeclaration:
    @fr.block
    def DefaultStatePlant() -> None:
        position = fr.state("position", (2,), default=[2.0, 3.0])
        memory = fr.dstate("memory", (1,), default=[5.0])
        command = fr.input("command", (1,))
        fr.dynamics({position: fr.math.vector([command[0], command[0]])})
        fr.next_step({memory: position[0:1]})
        fr.output("observed", position[0] + memory[0])

    @fr.system
    def DefaultStateSystem() -> None:
        command = fr.input("command", (1,))
        plant = DefaultStatePlant("plant")
        command >> plant.command
        fr.export(observed=plant.observed)

    return DefaultStateSystem.build("DefaultStateSystem")


def _delay_builder() -> ModelDeclaration:
    @fr.system
    def DelaySystem() -> None:
        command = fr.input("command", (1,))
        delay = Delay("delay", DelayConfig(steps=2, shape=(1,), initial_value=[10.0]))
        command >> delay.u
        fr.export(value=delay.y)

    return DelaySystem.build("DelaySystem")


class TestFlyRulerEnv:
    """Tests for the single-environment interface."""

    def test_reset_step_numpy(
        self, env_numpy_model: RuntimeInstance[NumpyArray]
    ) -> None:
        p = env_numpy_model.p.build(_numeric_params())

        env = NumpyEnv(env_numpy_model)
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

    def test_reset_step_jax(self, env_jax_model: RuntimeInstance[JaxArray]) -> None:
        p = env_jax_model.p.build(_numeric_params())

        env = JaxEnv(env_jax_model)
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

    def test_codegen_casadi(self, env_casadi_model: CasadiModel) -> None:
        p = env_casadi_model.to_numpy(
            env_casadi_model.p.build(_numeric_params())
        ).reshape(-1)

        env = CasADiEnv(env_casadi_model)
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
        self, env_numpy_model: RuntimeInstance[NumpyArray]
    ) -> None:
        """reset without arguments should zero-initialize state and input."""
        env = NumpyEnv(env_numpy_model)
        state = env.reset()

        assert state.step_count.item() == 0
        assert state.t.item() == 0.0
        np.testing.assert_array_equal(np.asarray(state.x), np.zeros((2,)))
        np.testing.assert_array_equal(np.asarray(state.u), np.zeros((1,)))


class TestFlyRulerVectorizedEnv:
    """Tests for the vectorized environment interface."""

    def test_vectorized_jax(self, env_jax_model: RuntimeInstance[JaxArray]) -> None:
        p_single = env_jax_model.p.build(_numeric_params())
        p = jnp.tile(jnp.asarray(p_single), (4, 1))

        env = JaxVectorizedEnv(env_jax_model, num_envs=4)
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

    def test_vectorized_codegen_casadi(self, env_casadi_model: CasadiModel) -> None:
        p_single = env_casadi_model.to_numpy(
            env_casadi_model.p.build(_numeric_params())
        )
        p = np.tile(p_single.reshape(-1), (4, 1))

        env = CasADiVectorizedEnv(env_casadi_model, num_envs=4)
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

    def test_vectorized_native_batch_size_one(
        self, env_casadi_model: CasadiModel
    ) -> None:
        p = env_casadi_model.to_numpy(
            env_casadi_model.p.build(_numeric_params())
        ).reshape((1, -1))
        env = CasADiVectorizedEnv(env_casadi_model, num_envs=1)
        state = env.reset(p=p)

        assert state.x.shape == (1, 2)
        assert state.y.shape == (1, 1)
        new_state, info = env.step(state, np.array([[0.5]]))
        assert new_state.x.shape == (1, 2)
        assert new_state.y.shape == (1, 1)
        assert info["effects"] is new_state.effects

    def test_vectorized_native_batch_target_size_must_match(
        self, env_casadi_model: CasadiModel
    ) -> None:
        with pytest.raises(ValueError, match="does not match num_envs"):
            CasADiVectorizedEnv(
                env_casadi_model,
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


def test_numpy_environment_import_does_not_load_installed_jax() -> None:
    completed = subprocess.run(
        [
            sys.executable,
            "-c",
            "import sys; import fly_ruler_std.runtime.env; "
            "assert 'jax' not in sys.modules",
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0


def test_numpy_environment_runs_when_jax_import_is_blocked() -> None:
    source = """
from fly_ruler_core import runtime

import importlib.abc
import sys

class BlockJax(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path, target=None):
        if fullname == 'jax' or fullname.startswith('jax.'):
            raise ModuleNotFoundError('JAX intentionally blocked in this probe')
        return None

sys.meta_path.insert(0, BlockJax())
from fly_ruler_core import api as fr, compiler, artifacts, targets
from fly_ruler_std.runtime.env import NumpyEnv

@fr.system
def EmptySystem():
    pass

program = compiler.prepare(EmptySystem.build('Empty'))
model = runtime.bind(compiler.compile(program, target=targets.numpy))
state = NumpyEnv(model).reset()
assert state.x.shape == (0,)
assert 'jax' not in sys.modules
"""
    completed = subprocess.run(
        [sys.executable, "-c", source],
        check=True,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0


def test_numpy_reset_uses_model_defaults_and_explicit_values_override() -> None:
    model_program = compilation.prepare(_default_state_builder())
    model_target = compilation.compile(model_program, target=targets.numpy)
    model = runtime.bind(model_target)
    env = NumpyEnv(model)
    state = env.reset()
    np.testing.assert_array_equal(state.x, [2.0, 3.0])
    np.testing.assert_array_equal(state.xd, [5.0])

    overridden = env.reset(
        x=np.array([8.0, 9.0]),
        xd=np.array([4.0]),
        u=np.array([0.5]),
    )
    np.testing.assert_array_equal(overridden.x, [8.0, 9.0])
    np.testing.assert_array_equal(overridden.xd, [4.0])
    np.testing.assert_array_equal(overridden.u, [0.5])


def test_discrete_delay_output_keeps_existing_state_update_timing() -> None:
    model_program = compilation.prepare(_delay_builder())
    model_target = compilation.compile(model_program, target=targets.numpy)
    model = runtime.bind(model_target)
    env = NumpyEnv(model)
    state = env.reset()
    np.testing.assert_array_equal(state.xd, [10.0, 10.0])
    np.testing.assert_array_equal(state.y, [10.0])

    state, _ = env.step(state, np.array([1.0]))
    np.testing.assert_array_equal(state.xd, [1.0, 10.0])
    np.testing.assert_array_equal(state.y, [10.0])
    state, _ = env.step(state, np.array([2.0]))
    np.testing.assert_array_equal(state.xd, [2.0, 1.0])
    np.testing.assert_array_equal(state.y, [10.0])
    state, _ = env.step(state, np.array([3.0]))
    np.testing.assert_array_equal(state.xd, [3.0, 2.0])
    np.testing.assert_array_equal(state.y, [1.0])


def test_jax_environment_registers_state_and_uses_model_defaults() -> None:
    model_program = compilation.prepare(_default_state_builder())
    model_target = compilation.compile(model_program, target=targets.jax)
    model = runtime.bind(model_target)
    env = JaxEnv(model)
    state = env.reset()
    np.testing.assert_array_equal(np.asarray(state.x), [2.0, 3.0])
    np.testing.assert_array_equal(np.asarray(state.xd), [5.0])
    overridden = env.reset(
        x=jnp.array([8.0, 9.0]),
        xd=jnp.array([4.0]),
        u=jnp.array([0.5]),
        custom_data={"token": jnp.array(7.0)},
    )
    np.testing.assert_array_equal(np.asarray(overridden.x), [8.0, 9.0])
    np.testing.assert_array_equal(np.asarray(overridden.xd), [4.0])
    compiled = jax.jit(lambda item: item.x + item.custom_data["token"])(overridden)
    np.testing.assert_array_equal(np.asarray(compiled), [15.0, 16.0])


def test_jax_vectorized_reset_repeats_defaults_and_keeps_batch_axis() -> None:
    model_program = compilation.prepare(_default_state_builder())
    model_target = compilation.compile(model_program, target=targets.jax)
    model = runtime.bind(model_target)
    for num_envs in (1, 4):
        env = JaxVectorizedEnv(model, num_envs=num_envs)
        state = env.reset()
        assert state.x.shape == (num_envs, 2)
        assert state.xd.shape == (num_envs, 1)
        np.testing.assert_array_equal(
            np.asarray(state.x), np.tile([[2.0, 3.0]], (num_envs, 1))
        )
        np.testing.assert_array_equal(np.asarray(state.xd), np.full((num_envs, 1), 5.0))
        overridden = env.reset(
            x=jnp.full((num_envs, 2), 8.0),
            xd=jnp.full((num_envs, 1), 4.0),
            u=jnp.full((num_envs, 1), 0.5),
        )
        np.testing.assert_array_equal(
            np.asarray(overridden.x), np.full((num_envs, 2), 8.0)
        )


@pytest.mark.parametrize("num_envs", [1, 4])
def test_casadi_native_batch_reset_repeats_model_defaults(
    num_envs: int, tmp_path
) -> None:
    compiler_context = OperationContext()
    model_program = compilation.prepare(_default_state_builder())
    model_target = compilation.compile(model_program, target=targets.casadi)
    model = runtime.bind(model_target)
    env = CasADiVectorizedEnv(model, num_envs=num_envs, context=compiler_context)
    state = env.reset()
    assert state.x.shape == (num_envs, 2)
    assert state.xd.shape == (num_envs, 1)
    np.testing.assert_array_equal(state.x, np.tile([[2.0, 3.0]], (num_envs, 1)))
    np.testing.assert_array_equal(state.xd, np.full((num_envs, 1), 5.0))
    overridden = env.reset(
        x=np.full((num_envs, 2), 8.0),
        xd=np.full((num_envs, 1), 4.0),
        u=np.full((num_envs, 1), 0.5),
    )
    np.testing.assert_array_equal(overridden.x, np.full((num_envs, 2), 8.0))


def test_state_can_be_created_after_jax_import_without_environment_wrapper() -> None:
    state = State(
        step_count=jnp.arange(2),
        t=jnp.arange(2, dtype=float),
        x=jnp.asarray([[1.0], [2.0]]),
        xd=jnp.asarray([[2.0], [3.0]]),
        p=jnp.zeros((2, 0)),
        u=jnp.zeros((2, 0)),
        y=jnp.asarray([[3.0], [5.0]]),
        effects=jnp.zeros((2, 0)),
        custom_data={"counter": jnp.asarray([4.0, 5.0])},
    )
    mapped = jax.vmap(lambda item: item.x[0] + item.custom_data["counter"])(state)
    assert mapped.shape == (2,)
    compiled = jax.jit(lambda item: item.x + item.custom_data["counter"][:, None])(
        state
    )
    np.testing.assert_array_equal(np.asarray(compiled), [[5.0], [7.0]])
