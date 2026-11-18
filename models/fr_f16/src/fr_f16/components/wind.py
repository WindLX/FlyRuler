"""由标准 FlyRuler 风块组合而成的 F-16 风子系统。"""

import fly_ruler_core as fr
from fly_ruler_std.blocks.wind import (
    DrydenConfig,
    DrydenTurbulence,
    SteadyWind,
    SteadyWindConfig,
    WindShear,
    WindShearConfig,
)
from fly_ruler_std.libs.units import Length
from pydantic import BaseModel, ConfigDict, Field

__all__ = ["F16WindConfig", "F16Wind", "F16WindParameters"]


class F16WindConfig(BaseModel):
    """稳态风、风切变与 Dryden 默认值。

    ``wind_direction`` 是从 NED 正北顺时针量取的弧度。运行时参数可以在不重新
    编译的情况下调整风速、风向和湍流强度。Dryden 成形滤波器使用局部配置中
    显式给出的翼展，并在此保留低/高空标定参数。

    Attributes:
        runway_altitude: NED 参考跑道高度 ``[m]``。
        wind_speed: 参考稳态风速 ``[m/s]``，非负。
        wind_direction: 平均风向 ``[rad]``，从正北顺时针。
        turbulence_level: Dryden 湍流强度，取值范围 0~7。
        wind_speed_low: Dryden 低空风速输入 ``[m/s]``，须为正。
        scale_length_high: Dryden 高空尺度长度 ``[m]``，须为正。
    """

    model_config = ConfigDict(frozen=True, extra="forbid", allow_inf_nan=False)
    """冻结风场配置并拒绝未知字段。"""
    wing_span: float = Field(default=Length.ft_to_m(30.0), gt=0.0)
    """Dryden 翼展尺度，m，由整机工厂显式注入。"""

    runway_altitude: float = 0.0  # NED reference runway altitude [m].
    wind_speed: float = Field(default=0.0, ge=0.0)  # Reference steady wind [m/s].
    wind_direction: float = 0.0  # Mean wind direction [rad].
    turbulence_level: float = Field(default=0.0, ge=0.0, le=7.0)
    wind_speed_low: float = Field(
        default=15.0, gt=0.0
    )  # Dryden low-altitude input [m/s].
    scale_length_high: float = Field(default=533.4, gt=0.0)  # High-altitude scale [m].


@fr.block(config=F16WindConfig)
def F16WindParameters(cfg: F16WindConfig) -> None:
    """暴露运行时风参数，默认值来自编译期配置。

    Args:
        cfg: F-16 配置，提供风速、风向和湍流强度的默认值。
    """

    speed = fr.param("wind_speed", (1,), default=[cfg.wind_speed], unit="m/s")
    direction = fr.param(
        "wind_direction", (1,), default=[cfg.wind_direction], unit="rad"
    )
    turbulence = fr.param("turbulence_level", (1,), default=[cfg.turbulence_level])
    fr.output("speed", speed, dim=(1,), unit="m/s")
    fr.output("direction", direction, dim=(1,), unit="rad")
    fr.output("turbulence", turbulence, dim=(1,))


@fr.system(config=F16WindConfig)
def F16Wind(cfg: F16WindConfig) -> None:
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
        WindShearConfig(runway_altitude=cfg.runway_altitude, expose_params=False),
    )
    steady = SteadyWind("steady", SteadyWindConfig(enable_wind_shear=True))
    dryden = DrydenTurbulence(
        "dryden",
        DrydenConfig(
            wind_speed_low=cfg.wind_speed_low,
            scale_length_high=cfg.scale_length_high,
            wing_span=cfg.wing_span,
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

    fr.effect("uvw", steady.steady_wind + gust, unit="m/s", description="FRD 合风速")
    fr.effect("omega", omega, unit="rad/s", description="FRD 阵风角速率")
    fr.effect("steady", steady.steady_wind, unit="m/s", description="FRD 稳态风")
    fr.effect("gust", gust, unit="m/s", description="FRD 阵风速度")
