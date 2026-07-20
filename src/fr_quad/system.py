"""Top-level wiring for the FlyRuler six-degree-of-freedom quadrotor.

World quantities use NED axes and body quantities use FRD axes.  The quaternion
state is scalar-first ``[w, x, y, z]`` and represents body attitude relative to
NED.  Rigid-body equations and SO(3) integration are delegated to the standard
FlyRuler ``RigidBody6DOFQuaternion`` block; this module only assembles the
physical subsystems.
"""

from __future__ import annotations

from typing import cast

import fly_ruler_core as fr
import numpy as np
from fly_ruler_std.blocks.physics import (
    ConstantGravity,
    ConstantGravityConfig,
    GroundContact,
    RigidBody6DOFConfig,
    RigidBody6DOFQuaternion,
    solve_static_ground_pose,
)

from fr_quad.blocks import (
    ExternalWind,
    MassProperties,
    QuadRotorAerodynamics,
    QuadRotorMotor,
    QuadSensor,
)
from fr_quad.config import QuadRotorConfig

_DEFAULT_CONFIG = QuadRotorConfig()


@fr.system
def QuadSystem(cfg: QuadRotorConfig = _DEFAULT_CONFIG) -> None:
    """Assemble the complete plant and export truth/measurement signals.

    Signal flow is::

        motor command -> motor lag -> RPM -> propeller force/moment --+
        NED wind -> FRD relative airspeed -> body drag ---------------+-> rigid body
        gravity + four-point ground contact --------------------------+
        rigid-body truth + specific force + RPM -> sensor vector

    ``motor_cmds`` uses the fixed rotor order ``FR, RL, FL, RR``.  Sensor noise
    is an explicit standardized input so deterministic, stochastic and HITL
    callers can share exactly the same plant model.
    """

    motor_cmds = fr.input(
        "motor_cmds", (4,), description="Normalized motor commands [-1, 1]"
    )
    wind_ned = fr.input(
        "wind_ned", (3,), unit="m/s", description="Externally supplied NED wind"
    )
    sensor_noise = fr.input(
        "sensor_noise",
        (19,),
        description="Standardized noise for the fixed 19-channel sensor layout",
    )

    # Instantiate each physical subsystem once.  Runtime uncertainty lives in
    # block parameters; nominal configuration remains compile-time data.
    mass = MassProperties(cfg, name="mass")
    rb = RigidBody6DOFQuaternion(
        name="rb",
        cfg=RigidBody6DOFConfig(
            enable_external_mass=True,
            enable_geodetic_output=False,
        ),
    )
    rotor = QuadRotorMotor(cfg, name="rotor")
    aero = QuadRotorAerodynamics(cfg, name="aero")
    gravity = ConstantGravity(
        ConstantGravityConfig(
            g0=9.80665,
            enable_external_mass=True,
            mass=[cfg.mass],
        ),
        name="gravity",
    )
    wind = ExternalWind(name="wind")
    ground = cast(fr.SubsystemHandle, GroundContact(cfg.ground, name="ground"))
    sensor = QuadSensor(cfg.sensor_noise, name="sensor")

    # Propulsion chain: normalized command -> dynamic RPM -> static aero loads.
    motor_cmds >> rotor.motor_cmds
    rotor.motor_rpms_out >> aero.motor_rpms

    # ``DCM`` maps FRD vectors to NED.  Its transpose maps NED wind into FRD,
    # where subtracting it from vehicle velocity produces air-relative speed.
    wind_ned >> wind.wind_ned
    rb.DCM >> wind.dcm
    air_velocity_body = rb.vel_body_out - wind.wind_body
    air_velocity_body >> aero.vel_air_body

    # Mass properties feed every consumer from one runtime-adjustable source.
    mass.mass >> rb.mass
    mass.inertia >> rb.inertia
    mass.inertia_inv >> rb.inertia_inv
    mass.mass >> gravity.mass

    # Contact-point kinematics require pose, translational velocity and angular
    # velocity.  The ground block returns loads already expressed in FRD.
    rb.pos_ned_out >> ground.position
    rb.vel_body_out >> ground.velocity_body
    rb.DCM >> ground.dcm
    rb.omega_body_out >> ground.omega_body

    # The rigid body accepts all loads in FRD.  ConstantGravity outputs a NED
    # gravitational force, so rotate it before summing with aero/contact loads.
    gravity_body = rb.DCM.T @ gravity.g_ned
    total_force_body = aero.force_body + ground.force_body + gravity_body
    total_moment_body = aero.moment_body + ground.moment_body
    total_force_body >> rb.force_body
    total_moment_body >> rb.moment_body

    # Accelerometers measure proper/specific force and therefore exclude the
    # gravitational term.  Contact force is included because it is a real
    # support force sensed by an IMU resting on the ground.
    specific_force_body = (aero.force_body + ground.force_body) / mass.mass
    rb.pos_ned_out >> sensor.position
    rb.velocity_ned >> sensor.velocity
    rb.euler_angles >> sensor.euler
    rb.omega_body_out >> sensor.gyro
    specific_force_body >> sensor.specific_force
    rotor.motor_rpms_out >> sensor.rpm
    sensor_noise >> sensor.noise

    fr.export(
        pos_ned=rb.pos_ned_out,
        vel_body=rb.vel_body_out,
        vel_ned=rb.velocity_ned,
        quat=rb.quat_out,
        omega_body=rb.omega_body_out,
        euler=rb.euler_angles,
        rpm=rotor.motor_rpms_out,
        specific_force_body=specific_force_body,
        mass=mass.mass,
        inertia=mass.inertia,
        wind_body=wind.wind_body,
        air_velocity_body=air_velocity_body,
        ground_force_body=ground.force_body,
        ground_moment_body=ground.moment_body,
        ground_penetrations=ground.penetrations,
        ground_normal_forces=ground.normal_forces,
        ground_longitudinal_forces=ground.longitudinal_forces,
        ground_lateral_forces=ground.lateral_forces,
        ground_contact_count=ground.contact_count,
        clean_y=sensor.clean_y,
        y=sensor.measurement,
    )


