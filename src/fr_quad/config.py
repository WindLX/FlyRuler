"""Validated configuration schema and TOML loader for :mod:`fr_quad`.

All physical quantities use SI units except explicitly named RPM/PWM values.
Coordinate-valued settings follow NED world axes and FRD body axes.  The TOML
file remains the human-editable source of truth; these Pydantic models provide
defaults for programmatic use and reject structurally invalid configurations.
"""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import rtoml
from fly_ruler_std.blocks.physics import (
    GroundContactConfig,
    GroundContactPointConfig,
)
from pydantic import BaseModel, Field, field_validator


def _default_ground_config() -> GroundContactConfig:
    """Build the symmetric four-skid configuration used by the quadrotor."""

    points = (
        ("front_right", [0.074, 0.093, 0.08]),
        ("rear_right", [-0.074, 0.093, 0.08]),
        ("front_left", [0.074, -0.093, 0.08]),
        ("rear_left", [-0.074, -0.093, 0.08]),
    )
    return GroundContactConfig(
        enabled=True,
        friction_velocity_scale=0.05,
        contacts=[
            GroundContactPointConfig(
                name=name,
                point_body=point,
                normal_stiffness=400.0,
                normal_damping=25.0,
                rolling_resistance_coefficient=0.8,
                lateral_friction_coefficient=0.8,
                max_normal_force=200.0,
            )
            for name, point in points
        ],
    )


class UncertaintyConfig(BaseModel):
    """Common bound for dimensionless runtime parameter perturbations.

    A perturbation ``delta`` scales a nominal value by ``1 + delta``.  The
    actual parameter ports are declared by the mass and aerodynamic blocks.
    """

    relative_limit: float = Field(default=0.5, gt=0.0, le=0.5)


class SensorNoiseConfig(BaseModel):
    """One-sigma scales for the externally supplied 19-channel noise vector.

    The model itself does not generate random values.  It receives standardized
    samples and computes ``measurement = truth + std * sample``.  Position and
    velocity are NED; Euler angles and gyro/specific force use FRD conventions.
    """

    position_std: list[float] = Field(default_factory=lambda: [0.05, 0.05, 0.10])
    velocity_std: list[float] = Field(default_factory=lambda: [0.02] * 3)
    euler_std: list[float] = Field(default_factory=lambda: [0.002] * 3)
    gyro_std: list[float] = Field(default_factory=lambda: [0.001] * 3)
    specific_force_std: list[float] = Field(default_factory=lambda: [0.02] * 3)
    rpm_std: list[float] = Field(default_factory=lambda: [5.0] * 4)

    @field_validator(
        "position_std",
        "velocity_std",
        "euler_std",
        "gyro_std",
        "specific_force_std",
    )
    @classmethod
    def validate_vector3_std(cls, value: list[float]) -> list[float]:
        if len(value) != 3 or any(
            not math.isfinite(item) or item < 0.0 for item in value
        ):
            raise ValueError(
                "sensor vector standard deviations must be 3 nonnegative values"
            )
        return value

    @field_validator("rpm_std")
    @classmethod
    def validate_rpm_std(cls, value: list[float]) -> list[float]:
        if len(value) != 4 or any(
            not math.isfinite(item) or item < 0.0 for item in value
        ):
            raise ValueError("rpm_std must contain 4 nonnegative values")
        return value

    def flat_std(self) -> list[float]:
        """Return standard deviations in the public sensor-vector order.

        Layout: position ``0:3``, velocity ``3:6``, Euler ``6:9``, gyro
        ``9:12``, specific force ``12:15`` and rotor RPM ``15:19``.
        """

        return [
            *self.position_std,
            *self.velocity_std,
            *self.euler_std,
            *self.gyro_std,
            *self.specific_force_std,
            *self.rpm_std,
        ]


