"""Tests for the quadcopter model (Signal-first API)."""

import fly_ruler_core as fr
import numpy as np
import pytest

from fr_quad.blocks import QuadRotorConfig
from fr_quad.system import QuadSystem, build_initial_state


@pytest.fixture
def rotor_config() -> QuadRotorConfig:
    return QuadRotorConfig()


def _compile(ir: fr.PyIrBuilder | fr.SubsystemHandle):
    if not isinstance(ir, fr.PyIrBuilder):
        raise TypeError("expected a top-level system builder")
    return fr.Compiler(
        fr.CompilerSpec(backend=fr.backends.numpy, integrator="euler", dt=0.01)
    ).compile(ir)


class TestQuadCompilation:
    def test_compiles_with_numpy(self, rotor_config: QuadRotorConfig) -> None:
        ir = QuadSystem(rotor_config, name="quad")
        model = _compile(ir)

        assert model.module.n_x == 17
        assert model.module.n_u == 4
        assert model.module.n_y == 23

    def test_initial_state_shape(self, rotor_config: QuadRotorConfig) -> None:
        ir = QuadSystem(rotor_config, name="quad")
        model = _compile(ir)

        x0 = build_initial_state(model, rotor_config)
        assert x0.shape == (17,)

    def test_mass_defaults_are_consistent(self, rotor_config: QuadRotorConfig) -> None:
        model = _compile(QuadSystem(rotor_config, name="quad"))
        defaults = model.p.read(model.p.default(), by="path")

        np.testing.assert_allclose(defaults["Root.rb::mass"], [rotor_config.mass])
        np.testing.assert_allclose(defaults["Root.gravity::mass"], [rotor_config.mass])


class TestQuadSimulation:
    def test_free_fall_step(self, rotor_config: QuadRotorConfig) -> None:
        ir = QuadSystem(rotor_config, name="quad")
        model = _compile(ir)

        free_fall_config = rotor_config.model_copy(update={"initial_rpm": 0.0})
        x0 = build_initial_state(model, free_fall_config)
        xd0 = model.xd.build()
        u0 = model.u.build({"Root::motor_cmds": np.zeros(4)})
        p0 = model.p.default()

        xs, ys, _effects = model.discrete_fn(0.0, x0, xd0, u0, p0, 1)
        y = model.y.read(ys[0], by="path")

        # pos_ned should be 3 components
        assert len(y["Root::pos_ned"]) == 3
        # NED z is positive down, so gravity increases downward velocity.
        assert y["Root::vel_ned"][2] > 0
