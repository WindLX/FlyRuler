"""Validated configuration for the SI, NED/FRD FlyRuler F-16 model.

All public quantities use SI units. The HIFI tables retain their original
NASA/pyf16 axes and units; conversion happens only at the aerodynamic lookup
boundary. Runtime wind, sensor-noise and uncertainty inputs are deterministic:
the caller supplies standardized samples or relative perturbations explicitly.
"""

from __future__ import annotations

from typing import Literal

import numpy as np
from fly_ruler_std.blocks.physics import (
    GroundContactConfig,
    GroundContactPointConfig,
)
from fly_ruler_std.libs.units import (
    Force,
    Inertia,
    Length,
    Mass,
    Moment,
    Pressure,
    Speed,
)
from pydantic import BaseModel, Field, field_validator

F16AtmosphereModel = Literal["pyf16", "atmos76"]


class F16PlantConstants(BaseModel):
    """Nominal rigid-body and aerodynamic-reference constants in SI units.

    The inertia tensor is expressed about the center of mass in FRD axes. Its
    off-diagonal entries keep their algebraic matrix signs rather than storing
    unsigned products of inertia.
    """

    mass: float = Field(default=Mass.slug_to_kg(636.94), gt=0.0)  # kg
    b: float = Field(default=Length.ft_to_m(30.0), gt=0.0)  # Wing span [m].
    s: float = Field(default=Length.ft_to_m(1.0) ** 2 * 300.0, gt=0.0)  # Area [m^2].
    c_bar: float = Field(default=Length.ft_to_m(11.32), gt=0.0)  # Mean chord [m].
    x_cg_r: float = 0.35
    x_cg: float = 0.30
    h_eng: float = Moment.lbf_ft_to_nm(0.0)
    inertia: list[list[float]] = Field(
        default_factory=lambda: [
            [Inertia.slug_ft2_to_kg_m2(9496.0), 0.0, -Inertia.slug_ft2_to_kg_m2(982.0)],
            [0.0, Inertia.slug_ft2_to_kg_m2(55814.0), 0.0],
            [
                -Inertia.slug_ft2_to_kg_m2(982.0),
                0.0,
                Inertia.slug_ft2_to_kg_m2(63100.0),
            ],
        ]
    )
    inertia_inv: list[list[float]] = Field(default_factory=list)

    def model_post_init(self, __context: object) -> None:
        """Validate the FRD inertia tensor and derive its inverse when omitted."""

        inertia = np.asarray(self.inertia, dtype=np.float64)
        if inertia.shape != (3, 3):
            raise ValueError("inertia must have shape (3, 3)")
        if not np.all(np.isfinite(inertia)):
            raise ValueError("inertia must contain finite values")
        if not np.allclose(inertia, inertia.T):
            raise ValueError("inertia must be symmetric")
        if np.min(np.linalg.eigvalsh(inertia)) <= 0.0:
            raise ValueError("inertia must be positive definite")
        if not self.inertia_inv:
            self.inertia_inv = np.linalg.inv(inertia).tolist()


class F16ControlLimits(BaseModel):
    """Control limits in SI units: [thrust_N, ele_rad, ail_rad, rud_rad]."""

    thrust_cmd_limit_top: float = Force.lbf_to_n(19000.0)
    thrust_cmd_limit_bottom: float = Force.lbf_to_n(1000.0)
    thrust_rate_limit: float = Force.lbf_to_n(10000.0)
    ele_cmd_limit_top: float = np.deg2rad(25.0)
    ele_cmd_limit_bottom: float = np.deg2rad(-25.0)
    ele_rate_limit: float = np.deg2rad(60.0)
    ail_cmd_limit_top: float = np.deg2rad(21.5)
    ail_cmd_limit_bottom: float = np.deg2rad(-21.5)
    ail_rate_limit: float = np.deg2rad(80.0)
    rud_cmd_limit_top: float = np.deg2rad(30.0)
    rud_cmd_limit_bottom: float = np.deg2rad(-30.0)
    rud_rate_limit: float = np.deg2rad(120.0)
    alpha_limit_top: float = np.deg2rad(45.0)
    alpha_limit_bottom: float = np.deg2rad(-20.0)
    beta_limit_top: float = np.deg2rad(30.0)
    beta_limit_bottom: float = np.deg2rad(-30.0)

    @property
    def lower(self) -> list[float]:
        return [
            self.thrust_cmd_limit_bottom,
            self.ele_cmd_limit_bottom,
            self.ail_cmd_limit_bottom,
            self.rud_cmd_limit_bottom,
        ]

    @property
    def upper(self) -> list[float]:
        return [
            self.thrust_cmd_limit_top,
            self.ele_cmd_limit_top,
            self.ail_cmd_limit_top,
            self.rud_cmd_limit_top,
        ]

    @property
    def rates(self) -> list[float]:
        return [
            self.thrust_rate_limit,
            self.ele_rate_limit,
            self.ail_rate_limit,
            self.rud_rate_limit,
        ]

    @property
    def gains(self) -> list[float]:
        return [1.0, 20.2, 20.2, 20.2]