def build_initial_state(
    model: fr.CompiledModel,
    cfg: QuadRotorConfig = _DEFAULT_CONFIG,
    *,
    altitude_agl_m: float = 0.0,
    motor_rpm: float | None = None,
) -> np.ndarray:
    """Build a level, stationary state at the requested ground clearance.

    Args:
        model: Compiled ``QuadSystem`` whose full variable paths are used.
        cfg: Configuration used to compile ``model``.
        altitude_agl_m: Clearance between the lowest configured contact point
            and the ground plane.  Zero places the points at their static
            spring preload, not at center-of-mass altitude zero.
        motor_rpm: Optional common initial rotor speed.  ``None`` selects the
            configured nominal hover-like RPM; zero is useful for drop tests.

    With contact enabled at zero clearance, the center of mass is shifted down
    by the static spring penetration ``mg/(N*k)`` so four contacts balance
    nominal weight only when ``motor_rpm=0``.  A nonzero initial rotor state
    adds lift and is therefore not a ground equilibrium.  The returned
    quaternion is scalar-first identity.
    """

    if altitude_agl_m < 0.0:
        raise ValueError("altitude_agl_m must be nonnegative")
    if cfg.ground.enabled:
        position_down, roll, pitch = solve_static_ground_pose(
            cfg.ground, cfg.mass * 9.80665
        )
        position_down -= altitude_agl_m
    else:
        position_down = -altitude_agl_m
        roll = 0.0
        pitch = 0.0
    roll_half = 0.5 * roll
    pitch_half = 0.5 * pitch
    quat = np.array(
        [
            np.cos(roll_half) * np.cos(pitch_half),
            np.sin(roll_half) * np.cos(pitch_half),
            np.cos(roll_half) * np.sin(pitch_half),
            -np.sin(roll_half) * np.sin(pitch_half),
        ]
    )
    initial_rpm = cfg.initial_rpm if motor_rpm is None else motor_rpm
    return np.asarray(
        model.x.build(
            {
                "Root.rb::pos_ned": np.array([0.0, 0.0, position_down]),
                "Root.rb::vel_body": np.zeros(3),
                "Root.rb::quat": quat,
                "Root.rb::omega_body": np.zeros(3),
                "Root.rotor::motor_rpms": np.full(4, initial_rpm, dtype=np.float64),
            }
        ),
        dtype=np.float64,
    )
