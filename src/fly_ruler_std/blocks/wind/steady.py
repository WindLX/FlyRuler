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

from fly_ruler_std.libs.rotation import Quaternion
from fly_ruler_std.libs.units import Length

from ..registry import register


class _WindShearConfig(BlockConfig):
    runway_altitude: float = Field(0.0, description="Runway altitude in meters")


@register(category="Wind")
class WindShear(Block[_WindShearConfig, Symbol]):
    """
    风切变模型 Block。
    实现基于 MIL-F-8785C 的风切变计算。
    """

    Config = _WindShearConfig

    def __init__(
        self,
        backend: Type[MathBackend[Symbol]],
        name: str = "wind_shear",
        *,
        parent: System,
        config: _WindShearConfig | None = None,
    ):
        super().__init__(
            backend, name=name, parent=parent, config=config or _WindShearConfig()
        )

    @classmethod
    def define(cls, config: _WindShearConfig) -> BlockDefinition:
        bd = (
            BlockDefinition()
            .declare_input(
                "altitude", dim=(1,), unit="m", desc="Altitude above ground level"
            )
            .declare_output(
                "shear_factor",
                dim=(1,),
                unit="dimensionless",
                desc="Wind shear factor",
                source="input",
            )
            .declare_param(
                "runway_altitude",
                dim=(1,),
                unit="m",
                desc="Runway altitude in meters ",
                default=[config.runway_altitude],
            )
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

        altitude = u.altitude
        altitude_ft = Length.m_to_ft(altitude)

        runway_altitude = p.runway_altitude
        self.runway_altitude_ft = Length.m_to_ft(runway_altitude)

        # Shear factor = ln(h/0.15) / ln(h/20) as per MIL-Spec: MIL-F-8785C
        ref_altitude_clamped = backend.clip(
            altitude_ft - self.runway_altitude_ft, 1, 1000
        )
        shear_factor = (
            1
            / 1.8
            * backend.log(ref_altitude_clamped * 1 / 0.15)
            / backend.log(backend.vector(20 / 0.15))
        )
        return SymbolGroup(shear_factor=shear_factor)


class _SteadyWindConfig(BlockConfig):
    enable_wind_shear: bool = Field(
        False, description="Enable wind shear effect based on altitude"
    )


@register(category="Wind")
class SteadyWind(Block[_SteadyWindConfig, Symbol]):
    """
    稳定风模型 Block。
    计算机体轴系下的稳定风速矢量。
    """

    Config = _SteadyWindConfig

    def __init__(
        self,
        backend: Type[MathBackend[Symbol]],
        name: str = "steady_wind",
        *,
        parent: System,
        config: _SteadyWindConfig,
    ):
        super().__init__(backend, name=name, parent=parent, config=config)

    @classmethod
    def define(cls, config: _SteadyWindConfig) -> BlockDefinition:
        bd = (
            BlockDefinition()
            .declare_input(
                "quat",
                dim=(4,),
                unit="dimensionless",
                desc="Quaternion (Body to NED)",
            )
            .declare_input(
                "wind_speed",
                dim=(1,),
                unit="m/s",
                desc="Wind speed at reference altitude",
            )
            .declare_input(
                "wind_direction",
                dim=(1,),
                unit="deg",
                desc="Wind direction at reference altitude",
            )
            .declare_output(
                "steady_wind",
                dim=(3,),
                unit="m/s",
                desc="Steady wind in body frame",
                source="input",
            )
        )

        if config.enable_wind_shear:
            bd = bd.declare_input(
                "wind_shear_factor",
                dim=(1,),
                desc="Wind shear factor for wind shear calculation",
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

        q_bn = u.quat  # Body to NED
        wind_speed = u.wind_speed
        wind_direction = u.wind_direction

        V_wind_ned = -wind_speed * backend.vector(
            [
                backend.cos(backend.radians(wind_direction)),
                backend.sin(backend.radians(wind_direction)),
                0.0,
            ]
        )

        wind_shear_factor = u.get("wind_shear_factor", backend.vector(1.0))
        V_wind_ned = V_wind_ned * wind_shear_factor

        q_nb = Quaternion.conjugate(backend, q_bn)

        V_wind_body = Quaternion.rotate_vector(backend, q_nb, V_wind_ned)

        steady_wind = V_wind_body  # in body axis

        return SymbolGroup(steady_wind=steady_wind)
