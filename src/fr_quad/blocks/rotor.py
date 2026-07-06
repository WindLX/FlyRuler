"""Quadrotor motor and aerodynamic force/moment blocks (Signal-first API)."""

import fly_ruler_core as fr
import numpy as np
from pydantic import BaseModel, Field


class QuadRotorConfig(BaseModel):
    """Quadrotor motor and aerodynamic configuration."""

    pwm_to_rpm_breakpoints: list[float] = Field(
        default=[
            1301.0,
            1347.0,
            1402.0,
            1459.0,
            1522.0,
            1591.0,
            1661.0,
            1702.0,
            1778.0,
            1932.0,
        ]
    )
    pwm_to_rpm_values: list[float] = Field(
        default=[
            2847.0,
            3689.0,
            4585.0,
            5400.0,
            6400.0,
            7000.0,
            7800.0,
            8222.0,
            9300.0,
            10700.0,
        ]
    )
    rpm_to_thrust_breakpoints: list[float] = Field(
        default=[
            2847.0,
            3689.0,
            4585.0,
            5400.0,
            6400.0,
            7000.0,
            7800.0,
            8222.0,
            9300.0,
            10700.0,
        ]
    )
    rpm_to_thrust_values: list[float] = Field(
        default=[
            0.6664,
            1.4308,
            2.3422,
            3.3418,
            4.9098,
            5.929,
            7.399,
            7.6244,
            10.976,
            13.72,
        ]
    )
    motor_time_constant: float = 0.02
    initial_rpm: float = 5271.2117152035735
    cmd_min: float = -1.0
    cmd_max: float = 1.0
    pwm_min: float = 1000.0
    pwm_max: float = 2000.0
    pwm_saturation_min: float = 0.0
    pwm_saturation_max: float = 2400.0
    thrust_saturation_max: float = 13.72
    arm_length: float = 0.205
    rpm_to_rads_gain: float = 0.104719755119660
    z_torque_coefficient: float = 1.779e-07
    motor_directions: list[float] = [1.0, 1.0, -1.0, -1.0]
    drag_coefficient: float = 0.073

    mass: float = 1.612868879
    inertia: list[list[float]] = Field(
        default=[
            [0.00937366, -0.00011772, 0.00007083],
            [-0.00011772, 0.01175506, -0.00011032],
            [0.00007083, -0.00011032, 0.01753355],
        ]
    )
    inertia_inv: list[list[float]] = Field(default_factory=list)

    def model_post_init(self, __context: object) -> None:
        if not self.inertia_inv:
            inertia_matrix = np.array(self.inertia, dtype=np.float64)
            self.inertia_inv = np.linalg.inv(inertia_matrix).tolist()


_DEFAULT_CONFIG = QuadRotorConfig()


@fr.block
def QuadRotorMotor(cfg: QuadRotorConfig = _DEFAULT_CONFIG):
    """First-order motor dynamics block.

    Ports:
        motor_cmds     (4,)  [-1,1] normalized command
        motor_rpms     (4,)  motor speed (RPM) — state
        motor_rpms_out (4,)  speed measurement — output (state-pass-through)
    """
    motor_cmds = fr.input(
        "motor_cmds", (4,), description="Normalized motor commands [-1,1]"
    )
    motor_rpms = fr.state("motor_rpms", (4,), description="Motor RPMs")

    # PWM mapping
    pwm = (motor_cmds - cfg.cmd_min) * (cfg.pwm_max - cfg.pwm_min) / (
        cfg.cmd_max - cfg.cmd_min
    ) + cfg.pwm_min
    pwm = fr.math.clip(pwm, cfg.pwm_saturation_min, cfg.pwm_saturation_max)

    # Lookup table: PWM -> target RPM (per-motor)
    pwm_interp = fr.resource.interpolator(
        "pwm_to_rpm",
        grid_points=[np.array(cfg.pwm_to_rpm_breakpoints)],
        values=np.array(cfg.pwm_to_rpm_values),
        method="linear",
    )
    t0 = pwm_interp(pwm[0])
    t1 = pwm_interp(pwm[1])
    t2 = pwm_interp(pwm[2])
    t3 = pwm_interp(pwm[3])
    target_rpms = fr.math.vector([t0, t1, t2, t3])

    drpm = (target_rpms - motor_rpms) / cfg.motor_time_constant

    fr.output(
        "motor_rpms_out",
        motor_rpms,
        dim=(4,),
        description="Motor RPMs (measured)",
    )
    fr.dynamics({motor_rpms: drpm})
    fr.constrain({motor_rpms: fr.math.max(motor_rpms, 0.0)})