class F16InitialCondition(BaseModel):
    """Default SI initial condition converted from the common pyf16 case.

    ``pos_ned`` and ``vel_body`` use NED and FRD respectively. Euler angles are
    only a human-editable initialization form; the compiled state stores the
    scalar-first body-to-NED quaternion returned by :attr:`quat`.
    """

    pos_ned: list[float] = Field(
        default_factory=lambda: [0.0, 0.0, -Length.ft_to_m(10000.0)]
    )
    vel_body: list[float] = Field(
        default_factory=lambda: [Speed.fps_to_mps(500.0), 0.0, 0.0]
    )
    euler: list[float] = Field(default_factory=lambda: [0.0, 0.0, 0.0])
    omega_body: list[float] = Field(default_factory=lambda: [0.0, 0.0, 0.0])
    control: list[float] = Field(
        default_factory=lambda: [Force.lbf_to_n(1000.0), 0.0, 0.0, 0.0]
    )

    @property
    def quat(self) -> list[float]:
        phi, theta, psi = self.euler
        cp, sp = np.cos(phi * 0.5), np.sin(phi * 0.5)
        ct, st = np.cos(theta * 0.5), np.sin(theta * 0.5)
        cy, sy = np.cos(psi * 0.5), np.sin(psi * 0.5)
        return [
            float(cp * ct * cy + sp * st * sy),
            float(sp * ct * cy - cp * st * sy),
            float(cp * st * cy + sp * ct * sy),
            float(cp * ct * sy - sp * st * cy),
        ]


class F16WindConfig(BaseModel):
    """Steady-wind, wind-shear and Dryden defaults.

    ``wind_direction`` is radians clockwise from NED North. Runtime parameters
    expose wind speed, direction and turbulence level without recompilation.
    The Dryden shaping filter uses the configured wing span from plant
    constants and keeps its low/high-altitude calibration here.
    """

    runway_altitude: float = 0.0  # NED reference runway altitude [m].
    wind_speed: float = Field(default=0.0, ge=0.0)  # Reference steady wind [m/s].
    wind_direction: float = 0.0  # Mean wind direction [rad].
    turbulence_level: float = Field(default=0.0, ge=0.0, le=7.0)
    wind_speed_low: float = Field(
        default=15.0, gt=0.0
    )  # Dryden low-altitude input [m/s].
    scale_length_high: float = Field(default=533.4, gt=0.0)  # High-altitude scale [m].


class F16UncertaintyConfig(BaseModel):
    """Common bound for runtime dimensionless relative perturbations.

    Every uncertainty ``delta`` scales a nominal quantity by ``1 + delta``.
    The compiled model clips inputs symmetrically to ``relative_limit``.
    """

    relative_limit: float = Field(default=0.5, gt=0.0, le=0.5)


