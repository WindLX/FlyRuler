"""四旋翼模型（Signal-first API）测试。"""

import numpy as np
import pytest
from fly_ruler_core import ModelSettings, compiler, runtime, targets
from fly_ruler_core.api.types import ModelDeclaration, SubsystemHandle

from fr_quad.blocks import QuadRotorConfig
from fr_quad.system import QuadSystem, build_initial_state


@pytest.fixture
def rotor_config() -> QuadRotorConfig:
    return QuadRotorConfig()


def _compile(ir: ModelDeclaration | SubsystemHandle):
    if not isinstance(ir, ModelDeclaration):
        raise TypeError("expected a top-level system builder")
    return runtime.bind(
        compiler.compile(
            compiler.prepare(ir, settings=ModelSettings(integrator="euler", dt=0.01)),
            target=targets.numpy,
        )
    )


class TestQuadCompilation:
    def test_compiles_with_default_configuration(self) -> None:
        model = _compile(QuadSystem.build("quad"))

        assert model.n_x == 17

    def test_compiles_with_numpy(self, rotor_config: QuadRotorConfig) -> None:
        ir = QuadSystem.build("quad", rotor_config)
        model = _compile(ir)

        assert model.n_x == 17
        assert model.n_u == 26
        assert model.n_p == 20
        assert model.n_y == 103

    def test_initial_state_shape(self, rotor_config: QuadRotorConfig) -> None:
        ir = QuadSystem.build("quad", rotor_config)
        model = _compile(ir)

        x0 = build_initial_state(model, rotor_config)
        assert x0.shape == (17,)

    def test_mass_defaults_are_consistent(self, rotor_config: QuadRotorConfig) -> None:
        model = _compile(QuadSystem.build("quad", rotor_config))
        defaults = model.p.read(model.p.default(), by="path")
        np.testing.assert_allclose(defaults["Root.mass::mass_unc"], [0.0])
        np.testing.assert_allclose(defaults["Root.mass::inertia_unc"], np.zeros(6))


class TestQuadSimulation:
    def test_free_fall_step(self, rotor_config: QuadRotorConfig) -> None:
        ir = QuadSystem.build("quad", rotor_config)
        model = _compile(ir)

        free_fall_config = rotor_config.model_copy(update={"initial_rpm": 0.0})
        x0 = build_initial_state(model, free_fall_config, altitude_agl_m=1.0)
        xd0 = model.xd.build()
        u0 = model.u.build(
            {
                "Root::motor_cmds": -np.ones(4),
                "Root::wind_ned": np.zeros(3),
                "Root::sensor_noise": np.zeros(19),
            }
        )
        p0 = model.p.default()

        x, xd, y, effects = model.discrete_fn(0.0, x0, xd0, u0, p0)
        y = model.y.read(y, by="path")

        # pos_ned should be 3 components
        assert len(y["Root::pos_ned"]) == 3
        # NED z is positive down, so gravity increases downward velocity.
        assert y["Root::vel_ned"][2] > 0
        np.testing.assert_allclose(
            y["Root::specific_force_body"], np.zeros(3), atol=3e-4
        )
