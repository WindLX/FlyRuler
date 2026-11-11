"""由标准 FlyRuler 风块组合而成的 F-16 风子系统。"""

from fly_ruler_core import api as fr
from fly_ruler_std.blocks.wind import (
    DrydenConfig,
    DrydenTurbulence,
    SteadyWind,
    SteadyWindConfig,
    WindShear,
    WindShearConfig,
)

from fr_f16.config import F16Config


@fr.block(config=F16Config)
def F16WindParameters(cfg: F16Config) -> None:
    """暴露运行时风参数，默认值来自编译期配置。

    Args:
        cfg: F-16 配置，提供风速、风向和湍流强度的默认值。
    """

    speed = fr.param("wind_speed", (1,), default=[cfg.wind.wind_speed], unit="m/s")
    direction = fr.param(
        "wind_direction", (1,), default=[cfg.wind.wind_direction], unit="rad"
    )
    turbulence = fr.param("turbulence_level", (1,), default=[cfg.wind.turbulence_level])
    fr.output("speed", speed, dim=(1,), unit="m/s")
    fr.output("direction", direction, dim=(1,), unit="rad")
    fr.output("turbulence", turbulence, dim=(1,))


@fr.system(config=F16Config)
def F16Wind(cfg: F16Config) -> None:
    """组合剪切修正后的稳态风与带门控的 Dryden 湍流。

    Dryden 的空速取机体系速度模长而非风修正后的 TAS，因此风子系统不会通过
    气动通道形成代数反馈环。

    Args:
        cfg: F-16 配置，提供风场与 Dryden 参数。
    """

    altitude = fr.input("altitude", (1,), unit="m")
    velocity = fr.input("velocity", (3,), unit="m/s")
    dcm = fr.input("dcm", (3, 3), description="Body-FRD to NED DCM")
    noise = fr.input("noise", (4,), description="Dryden white-noise inputs")

    params = F16WindParameters("params", cfg)
    shear = WindShear(
        "shear",
        WindShearConfig(runway_altitude=cfg.wind.runway_altitude, expose_params=False),
    )
    steady = SteadyWind("steady", SteadyWindConfig(enable_wind_shear=True))
    dryden = DrydenTurbulence(
        "dryden",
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
