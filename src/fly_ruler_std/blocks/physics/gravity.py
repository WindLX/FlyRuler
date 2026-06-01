from typing import Type

from fly_ruler_core import (
    Block,
    BlockConfig,
    BlockDefinition,
    MathBackend,
    Symbol,
    SymbolGroup,
    System,
)
from pydantic import Field

from ..registry import register


class _ConstantGravityConfig(BlockConfig):
    g0: float = Field(9.80665, description="Gravity acceleration constant (m/s^2)")
    enable_external_mass: bool = Field(
        False, description="Whether mass is provided as external input"
    )
    mass: list[float] = Field(default=[1.0], description="Mass of the vehicle (kg)")


@register(category="Physics")
class ConstantGravity(Block[_ConstantGravityConfig, Symbol]):
    """
    低精度重力模型。
    假设重力加速度恒定，且始终垂直向下 (NED Frame)。
    适用于: 短距离、低高度的战术飞行仿真或控制律开发。

    Model:
        g_ned = [0, 0, g0 * mass]
    """

    Config = _ConstantGravityConfig

    def __init__(
        self,
        backend: Type[MathBackend[Symbol]],
        name: str = "gravity",
        *,
        parent: System,
        config: _ConstantGravityConfig | None = None,
    ):
        super().__init__(
            backend, name=name, parent=parent, config=config or _ConstantGravityConfig()
        )

    @classmethod
    def define(cls, config: _ConstantGravityConfig) -> BlockDefinition:
        bd = BlockDefinition()

        if config.enable_external_mass:
            bd.declare_input("mass", dim=(1,), unit="kg", desc="Mass of the vehicle")
            bd.declare_output(
                "g_ned",
                dim=(3,),
                unit="N",
                desc="Gravity force vector in NED frame",
                source="input",
            )
        else:
            bd.declare_output(
                "g_ned",
                dim=(3,),
                unit="N",
                desc="Gravity force vector in NED frame",
                source="state",
            )
            bd.declare_param(
                "mass",
                dim=(1,),
                unit="kg",
                desc="Mass of the vehicle",
                default=config.mass,
            )

        bd.declare_param("g0", dim=(1,), unit="m/s^2", default=[config.g0])
        return bd

    def _compute_gravity(self, mass: Symbol, g0_val: Symbol) -> Symbol:
        """Compute gravity force vector [0, 0, mass * g0]."""
        backend = self.backend
        g_vec = backend.concatenate(
            [backend.vector([0.0, 0.0]), backend.reshape(g0_val, (1,))],
            axis=0,
        )
        return mass * g_vec

    def compute_state_dep_outputs(
        self,
        t: Symbol,
        x: SymbolGroup,
        xd: SymbolGroup,
        p: SymbolGroup,
    ) -> SymbolGroup:
        g0_val = p.get("g0", self.backend.scalar(9.80665))
        mass_val = p.mass
        g_ned = self._compute_gravity(mass_val, g0_val)
        return SymbolGroup(g_ned=g_ned)

    def compute_input_dep_outputs(
        self,
        t: Symbol,
        x: SymbolGroup,
        xd: SymbolGroup,
        u: SymbolGroup,
        p: SymbolGroup,
    ) -> SymbolGroup:
        g0_val = p.get("g0", self.backend.scalar(9.80665))
        mass_val = u.mass
        g_ned = self._compute_gravity(mass_val, g0_val)
        return SymbolGroup(g_ned=g_ned)


class _WGS84GravityConfig(BlockConfig):
    enable_external_mass: bool = Field(
        False, description="Whether mass is provided as external input"
    )
    mass: list[float] = Field(default=[1.0], description="Mass of the vehicle (kg)")


@register(category="Physics")
class WGS84Gravity(Block[_WGS84GravityConfig, Symbol]):
    """
    高精度重力模型 (WGS84 Somigliana + Inverse Square Law)。
    考虑地球扁率导致的纬度重力差异，以及高度导致的重力衰减。
    适用于: 全球航行、高空/超高空飞行、弹道导弹仿真。

    Input:
        lla: [Latitude(deg), Longitude(deg), Altitude(m)]
        mass: (1,) when enable_external_mass=True

    Output:
        g_ned: [0, 0, mass * g_local] (N)
    """

    Config = _WGS84GravityConfig

    def __init__(
        self,
        backend: Type[MathBackend[Symbol]],
        name: str = "gravity",
        *,
        parent: System,
        config: _WGS84GravityConfig | None = None,
    ):
        super().__init__(
            backend,
            name=name,
            parent=parent,
            config=config or _WGS84GravityConfig(),
        )

    @classmethod
    def define(cls, config: _WGS84GravityConfig) -> BlockDefinition:
        bd = BlockDefinition()
        bd.declare_input("lla", dim=(3,), unit="deg,deg,m", desc="Geodetic position")

        if config.enable_external_mass:
            bd.declare_input("mass", dim=(1,), unit="kg", desc="Mass of the vehicle")

        bd.declare_output(
            "g_ned",
            dim=(3,),
            unit="N",
            desc="Gravity force vector in NED",
            source="input",
        )

        if not config.enable_external_mass:
            bd.declare_param(
                "mass",
                dim=(1,),
                unit="kg",
                desc="Mass of the vehicle",
                default=config.mass,
            )

        return bd

    def compute_input_dep_outputs(
        self,
        t: Symbol,
        x: SymbolGroup,
        xd: SymbolGroup,
        u: SymbolGroup,
        p: SymbolGroup,
    ) -> SymbolGroup:
        backend = self.backend

        # WGS84 Constants
        # Equatorial gravity (m/s^2)
        ge = 9.7803253359
        # Somigliana constant (k)
        k = 0.00193185265241
        # Eccentricity squared (e^2)
        e2 = 0.00669437999014
        # Equatorial Radius (m)
        Re = 6378137.0

        # Unpack inputs
        lla = u["lla"]
        lat_deg = lla[0]
        alt_m = lla[2]

        lat_rad = backend.radians(lat_deg)
        sin_lat = backend.sin(lat_rad)
        sin2_lat = sin_lat * sin_lat

        # 1. Somigliana Equation (计算椭球表面重力加速度)
        # g0 = ge * (1 + k * sin^2(lat)) / sqrt(1 - e^2 * sin^2(lat))
        term1 = 1.0 + k * sin2_lat
        term2 = backend.sqrt(1.0 - e2 * sin2_lat)
        g0 = ge * term1 / term2

        # 2. Altitude Correction (Free Air Correction / Inverse Square)
        # 简化版: g = g0 * (Re / (Re + h))^2
        # 这是对 g = GM / r^2 的直接应用，比线性近似 g0 - 3.086e-6*h 更适合高空
        ratio = Re / (Re + alt_m)
        g_h = g0 * (ratio * ratio)

        # 3. Output Vector [0, 0, mass * g]
        mass_val = u.mass if self.config.enable_external_mass else p.mass

        g_force = mass_val * backend.reshape(g_h, (1,))
        g_vec = backend.concatenate(
            [backend.vector([0.0, 0.0]), g_force],
            axis=0,
        )

        return SymbolGroup(g_ned=g_vec)