@fr.block
def QuadRotorAerodynamics(cfg: QuadRotorConfig = _DEFAULT_CONFIG):
    """Quadrotor aerodynamic force/moment block.

    Ports:
        motor_rpms  (4,)  motor speed (RPM)
        vel_body    (3,)  body-frame velocity (m/s)
        force_body  (3,)  body-frame aerodynamic force (N)
        moment_body (3,)  body-frame aerodynamic moment (N·m)
    """
    motor_rpms = fr.input("motor_rpms", (4,), description="Motor RPMs")
    vel_body = fr.input("vel_body", (3,), description="Velocity in body frame (m/s)")

    # Lookup table: RPM -> thrust
    thrust_interp = fr.resource.interpolator(
        "rpm_to_thrust",
        grid_points=[np.array(cfg.rpm_to_thrust_breakpoints)],
        values=np.array(cfg.rpm_to_thrust_values),
        method="linear",
    )
    th0 = fr.math.clip(thrust_interp(motor_rpms[0]), 0.0, cfg.thrust_saturation_max)
    th1 = fr.math.clip(thrust_interp(motor_rpms[1]), 0.0, cfg.thrust_saturation_max)
    th2 = fr.math.clip(thrust_interp(motor_rpms[2]), 0.0, cfg.thrust_saturation_max)
    th3 = fr.math.clip(thrust_interp(motor_rpms[3]), 0.0, cfg.thrust_saturation_max)
    thrusts = fr.math.vector([th0, th1, th2, th3])

    total_thrust = fr.math.sum(thrusts)
    motor_forces = fr.math.vector([0.0, 0.0, -total_thrust])

    # Torque geometry (X-frame)
    r = cfg.arm_length
    s45 = float(np.sin(np.pi / 4.0))

    # Compute per-motor roll/pitch moment contributions and sum them.
    # Use fr.math.sum(fr.math.vector([...])) so all moment components
    # have uniform 0-d scalar shape, compatible with fr.math.vector below.
    roll_parts = fr.math.vector(
        [
            -s45 * r * th0,
            s45 * r * th1,
            s45 * r * th2,
            -s45 * r * th3,
        ]
    )
    pitch_parts = fr.math.vector(
        [
            s45 * r * th0,
            -s45 * r * th1,
            s45 * r * th2,
            -s45 * r * th3,
        ]
    )
    torque_parts = fr.math.vector(
        [
            motor_rpms[0]
            * cfg.rpm_to_rads_gain
            * cfg.z_torque_coefficient
            * cfg.motor_directions[0],
            motor_rpms[1]
            * cfg.rpm_to_rads_gain
            * cfg.z_torque_coefficient
            * cfg.motor_directions[1],
            motor_rpms[2]
            * cfg.rpm_to_rads_gain
            * cfg.z_torque_coefficient
            * cfg.motor_directions[2],
            motor_rpms[3]
            * cfg.rpm_to_rads_gain
            * cfg.z_torque_coefficient
            * cfg.motor_directions[3],
        ]
    )

    mb_x = fr.math.sum(roll_parts)
    mb_y = fr.math.sum(pitch_parts)
    total_torque_z = fr.math.sum(torque_parts)

    motor_moments = fr.math.vector([mb_x, mb_y, total_torque_z])

    # Quadratic body drag: -v * |v| * Cd * 0.5
    drag_force = -vel_body * fr.math.abs(vel_body) * cfg.drag_coefficient * 0.5

    fr.output(
        "force_body",
        drag_force + motor_forces,
        dim=(3,),
        description="Aerodynamic force in body frame (N)",
    )
    fr.output(
        "moment_body",
        motor_moments,
        dim=(3,),
        description="Aerodynamic moment in body frame (N·m)",
    )
