"""Tests for quadrotor motor and aerodynamic blocks (Signal-first API)."""

from __future__ import annotations

import fly_ruler_core as fr
import numpy as np
import pytest

from fr_quad.blocks import QuadRotorAerodynamics, QuadRotorConfig, QuadRotorMotor


@pytest.fixture
def rotor_config() -> QuadRotorConfig:
    return QuadRotorConfig()


def _compile(ir: fr.PyIrBuilder):
    return fr.Compiler(
        fr.CompilerSpec(backend="numpy", integrator="euler", dt=0.01)
    ).compile(ir)


def _resource_map(ir: fr.PyIrBuilder) -> dict:
    from fly_ruler_core.core.api.resource_namespace import _RESOURCE_REGISTRY

    return {
        p: _RESOURCE_REGISTRY[p] for p in ir.resource_paths if p in _RESOURCE_REGISTRY
    }


class TestQuadRotorMotor:
    def test_compiles(self, rotor_config: QuadRotorConfig) -> None:
        @fr.system
        def Sys():
            cmd = fr.input("motor_cmds", (4,))
            rotor = QuadRotorMotor(rotor_config, name="rotor")
            fr.connect(cmd, rotor.motor_cmds)
            fr.export(rpm=rotor.motor_rpms_out)

        ir = Sys(name="motor_test")
        model = _compile(ir)
        assert model is not None

    def test_motor_has_correct_state_dimensions(
        self, rotor_config: QuadRotorConfig
    ) -> None:
        @fr.system
        def Sys():
            cmd = fr.input("motor_cmds", (4,))
            rotor = QuadRotorMotor(rotor_config, name="rotor")
            fr.connect(cmd, rotor.motor_cmds)
            fr.export(rpm=rotor.motor_rpms_out)

        ir = Sys(name="motor_test")
        model = _compile(ir)
        assert model.module.n_x == 4  # 4 motor RPMs
        assert model.module.n_u == 4  # 4 motor commands

    def test_full_throttle_compiles_and_runs(
        self, rotor_config: QuadRotorConfig
    ) -> None:
        @fr.system
        def Sys():
            cmd = fr.input("motor_cmds", (4,))
            rotor = QuadRotorMotor(rotor_config, name="rotor")
            fr.connect(cmd, rotor.motor_cmds)
            fr.export(rpm=rotor.motor_rpms_out)

        ir = Sys(name="motor_test")
        model = _compile(ir)
        resources = _resource_map(ir)

        x0 = model.x.build({"motor_rpms": np.full(4, rotor_config.initial_rpm * 0.5)})
        xd0 = model.xd.build()
        u0 = model.u.build({"motor_cmds": np.ones(4)})
        p0 = model.p.build({})

        xs, ys, _effects = model.discrete_fn(
            0.0, x0, xd0, u0, p0, 1, resource_data=resources
        )
        # Motor RPMs should be present in state (path-based key)
        x1 = model.get_x(xs[0])
        rpm_key = [k for k in x1 if "motor_rpms" in k][0]
        assert len(x1[rpm_key]) == 4


class TestQuadRotorAerodynamics:
    def test_compiles(self, rotor_config: QuadRotorConfig) -> None:
        @fr.system
        def Sys():
            rpms = fr.input("motor_rpms", (4,))
            vel = fr.input("vel_body", (3,))
            aero = QuadRotorAerodynamics(rotor_config, name="aero")
            fr.connect(rpms, aero.motor_rpms)
            fr.connect(vel, aero.vel_body)
            fr.export(force=aero.force_body, moment=aero.moment_body)

        ir = Sys(name="aero_test")
        model = _compile(ir)
        assert model is not None

    def test_zero_velocity_symmetric_thrust_produces_no_moment(
        self, rotor_config: QuadRotorConfig
    ) -> None:
        @fr.system
        def Sys():
            rpms = fr.input("motor_rpms", (4,))
            vel = fr.input("vel_body", (3,))
            aero = QuadRotorAerodynamics(rotor_config, name="aero")
            fr.connect(rpms, aero.motor_rpms)
            fr.connect(vel, aero.vel_body)
            fr.export(force=aero.force_body, moment=aero.moment_body)

        ir = Sys(name="aero_test")
        model = _compile(ir)
        resources = _resource_map(ir)

        x0 = model.x.build()
        xd0 = model.xd.build()
        u0 = model.u.build(
            {
                "motor_rpms": np.full(4, rotor_config.initial_rpm),
                "vel_body": np.zeros(3),
            }
        )
        p0 = model.p.build({})

        xs, ys, _effects = model.discrete_fn(
            0.0, x0, xd0, u0, p0, 1, resource_data=resources
        )
        y = model.get_y(ys[0])
        # No velocity => no drag; symmetric thrust => no roll/pitch moment
        np.testing.assert_allclose(y["Root::force"][:2], 0.0, atol=1e-6)
        np.testing.assert_allclose(y["Root::moment"], 0.0, atol=1e-6)
