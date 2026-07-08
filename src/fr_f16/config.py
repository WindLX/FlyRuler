"""Configuration for the FlyRuler F-16 model.

The public model is SI-first: position in meters, velocity in m/s, attitude as
quaternion, forces in Newtons, and moments in Newton-meters. The HIFI
aerodynamic tables are the original NASA/pyf16 tables, so table lookup inputs
are converted internally where required.
"""

from __future__ import annotations

from typing import Literal

import numpy as np
from fly_ruler_std.libs.units import Force, Inertia, Length, Mass, Moment, Speed
from pydantic import BaseModel, Field

F16AtmosphereModel = Literal["pyf16", "atmos76"]


class F16PlantConstants(BaseModel):
    """F-16 mass, geometry, and inertia constants in SI units."""

    mass: float = Mass.slug_to_kg(636.94)
    b: float = Length.ft_to_m(30.0)
    s: float = Length.ft_to_m(1.0) ** 2 * 300.0
    c_bar: float = Length.ft_to_m(11.32)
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
        if not self.inertia_inv:
            self.inertia_inv = np.linalg.inv(np.asarray(self.inertia)).tolist()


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


class F16Config(BaseModel):
    """Top-level F-16 model configuration."""

    constants: F16PlantConstants = Field(default_factory=F16PlantConstants)
    limits: F16ControlLimits = Field(default_factory=F16ControlLimits)
    initial: F16InitialCondition = Field(default_factory=F16InitialCondition)
    atmosphere: F16AtmosphereModel = Field(
        default="pyf16",
        description=(
            "Air-data model. 'pyf16' preserves the original F-16 reference "
            "atmosphere; 'atmos76' uses fly_ruler_std.libs.atmosphere.atmos76."
        ),
    )

    @classmethod
    def default(cls) -> "F16Config":
        return cls()
