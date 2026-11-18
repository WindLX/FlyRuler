"""四旋翼电机与气动块（Signal-first API）测试。"""

from __future__ import annotations

import fly_ruler_core as fr
import numpy as np
import pytest
from fly_ruler_core.api.types import ModelDeclaration, SubsystemHandle
from fly_ruler_core.runtime.instance import RuntimeInstance

from fr_quad import QuadRotorAerodynamics, QuadRotorConfig, QuadRotorMotor


@pytest.fixture
def rotor_config() -> QuadRotorConfig:
    return QuadRotorConfig()


def _compile(ir: ModelDeclaration | SubsystemHandle):
    if not isinstance(ir, ModelDeclaration):
        raise TypeError("expected a top-level system builder")
    return fr.runtime.bind(
        fr.compiler.compile(
            fr.compiler.prepare(
                ir, settings=fr.ModelSettings(integrator="euler", dt=0.01)
            ),
            target=fr.targets.numpy,
        )
    )


@pytest.fixture
def aero_model(rotor_config: QuadRotorConfig):
    @fr.system
    def Sys():
        rpms = fr.input("motor_rpms", (4,))
        vel = fr.input("vel_air_body", (3,))
        aero = QuadRotorAerodynamics("aero", rotor_config.aero)
        fr.connect(rpms, aero.motor_rpms)
        fr.connect(vel, aero.vel_air_body)
        fr.export(force=aero.force_body, moment=aero.moment_body)

    return _compile(Sys.build("aero_test"))


def _aero_moment(model: RuntimeInstance, motor_rpms: np.ndarray) -> np.ndarray:
    x = model.x.build()
    u = model.u.build(
        {
            "Root::motor_rpms": motor_rpms,
            "Root::vel_air_body": np.zeros(3),
        }
    )
    _x, _xd, y, _effects = model.discrete_fn(
        0.0, x, model.xd.build(), u, model.p.default()
    )
    return np.asarray(model.y.read(y, by="path")["Root::moment"], dtype=float)


class TestQuadRotorMotor:
    def test_compiles(self, rotor_config: QuadRotorConfig) -> None:
        @fr.system
        def Sys():
            cmd = fr.input("motor_cmds", (4,))
            rotor = QuadRotorMotor("rotor", rotor_config.motor)
            fr.connect(cmd, rotor.motor_cmds)
            fr.export(rpm=rotor.motor_rpms_out)

        ir = Sys.build("motor_test")
        model = _compile(ir)
        assert model is not None

    def test_motor_has_correct_state_dimensions(
        self, rotor_config: QuadRotorConfig
    ) -> None:
        @fr.system
        def Sys():
            cmd = fr.input("motor_cmds", (4,))
            rotor = QuadRotorMotor("rotor", rotor_config.motor)
            fr.connect(cmd, rotor.motor_cmds)
            fr.export(rpm=rotor.motor_rpms_out)

        ir = Sys.build("motor_test")
        model = _compile(ir)
        assert model.n_x == 4  # 4 motor RPMs
        assert model.n_u == 4  # 4 motor commands

    def test_full_throttle_compiles_and_runs(
        self, rotor_config: QuadRotorConfig
    ) -> None:
        @fr.system
        def Sys():
            cmd = fr.input("motor_cmds", (4,))
            rotor = QuadRotorMotor("rotor", rotor_config.motor)
            fr.connect(cmd, rotor.motor_cmds)
            fr.export(rpm=rotor.motor_rpms_out)

        ir = Sys.build("motor_test")
        model = _compile(ir)

        x0 = model.x.build(
            {"Root.rotor::motor_rpms": np.full(4, 5271.2117152035735 * 0.5)}
        )
        xd0 = model.xd.build()
        u0 = model.u.build({"Root::motor_cmds": np.ones(4)})
        p0 = model.p.default()

        x, xd, y, effects = model.discrete_fn(0.0, x0, xd0, u0, p0)
        # Motor RPMs should be present in state (path-based key)
        x1 = model.x.read(x, by="path")
        rpm_key = [k for k in x1 if "motor_rpms" in k][0]
        assert len(x1[rpm_key]) == 4

    def test_motor_off_target_does_not_drive_rpm_negative(
        self, rotor_config: QuadRotorConfig
    ) -> None:
        @fr.system
        def Sys():
            cmd = fr.input("motor_cmds", (4,))
            rotor = QuadRotorMotor("rotor", rotor_config.motor)
            fr.connect(cmd, rotor.motor_cmds)
            fr.export(rpm=rotor.motor_rpms_out)

        model = _compile(Sys.build("motor_test"))
        x = model.x.build({"Root.rotor::motor_rpms": np.zeros(4)})
        u = model.u.build({"Root::motor_cmds": -np.ones(4)})
        xdot, _xd, _y, _effects = model.continuous_fn(
            0.0, x, model.xd.build(), u, model.p.default()
        )

        np.testing.assert_allclose(np.asarray(xdot), np.zeros(4), atol=1e-12)


