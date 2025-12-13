from typing import Type

from fly_ruler.core import MathBackend, Mou, ConfiglessBlock, BlockDefinition
from fly_ruler.libs.rotation import Quaternion
from fly_ruler.libs.units import Length
from ..register import register


@register(category="Wind")
class WindShear(ConfiglessBlock[Mou]):

    def __init__(self, backend: Type[MathBackend[Mou]], name: str = "wind_shear"):
        super().__init__(backend, name, is_direct_feedthrough=True)

    @classmethod
    def define(cls, config) -> BlockDefinition:
        bd = (
            BlockDefinition()
            .declare_input(
                "altitude", shape=(1,), unit="m", desc="Altitude above ground level"
            )
            .declare_output(
                "shear_factor",
                shape=(1,),
                unit="dimensionless",
                desc="Wind shear factor",
            )
            .declare_param(
                "runway_altitude",
                shape=(1,),
                unit="m",
                desc="Runway altitude in meters ",
            )
        )
        return bd

    def compute_outputs(
        self,
        t: Mou,
        x: dict[str, Mou],
        xd: dict[str, Mou],
        u: dict[str, Mou],
        p: dict[str, Mou],
    ):
        backend = self.backend

        altitude = u["altitude"]
        altitude_ft = Length.m_to_ft(altitude)

        runway_altitude = p["runway_altitude"]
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
        return {"shear_factor": shear_factor}


@register(category="Wind")
class SteadyWind(ConfiglessBlock[Mou]):
    def __init__(self, backend: Type[MathBackend[Mou]], name: str = "steady_wind"):
        super().__init__(backend, name, is_direct_feedthrough=True)

    @classmethod
    def define(cls, config) -> BlockDefinition:
        bd = (
            BlockDefinition()
            .declare_input(
                "quat",
                shape=(4,),
                unit="dimensionless",
                desc="Quaternion (Body to NED)",
            )
            .declare_input(
                "wind_speed",
                shape=(1,),
                unit="m/s",
                desc="Wind speed at reference altitude",
            )
            .declare_input(
                "wind_direction",
                shape=(1,),
                unit="deg",
                desc="Wind direction at reference altitude",
            )
            .declare_output(
                "steady_wind", shape=(3,), unit="m/s", desc="Steady wind in body frame"
            )
        )
        return bd

    def compute_outputs(
        self,
        t: Mou,
        x: dict[str, Mou],
        xd: dict[str, Mou],
        u: dict[str, Mou],
        p: dict[str, Mou],
    ):
        backend = self.backend

        q_bn = u["quat"]  # Body to NED
        wind_speed = u["wind_speed"]
        wind_direction = u["wind_direction"]

        V_wind_ned = -wind_speed * backend.vector(
            [
                backend.cos(backend.radians(wind_direction)),
                backend.sin(backend.radians(wind_direction)),
                0.0,
            ]
        )

        q_nb = Quaternion.conjugate(backend, q_bn)

        V_wind_body = Quaternion.rotate_vector(backend, q_nb, V_wind_ned)

        steady_wind = V_wind_body  # in body axis

        return {"steady_wind": steady_wind}
