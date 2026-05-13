"""Tests for quadrotor motor and aerodynamic blocks."""

from __future__ import annotations

from typing import Any

import numpy as np
import pytest
from fly_ruler_core import BlockDefinition, Compiler, CompilerSpec, System
from fly_ruler_std.backends import NumpyBackend
from fly_ruler_std.integrator import RK4Integrator

from fr_quad.blocks import QuadRotorAerodynamics, QuadRotorConfig, QuadRotorMotor


@pytest.fixture
def rotor_config() -> QuadRotorConfig:
    return QuadRotorConfig()


class TestQuadRotorMotorDefinition:
    """Block definition (ports, dimensions)."""

    def test_define_returns_block_definition(
        self, rotor_config: QuadRotorConfig
    ) -> None:
        bd = QuadRotorMotor.define(rotor_config)
        assert isinstance(bd, BlockDefinition)

    def test_input_ports(self, rotor_config: QuadRotorConfig) -> None:
        bd = QuadRotorMotor.define(rotor_config)
        assert bd.inputs["motor_cmds"].dim == (4,)

    def test_output_ports(self, rotor_config: QuadRotorConfig) -> None:
        bd = QuadRotorMotor.define(rotor_config)
        assert bd.outputs["motor_rpms_out"].dim == (4,)
        assert bd.outputs["motor_rpms_out"].source == "state"

    def test_state_ports(self, rotor_config: QuadRotorConfig) -> None:
        bd = QuadRotorMotor.define(rotor_config)
        assert bd.states["motor_rpms"].dim == (4,)


class TestQuadRotorAerodynamicsDefinition:
    """Aerodynamic block definition."""

    def test_input_ports(self, rotor_config: QuadRotorConfig) -> None:
        bd = QuadRotorAerodynamics.define(rotor_config)
        assert bd.inputs["motor_rpms"].dim == (4,)
        assert bd.inputs["vel_body"].dim == (3,)

    def test_output_ports(self, rotor_config: QuadRotorConfig) -> None:
        bd = QuadRotorAerodynamics.define(rotor_config)
        assert bd.outputs["force_body"].dim == (3,)
        assert bd.outputs["moment_body"].dim == (3,)
        assert bd.outputs["force_body"].source == "input"
        assert bd.outputs["moment_body"].source == "input"


class TestQuadRotorSimulation:
    """Simulation behaviour of the split rotor/aerodynamic pair."""

    def _build_motor_system(
        self, rotor_config: QuadRotorConfig
    ) -> tuple[Any, Any, Any]:
        """Build a minimal System with only the motor dynamics block."""
        system = System(NumpyBackend, name="motor_only")
        rotor = system.add_block(
            QuadRotorMotor,
            name="rotor",
            config=rotor_config,
        )
        system.expose_input("motor_cmds", rotor.inputs["motor_cmds"])
        system.expose_output("motor_rpms_out", rotor.outputs["motor_rpms_out"])

        model = Compiler(CompilerSpec(integrator_cls=RK4Integrator, dt=0.01)).compile(
            system
        )
        return model, system, rotor

    def _build_aero_system(
        self, rotor_config: QuadRotorConfig
    ) -> tuple[Any, Any, Any]:
        """Build a minimal System with only the aerodynamic block."""
        system = System(NumpyBackend, name="aero_only")
        aero = system.add_block(
            QuadRotorAerodynamics,
            name="aerodynamics",
            config=rotor_config,
        )
        system.expose_input("motor_rpms", aero.inputs["motor_rpms"])
        system.expose_input("vel_body", aero.inputs["vel_body"])
        system.expose_output("force_body", aero.outputs["force_body"])
        system.expose_output("moment_body", aero.outputs["moment_body"])

        model = Compiler(CompilerSpec(integrator_cls=RK4Integrator, dt=0.01)).compile(
            system
        )
        return model, system, aero

    def test_zero_velocity_produces_no_drag(
        self, rotor_config: QuadRotorConfig
    ) -> None:
        """With zero velocity drag vanishes (thrust may still exist)."""
        model, system, _aero = self._build_aero_system(rotor_config)

        x0 = model.build_x()
        xd0 = model.build_xd()
        u0 = model.build_u(
            {
                system.motor_rpms.path: np.full(4, rotor_config.initial_rpm),
                system.vel_body.path: np.zeros(3),
            }
        )
        p0 = model.build_p({})

        _, _, y, _ = model.discrete_fn(0.0, x0, xd0, u0, p0)
        y_group = model.get_y(y)
        force = y_group[system.force_body.path]
        moment = y_group[system.moment_body.path]

        # No velocity => no drag; symmetric thrust => no moment.
        np.testing.assert_allclose(force[:2], 0.0, atol=1e-6)
        np.testing.assert_allclose(moment, 0.0, atol=1e-6)

    def test_motor_rpms_decrease_with_negative_throttle(
        self, rotor_config: QuadRotorConfig
    ) -> None:
        """Negative command causes motor RPMs to decay."""
        model, system, rotor = self._build_motor_system(rotor_config)

        x0 = model.build_x(
            {rotor.states["motor_rpms"].path: np.full(4, rotor_config.initial_rpm)}
        )
        xd0 = model.build_xd()
        u0 = model.build_u({system.motor_cmds.path: np.full(4, -1.0)})
        p0 = model.build_p({})

        x, _, _, _ = model.discrete_fn(0.0, x0, xd0, u0, p0)
        x_group = model.get_x(x)
        rpms = x_group[rotor.states["motor_rpms"].path]
        # Negative command maps to low PWM / low target RPM.
        assert np.all(rpms < rotor_config.initial_rpm)

    def test_full_throttle_increases_rpms(self, rotor_config: QuadRotorConfig) -> None:
        """Full command causes motor RPMs to increase."""
        model, system, rotor = self._build_motor_system(rotor_config)

        x0 = model.build_x(
            {rotor.states["motor_rpms"].path: np.full(4, rotor_config.initial_rpm)}
        )
        xd0 = model.build_xd()
        u0 = model.build_u({system.motor_cmds.path: np.ones(4)})
        p0 = model.build_p({})

        x, _, _, _ = model.discrete_fn(0.0, x0, xd0, u0, p0)
        x_group = model.get_x(x)
        rpms = x_group[rotor.states["motor_rpms"].path]
        assert np.all(rpms > rotor_config.initial_rpm)

    def test_drag_opposes_velocity(self, rotor_config: QuadRotorConfig) -> None:
        """A non-zero body velocity should produce drag opposing it."""
        model, system, _aero = self._build_aero_system(rotor_config)

        x0 = model.build_x()
        xd0 = model.build_xd()
        vel = np.array([5.0, -3.0, 2.0])
        u0 = model.build_u(
            {
                system.motor_rpms.path: np.full(4, rotor_config.initial_rpm),
                system.vel_body.path: vel,
            }
        )
        p0 = model.build_p({})

        _, _, y, _ = model.discrete_fn(0.0, x0, xd0, u0, p0)
        y_group = model.get_y(y)
        force = y_group[system.force_body.path]
        # Drag opposes velocity (component-wise)
        assert force[0] < 0.0  # opposes +x velocity
        assert force[1] > 0.0  # opposes -y velocity
