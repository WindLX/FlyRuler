"""Tests for quadrotor motor and aerodynamic blocks (Signal-first API)."""

from __future__ import annotations

import fly_ruler_core as fr
import numpy as np
import pytest

from fr_quad.blocks import QuadRotorAerodynamics, QuadRotorConfig, QuadRotorMotor


@pytest.fixture
def rotor_config() -> QuadRotorConfig:
    return QuadRotorConfig()


def _compile(ir: fr.PyIrBuilder | fr.SubsystemHandle):
    if not isinstance(ir, fr.PyIrBuilder):
        raise TypeError("expected a top-level system builder")
    return fr.Compiler(
        fr.CompilerSpec(backend=fr.backends.numpy, integrator="euler", dt=0.01)
    ).compile(ir)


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

        x0 = model.x.build(
            {"Root.rotor::motor_rpms": np.full(4, rotor_config.initial_rpm * 0.5)}
        )
        xd0 = model.xd.build()
        u0 = model.u.build({"Root::motor_cmds": np.ones(4)})
        p0 = model.p.default()

        xs, _ys, _effects = model.discrete_fn(0.0, x0, xd0, u0, p0, 1)
        # Motor RPMs should be present in state (path-based key)
        x1 = model.x.read(xs[0], by="path")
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

        x0 = model.x.build()
        xd0 = model.xd.build()
        u0 = model.u.build(
            {
                "Root::motor_rpms": np.full(4, rotor_config.initial_rpm),
                "Root::vel_body": np.zeros(3),
            }
        )
        p0 = model.p.default()

        _xs, ys, _effects = model.discrete_fn(0.0, x0, xd0, u0, p0, 1)
        y = model.y.read(ys[0], by="path")
        # No velocity => no drag; symmetric thrust => no roll/pitch moment
        np.testing.assert_allclose(y["Root::force"][:2], 0.0, atol=1e-6)
        np.testing.assert_allclose(y["Root::moment"], 0.0, atol=1e-6)
