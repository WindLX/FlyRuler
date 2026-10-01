"""Configuration for the FlyRuler eVTOL model.

The public model is SI-first: position in meters, velocity in m/s, attitude as
quaternion, forces in Newtons, and moments in Newton-meters.
"""

from __future__ import annotations

import numpy as np
from fly_ruler_std.libs.units import Angle, Force, Length, Speed
from pydantic import BaseModel, Field


class eVTOLPlantConstants(BaseModel):
    """eVTOL mass, geometry, and inertia constants in SI units."""

    mass: float = 20.97  # kg
    b: float = 2.930  # m
    s: float = 0.97402  # m^2
    c: float = 0.341  # m
    # Ixx = 4.1 kg*m^2, Iyy = 6.2 kg*m^2, Izz = 8.7 kg*m^2, Ixz = 0.1 kg*m^2
    inertia: list[list[float]] = Field(
        default_factory=lambda: [
            [4.1, 0.0, -0.1],
            [0.0, 6.2, 0.0],
            [-0.1, 0.0, 8.7],
        ]
    )
    inertia_inv: list[list[float]] = Field(default_factory=list)
    Cp: float = 2
    alpha0: float = Angle.deg_to_rad(15)
    M: float = 30
    # Engine
    tau_eng: float = 1 / 6
    D: list[float] = Field(
        default_factory=lambda: list(
            map(Length.in_to_m, [24.0, 24.0, 24.0, 24.0, 20.0])
        )
    )
    Tmax: list[float] = Field(
        default_factory=lambda: [
            9.466 * 9.8,
            9.466 * 9.8,
            9.466 * 9.8,
            9.466 * 9.8,
            11.501 * 9.8,
        ]
    )
    Tmin: list[float] = Field(default_factory=lambda: [0.0] * 5)
    CT: list[float] = Field(default_factory=lambda: [0.9] * 5)
    RPMMax: float | None = None

    def model_post_init(self, __context: object) -> None:
        if not self.inertia_inv:
            self.inertia_inv = np.linalg.inv(np.asarray(self.inertia)).tolist()


class eVTOLControlLimits(BaseModel):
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


class eVTOLInitialCondition(BaseModel):
    """Default SI initial condition converted from the common pyf16 case."""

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


class eVTOLConfig(BaseModel):
    """Top-level eVTOL model configuration."""

    constants: eVTOLPlantConstants = Field(default_factory=eVTOLPlantConstants)
    limits: eVTOLControlLimits = Field(default_factory=eVTOLControlLimits)
    initial: eVTOLInitialCondition = Field(default_factory=eVTOLInitialCondition)

    @classmethod
    def default(cls) -> "eVTOLConfig":
        return cls()
