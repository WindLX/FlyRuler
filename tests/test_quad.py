"""Tests for the quadcopter model."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
import rtoml
from fly_ruler_core import CompiledModel, Compiler, CompilerSpec, System
from fly_ruler_std.backends import NumpyBackend
from fly_ruler_std.integrator import RK4Integrator

from fr_quad.blocks import QuadRotorConfig
from fr_quad.system import build_initial_state, build_quad_system


@pytest.fixture
def rotor_config() -> QuadRotorConfig:
    return QuadRotorConfig()


class TestQuadCompilation:
    """Quadcopter model compilation and basic simulation."""

    def test_compiles_with_numpy(self, rotor_config: QuadRotorConfig) -> None:
        """The full quad model should compile without errors."""
        sys = build_quad_system(NumpyBackend, rotor_config)
        model = Compiler(CompilerSpec(integrator_cls=RK4Integrator, dt=0.01)).compile(
            sys
        )

        assert model.layout.dimensions.n_continuous_states == 17
        assert model.layout.dimensions.n_inputs == 4
        # 7 exposed outputs: pos_ned(3), vel_body(3), vel_ned(3), quat(4),
        # omega_body(3), euler(3), rpm(4) = 23
        assert model.layout.dimensions.n_outputs == 23

    def test_initial_state_shape(self, rotor_config: QuadRotorConfig) -> None:
        """Initial state vector should match model dimensions."""
        sys = build_quad_system(NumpyBackend, rotor_config)
        model = Compiler(CompilerSpec(integrator_cls=RK4Integrator, dt=0.01)).compile(
            sys
        )

        x0 = build_initial_state(model, sys, rotor_config)
        assert x0.shape == (17,)

    @staticmethod
    def _build_params(
        model: CompiledModel[np.ndarray], sys: System[np.ndarray]
    ) -> np.ndarray:
        """Build valid parameter vector for the quad model."""
        config_path = Path(__file__).parent.parent / "config.toml"
        with open(config_path, "rb") as fh:
            raw = fh.read().decode("utf-8")

        cfg = rtoml.loads(raw)
        uav = cfg["uav_model"]
        inertia = np.array(uav["inertia"], dtype=np.float64).reshape(3, 3)
        inertia_inv = np.linalg.inv(inertia)
        rb = sys.blocks["rigid_body"]
        gravity_force = sys.blocks["gravity_force"]
        return model.build_p(
            {
                rb.params["mass"].path: np.array([uav["mass"]]),
                rb.params["inertia"].path: inertia,
                rb.params["inertia_inv"].path: inertia_inv,
                rb.params["ref_lla"].path: np.zeros(3),
                gravity_force.params["mass"].path: np.array([uav["mass"]]),
            }
        )

    def test_hover_stability(self, rotor_config: QuadRotorConfig) -> None:
        """With zero motor commands and zero initial velocity, the quad
        should free-fall (accelerate downward due to gravity)."""
        sys = build_quad_system(NumpyBackend, rotor_config)
        model = Compiler(CompilerSpec(integrator_cls=RK4Integrator, dt=0.01)).compile(
            sys
        )

        x0 = build_initial_state(model, sys, rotor_config)
        xd0 = model.build_xd()
        u0 = model.build_u({sys.motor_cmds.path: np.zeros(4)})
        p0 = self._build_params(model, sys)

        # Run 10 steps
        x = x0
        xd = xd0
        for i in range(10):
            t = i * 0.01
            x, xd, y, _ = model.discrete_fn(t, x, xd, u0, p0)

        # After free-fall, NED z-position should increase (Down is positive).
        y_group = model.get_y(y)
        pos_ned = y_group[sys.pos_ned.path]
        assert pos_ned[2] > 0.0

    def test_motor_spin_up(self, rotor_config: QuadRotorConfig) -> None:
        """With full throttle, motor RPMs should increase."""
        sys = build_quad_system(NumpyBackend, rotor_config)
        model = Compiler(CompilerSpec(integrator_cls=RK4Integrator, dt=0.01)).compile(
            sys
        )

        x0 = build_initial_state(model, sys, rotor_config)
        xd0 = model.build_xd()
        u0 = model.build_u({sys.motor_cmds.path: np.ones(4)})  # full throttle
        p0 = self._build_params(model, sys)

        # Run a few steps
        x = x0
        xd = xd0
        for i in range(5):
            t = i * 0.01
            x, xd, y, _ = model.discrete_fn(t, x, xd, u0, p0)

        # RPM should have increased from initial value
        rotor = sys.blocks["rotor"]
        x_group = model.get_x(x)
        motor_rpms = x_group[rotor.states["motor_rpms"].path]
        assert np.all(motor_rpms > rotor_config.initial_rpm)