class QuadRotorConfig(BaseModel):
    """Complete nominal vehicle, propulsion and environment configuration.

    Rotor-indexed arrays always use ``[front-right, rear-left, front-left,
    rear-right]``.  The model is an X-frame quadrotor in FRD axes.
    """

    # Static ESC/motor calibration.  Breakpoints are PWM-like microsecond
    # values and table values are mechanical revolutions per minute.
    pwm_to_rpm_breakpoints: list[float] = Field(
        default_factory=lambda: [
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
        default_factory=lambda: [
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
        default_factory=lambda: [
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
        default_factory=lambda: [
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
    # Symmetric first-order actuator dynamics and default state.
    motor_time_constant: float = 0.02  # s
    initial_rpm: float = 5271.2117152035735  # rpm = 552 rad/s
    # Normalized command interval and its affine nominal PWM interval.
    cmd_min: float = -1.0
    cmd_max: float = 1.0
    pwm_min: float = 1000.0
    pwm_max: float = 2000.0
    # Bounds are applied before PWM/RPM interpolation.  Values outside the
    # measured range intentionally permit extrapolation; the resulting target
    # RPM is then clamped nonnegative by the motor block.
    pwm_saturation_min: float = 0.0
    pwm_saturation_max: float = 2400.0
    # Nominal per-rotor thrust cap applied before runtime uncertainty scaling.
    thrust_saturation_max: float = 13.72  # N per rotor
    # Distance from center of mass to each rotor in the horizontal plane [m].
    arm_length: float = 0.205
    # Conversion from RPM to rad/s: 2*pi/60 [(rad/s)/rpm].
    rpm_to_rads_gain: float = 0.104719755119660
    # Q = direction*k_Q*omega^2; units N*m/(rad/s)^2.
    z_torque_coefficient: float = 1.779e-07
    # Sign of reaction torque acting on the airframe about body +Z.  These are
    # not actuator gains.  Motor order: FR, RL, FL, RR.
    motor_directions: list[float] = Field(
        default_factory=lambda: [1.0, 1.0, -1.0, -1.0]
    )
    # Effective axis-wise body-drag coefficient in F=-0.5*C*v*|v| [kg/m].
    drag_coefficient: float = 0.073
    # Velocity scale used only to regularize the derivative of quadratic drag.
    drag_speed_epsilon: float = Field(default=1.0e-3, gt=0.0)
    # Nominal rigid-body mass [kg] and FRD inertia about the center of mass
    # [kg*m^2].  Off-diagonal entries retain their algebraic matrix signs.
    mass: float = 1.612868879
    inertia: list[list[float]] = Field(
        default_factory=lambda: [
            [0.00937366, -0.00011772, 0.00007083],
            [-0.00011772, 0.01175506, -0.00011032],
            [0.00007083, -0.00011032, 0.01753355],
        ]
    )
    inertia_inv: list[list[float]] = Field(default_factory=list)
    ground: GroundContactConfig = Field(default_factory=_default_ground_config)
    uncertainty: UncertaintyConfig = Field(default_factory=lambda: UncertaintyConfig())
    sensor_noise: SensorNoiseConfig = Field(default_factory=lambda: SensorNoiseConfig())

    def model_post_init(self, __context: object) -> None:
        """Validate the inertia tensor and derive its inverse when omitted."""

        inertia = np.asarray(self.inertia, dtype=np.float64)
        if inertia.shape != (3, 3):
            raise ValueError("inertia must have shape (3, 3)")
        if not np.allclose(inertia, inertia.T):
            raise ValueError("inertia must be symmetric")
        if np.min(np.linalg.eigvalsh(inertia)) <= 0.0:
            raise ValueError("inertia must be positive definite")
        if not self.inertia_inv:
            self.inertia_inv = np.linalg.inv(inertia).tolist()


def load_config(path: str | Path) -> QuadRotorConfig:
    """Load and validate an fr_quad TOML file.

    The legacy flat nine-element inertia array is reshaped row-major into the
    FRD ``3x3`` tensor.  Optional ground, uncertainty and sensor sections use
    model defaults when absent; required vehicle/force-model keys fail loudly.
    """

    with open(path, "r", encoding="utf-8") as file:
        raw = rtoml.load(file.read())

    uav = raw["uav_model"]
    fm = raw["fm_model"]
    inertia = np.array(uav["inertia"], dtype=np.float64).reshape(3, 3)
    return QuadRotorConfig(
        pwm_to_rpm_breakpoints=fm["pwm_to_rpm_breakpoints"],
        pwm_to_rpm_values=fm["pwm_to_rpm_table"],
        rpm_to_thrust_breakpoints=fm["rpm_to_thrust_breakpoints"],
        rpm_to_thrust_values=fm["rpm_to_thrust_table"],
        motor_time_constant=fm["motor_time_constant"],
        initial_rpm=fm["initial_rpm"],
        cmd_min=fm["cmd_min"],
        cmd_max=fm["cmd_max"],
        pwm_min=fm["pwm_min"],
        pwm_max=fm["pwm_max"],
        pwm_saturation_min=fm["pwm_saturation_min"],
        pwm_saturation_max=fm["pwm_saturation_max"],
        thrust_saturation_max=fm["thrust_saturation_max"],
        arm_length=fm["arm_length"],
        rpm_to_rads_gain=fm["rpm_to_rads_gain"],
        z_torque_coefficient=fm["z_torque_coefficient"],
        motor_directions=fm["motor_directions"],
        drag_coefficient=fm["drag_coefficient"],
        mass=uav["mass"],
        inertia=inertia.tolist(),
        inertia_inv=np.linalg.inv(inertia).tolist(),
        ground=(
            GroundContactConfig.model_validate(raw["ground"])
            if "ground" in raw
            else _default_ground_config()
        ),
        uncertainty=UncertaintyConfig.model_validate(raw.get("uncertainty", {})),
        sensor_noise=SensorNoiseConfig.model_validate(raw.get("sensor_noise", {})),
    )