class F16SensorNoiseConfig(BaseModel):
    """One-sigma scales for the fixed 23-channel sensor vector.

    The model computes ``measurement = truth + std * sample`` and never draws
    random numbers internally. Position/velocity use NED; Euler, gyro and
    specific force follow FRD conventions. Control order is thrust, elevator,
    aileron and rudder, with mixed units ``[N, rad, rad, rad]``.
    """

    position_std: list[float] = Field(default_factory=lambda: [0.05, 0.05, 0.10])
    velocity_std: list[float] = Field(default_factory=lambda: [0.02] * 3)
    euler_std: list[float] = Field(default_factory=lambda: [0.002] * 3)
    gyro_std: list[float] = Field(default_factory=lambda: [0.001] * 3)
    specific_force_std: list[float] = Field(default_factory=lambda: [0.02] * 3)
    alpha_std: float = Field(default=float(np.deg2rad(0.125)), ge=0.0)
    beta_std: float = Field(default=float(np.deg2rad(0.125)), ge=0.0)
    tas_std: float = Field(default=0.5, ge=0.0)
    qbar_std: float = Field(default=Pressure.psi_to_pa(0.00028), ge=0.0)
    control_std: list[float] = Field(
        default_factory=lambda: [0.0, *([float(np.deg2rad(0.01))] * 3)]
    )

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
            not np.isfinite(item) or item < 0.0 for item in value
        ):
            raise ValueError(
                "sensor vector standard deviations must contain 3 finite, "
                "nonnegative values"
            )
        return value

    @field_validator("control_std")
    @classmethod
    def validate_control_std(cls, value: list[float]) -> list[float]:
        if len(value) != 4 or any(
            not np.isfinite(item) or item < 0.0 for item in value
        ):
            raise ValueError("control_std must contain 4 nonnegative finite values")
        return value

    def flat_std(self) -> list[float]:
        """Return scales in the public 23-channel ``clean_y/y`` order."""

        return [
            *self.position_std,
            *self.velocity_std,
            *self.euler_std,
            *self.gyro_std,
            *self.specific_force_std,
            self.alpha_std,
            self.beta_std,
            self.tas_std,
            self.qbar_std,
            *self.control_std,
        ]


class F16Config(BaseModel):
    """Top-level configuration grouped by physical subsystem."""

    constants: F16PlantConstants = Field(default_factory=F16PlantConstants)
    limits: F16ControlLimits = Field(default_factory=F16ControlLimits)
    initial: F16InitialCondition = Field(default_factory=F16InitialCondition)
    wind: F16WindConfig = Field(default_factory=F16WindConfig)
    ground: GroundContactConfig = Field(
        default_factory=lambda: _build_ground_config(F16PlantConstants())
    )
    uncertainty: F16UncertaintyConfig = Field(default_factory=F16UncertaintyConfig)
    sensor_noise: F16SensorNoiseConfig = Field(default_factory=F16SensorNoiseConfig)
    atmosphere: F16AtmosphereModel = Field(
        default="pyf16",
        description=(
            "Air-data model. 'pyf16' preserves the original F-16 reference "
            "atmosphere; 'atmos76' uses fly_ruler_std.libs.atmosphere.atmos76."
        ),
    )

    @classmethod
    def default(cls, *, enable_ground: bool = False) -> "F16Config":
        cfg = cls()
        cfg.ground.enabled = enable_ground
        return cfg


def _build_ground_config(
    constants: F16PlantConstants,
) -> GroundContactConfig:
    """Convert the public JSBSim F-16A wheel and strut data to FRD/SI."""

    inch_to_m = Length.ft_to_m(1.0) / 12.0
    source_cg = np.array([-193.0, 0.0, -5.1])
    source_points = np.array(
        [
            [-299.6, 0.0, -72.0],
            [-158.6, -48.0, -71.6],
            [-158.6, 48.0, -71.6],
        ]
    )
    points_body = source_points - source_cg
    points_body[:, 0] *= -1.0
    points_body[:, 2] *= -1.0
    points_body *= inch_to_m
    force_per_length = Force.lbf_to_n(1.0) / Length.ft_to_m(1.0)
    stiffness = np.array([17_250.0, 37_500.0, 37_500.0]) * force_per_length
    damping = np.array([4_250.0, 7_500.0, 7_500.0]) * force_per_length
    weight = constants.mass * 9.80665
    support_matrix = np.vstack([np.ones(3), points_body[:, 0], points_body[:, 1]])
    static_loads = np.linalg.solve(support_matrix, np.array([weight, 0.0, 0.0]))
    names = ("nose", "main_left", "main_right")
    return GroundContactConfig(
        contacts=[
            GroundContactPointConfig(
                name=name,
                point_body=point.tolist(),
                normal_stiffness=float(wheel_stiffness),
                normal_damping=float(wheel_damping),
                rolling_resistance_coefficient=0.02,
                lateral_friction_coefficient=0.5,
                max_normal_force=float(10.0 * static_load),
            )
            for name, point, wheel_stiffness, wheel_damping, static_load in zip(
                names, points_body, stiffness, damping, static_loads, strict=True
            )
        ]
    )