class TestQuadRotorAerodynamics:
    def test_compiles(self, aero_model: RuntimeInstance) -> None:
        assert aero_model is not None

    def test_zero_velocity_symmetric_thrust_produces_no_moment(
        self, rotor_config: QuadRotorConfig, aero_model: RuntimeInstance
    ) -> None:
        moment = _aero_moment(aero_model, np.full(4, 5271.2117152035735, dtype=float))
        np.testing.assert_allclose(moment, np.zeros(3), atol=1e-12)

    def test_yaw_reaction_torque_sign_matches_motor_pairs(
        self, rotor_config: QuadRotorConfig, aero_model: RuntimeInstance
    ) -> None:
        positive = np.array([6000.0, 6000.0, 4000.0, 4000.0])
        negative = np.array([4000.0, 4000.0, 6000.0, 6000.0])
        positive_moment = _aero_moment(aero_model, positive)
        negative_moment = _aero_moment(aero_model, negative)
        gain = rotor_config.aero.rpm_to_rads_gain
        expected_yaw = rotor_config.aero.z_torque_coefficient * (
            2.0 * (6000.0 * gain) ** 2 - 2.0 * (4000.0 * gain) ** 2
        )

        # Pair-wise commands cancel roll/pitch while isolating reaction torque.
        np.testing.assert_allclose(positive_moment[:2], np.zeros(2), atol=1e-12)
        np.testing.assert_allclose(negative_moment[:2], np.zeros(2), atol=1e-12)
        assert positive_moment[2] == pytest.approx(expected_yaw)
        assert negative_moment[2] == pytest.approx(-expected_yaw)

    def test_yaw_reaction_torque_scales_with_angular_speed_squared(
        self, aero_model: RuntimeInstance
    ) -> None:
        yaw_at_3000 = _aero_moment(aero_model, np.array([3000.0, 0.0, 0.0, 0.0]))[2]
        yaw_at_6000 = _aero_moment(aero_model, np.array([6000.0, 0.0, 0.0, 0.0]))[2]

        assert yaw_at_6000 / yaw_at_3000 == pytest.approx(4.0)

    def test_negative_intermediate_rpm_produces_no_aerodynamic_load(
        self, aero_model: RuntimeInstance
    ) -> None:
        moment = _aero_moment(
            aero_model, np.array([-1000.0, -2000.0, -3000.0, -4000.0])
        )

        np.testing.assert_allclose(moment, np.zeros(3), atol=1e-12)

    def test_zero_velocity_drag_jacobian_is_finite(
        self, rotor_config: QuadRotorConfig
    ) -> None:
        ca = pytest.importorskip("casadi")

        @fr.system
        def Sys() -> None:
            velocity = fr.input("velocity", (3,))
            aero = QuadRotorAerodynamics("aero", rotor_config.aero)
            fr.math.vector([0.0] * 4) >> aero.motor_rpms
            velocity >> aero.vel_air_body
            fr.export(force=aero.force_body)

        builder = Sys.build("Root")
        assert isinstance(builder, ModelDeclaration)
        model = fr.runtime.bind(
            fr.compiler.compile(
                fr.compiler.prepare(builder, settings=fr.ModelSettings()),
                target=fr.targets.casadi,
            )
        )
        velocity = ca.SX.sym("velocity", 3)
        _, _, force, _ = model.sx.continuous_fn(
            0.0, ca.SX.zeros(0), ca.SX.zeros(0), velocity, model.p.default()
        )
        derivative = ca.Function(
            "quad_drag_derivative", [velocity], [ca.jacobian(force, velocity)]
        )
        assert np.isfinite(np.asarray(derivative(np.zeros(3)))).all()


def test_motor_euler_step_matches_first_order_formula() -> None:
    cfg = QuadRotorConfig().motor

    @fr.system
    def Motor() -> None:
        command = fr.input("command", (4,))
        motor = QuadRotorMotor("motor", cfg)
        command >> motor.motor_cmds
        fr.export(rpm=motor.motor_rpms_out)

    model = _compile(Motor.build("Root"))
    start = np.array([1000.0, 2000.0, 3000.0, 4000.0])
    pwm = cfg.pwm_to_rpm_breakpoints[4]
    command = (pwm - cfg.pwm_min) / (cfg.pwm_max - cfg.pwm_min) * (
        cfg.cmd_max - cfg.cmd_min
    ) + cfg.cmd_min
    result = model.discrete_fn(
        0.0,
        model.x.build({"Root.motor::motor_rpms": start}),
        model.xd.build(),
        model.u.build({"Root::command": np.full(4, command)}),
        model.p.default(),
    )
    expected = start + 0.01 / cfg.motor_time_constant * (
        cfg.pwm_to_rpm_table[4] - start
    )
    np.testing.assert_allclose(
        model.x.read(result.x_next, by="path")["Root.motor::motor_rpms"],
        expected,
        atol=1e-10,
    )


@pytest.mark.parametrize(
    ("index", "roll_sign", "pitch_sign"),
    [(0, -1.0, 1.0), (1, 1.0, -1.0), (2, 1.0, 1.0), (3, -1.0, -1.0)],
)
def test_x_frame_single_rotor_moments(
    aero_model: RuntimeInstance, index: int, roll_sign: float, pitch_sign: float
) -> None:
    cfg = QuadRotorConfig().aero
    rpms = np.zeros(4)
    rpms[index] = cfg.rpm_to_thrust_breakpoints[4]
    moment = _aero_moment(aero_model, rpms)
    lever = cfg.arm_length / np.sqrt(2.0)
    thrust = cfg.rpm_to_thrust_table[4]
    expected = [
        roll_sign * lever * thrust,
        pitch_sign * lever * thrust,
        cfg.motor_directions[index]
        * cfg.z_torque_coefficient
        * (rpms[index] * cfg.rpm_to_rads_gain) ** 2,
    ]
    np.testing.assert_allclose(moment, expected, atol=1e-12)
