"""F-16 wind subsystem composed from standard FlyRuler wind blocks."""

import fly_ruler_core as fr
from fly_ruler_std.blocks.wind import (
    DrydenConfig,
    DrydenTurbulence,
    SteadyWind,
    SteadyWindConfig,
    WindShear,
    WindShearConfig,
)

from fr_f16.config import F16Config


@fr.block
def F16WindParameters(cfg: F16Config) -> None:
    """Expose runtime wind parameters with compile-time configured defaults."""

    speed = fr.param("wind_speed", (1,), default=[cfg.wind.wind_speed], unit="m/s")
    direction = fr.param(
        "wind_direction", (1,), default=[cfg.wind.wind_direction], unit="rad"
    )
    turbulence = fr.param("turbulence_level", (1,), default=[cfg.wind.turbulence_level])
    fr.output("speed", speed, dim=(1,), unit="m/s")
    fr.output("direction", direction, dim=(1,), unit="rad")
    fr.output("turbulence", turbulence, dim=(1,))


@fr.system
def F16Wind(cfg: F16Config) -> None:
    """Combine shear-corrected steady wind and gated Dryden turbulence.

    Dryden airspeed is based on body velocity magnitude, not wind-corrected TAS,
    so the wind subsystem cannot form an algebraic feedback loop through aero.
    """

    altitude = fr.input("altitude", (1,), unit="m")
    velocity = fr.input("velocity", (3,), unit="m/s")
    dcm = fr.input("dcm", (3, 3), description="Body-FRD to NED DCM")
    noise = fr.input("noise", (4,), description="Dryden white-noise inputs")

    params = F16WindParameters(cfg, name="params")
    shear = WindShear(
        WindShearConfig(runway_altitude=cfg.wind.runway_altitude, expose_params=False),
        name="shear",
    )
    steady = SteadyWind(SteadyWindConfig(enable_wind_shear=True), name="steady")
    dryden = DrydenTurbulence(
        DrydenConfig(
            wind_speed_low=cfg.wind.wind_speed_low,
            scale_length_high=cfg.wind.scale_length_high,
            wing_span=cfg.constants.b,
            expose_wind_speed_low=True,
            expose_scale_length_high=True,
            expose_wing_span=False,
            minimum_airspeed=0.1,
            minimum_scale_length=0.1,
        ),
        name="dryden",
    )

    airspeed = fr.math.vector([fr.math.smooth_norm(velocity, epsilon=1.0e-3)])
    turbulence_on = params.turbulence[0] > 1.0e-3
    dryden_noise = fr.math.if_else(turbulence_on, noise, fr.math.vector([0.0] * 4))

    altitude >> shear.altitude
    dcm >> steady.DCM
    params.speed >> steady.wind_speed
    params.direction >> steady.wind_direction
    shear.shear_factor >> steady.wind_shear_factor

    dryden_noise >> dryden.noise
    airspeed >> dryden.airspeed
    altitude >> dryden.altitude
    params.direction >> dryden.wind_direction
    params.turbulence >> dryden.turb_prob
    dcm >> dryden.DCM

    gust = fr.math.if_else(
        turbulence_on, dryden.gust_vel_body, fr.math.vector([0.0] * 3)
    )
    omega = fr.math.if_else(
        turbulence_on, dryden.gust_omega_body, fr.math.vector([0.0] * 3)
    )
    fr.export(
        uvw=steady.steady_wind + gust,
        omega=omega,
        steady=steady.steady_wind,
        gust=gust,
    )
