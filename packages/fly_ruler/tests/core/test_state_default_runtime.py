from __future__ import annotations

import fly_ruler_core as core
import numpy as np
import pytest
from fly_ruler_core import api as fr
from fly_ruler_core import runtime, targets
from fly_ruler_core.runtime.backend import NumpyArray


@fr.block
def _StateDefaultsBlock() -> None:
    position = fr.state("position", (2,), default=[1.5, -2.0])
    zero_state = fr.state("zero_state", (1,))
    memory = fr.dstate("memory", (1,), default=[3.0])
    zero_memory = fr.dstate("zero_memory", (1,))
    fr.dynamics({position: position * 0.0, zero_state: zero_state * 0.0})
    fr.next_step({memory: position[0], zero_memory: zero_memory})


@fr.system
def _StateDefaultsSystem() -> None:
    fr.input("command", (1,))
    _StateDefaultsBlock("plant")


def _compile() -> runtime.RuntimeInstance[NumpyArray]:
    return runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(_StateDefaultsSystem.build("Root")),
            target=targets.numpy,
        )
    )


def test_continuous_and_discrete_defaults_and_explicit_override() -> None:
    model = _compile()
    np.testing.assert_allclose(model.x.build(), [1.5, -2.0, 0.0])
    np.testing.assert_allclose(model.xd.build(), [3.0, 0.0])
    np.testing.assert_allclose(
        model.x.build({"Root.plant::position": [8.0, 9.0]}), [8.0, 9.0, 0.0]
    )
    np.testing.assert_allclose(
        model.xd.build({"Root.plant::memory": [7.0]}), [7.0, 0.0]
    )
    assert model.x.info("Root.plant::position").has_default
    assert not model.x.info("Root.plant::zero_state").has_default
    assert model.xd.info("Root.plant::memory").has_default
    assert not model.xd.info("Root.plant::zero_memory").has_default


def test_python_backend_state_defaults_keep_backend_array_types() -> None:
    numpy_model = _compile()
    assert type(numpy_model.x.build()) is np.ndarray
    assert type(numpy_model.xd.build()) is np.ndarray

    casadi = pytest.importorskip("casadi")
    casadi_model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(_StateDefaultsSystem.build("Root")),
            target=targets.casadi,
        )
    )
    assert type(casadi_model.x.build()) is casadi.DM
    assert type(casadi_model.xd.build()) is casadi.DM
    assert type(casadi_model.sx.x.build()) is casadi.SX
    assert type(casadi_model.sx.xd.build()) is casadi.SX
    assert type(casadi_model.mx.x.build()) is casadi.MX
    assert type(casadi_model.mx.xd.build()) is casadi.MX

    pytest.importorskip("jax")
    jax_model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(_StateDefaultsSystem.build("Root")),
            target=targets.jax,
        )
    )
    assert type(jax_model.x.build()).__module__.startswith("jax")
    assert type(jax_model.xd.build()).__module__.startswith("jax")


def test_native_state_defaults_keep_numpy_array_types() -> None:
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(_StateDefaultsSystem.build("Root")),
            target=targets.NativeTarget(),
        )
    )
    assert type(model.x.build()) is np.ndarray
    assert type(model.xd.build()) is np.ndarray
    np.testing.assert_allclose(model.x.build(), [1.5, -2.0, 0.0])
    np.testing.assert_allclose(model.xd.build(), [3.0, 0.0])


@pytest.mark.parametrize("batch_size", [1, 4])
def test_native_batch_state_defaults_repeat_without_input_broadcast(
    batch_size: int,
) -> None:
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(_StateDefaultsSystem.build("Root")),
            target=targets.NativeBatchTarget(batch_size=batch_size),
        )
    )
    expected_x = np.tile([1.5, -2.0, 0.0], (batch_size, 1))
    expected_xd = np.tile([3.0, 0.0], (batch_size, 1))
    assert type(model.x.build()) is np.ndarray
    assert type(model.xd.build()) is np.ndarray
    np.testing.assert_allclose(model.x.build(), expected_x)
    np.testing.assert_allclose(model.xd.build(), expected_xd)
    np.testing.assert_allclose(
        model.x.build({"Root.plant::position": np.full((batch_size, 2), 4.0)}),
        np.column_stack(
            (np.full(batch_size, 4.0), np.full(batch_size, 4.0), np.zeros(batch_size))
        ),
    )
    shared_u = model.u.build({"Root::command": np.array([1.0])})
    np.testing.assert_array_equal(shared_u, np.tile([[1.0]], (batch_size, 1)))
