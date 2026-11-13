"""基于 MIL-F-8785C 的 Dryden 大气湍流 Block。"""

import numpy as np
from fly_ruler_core import api as fr
from fly_ruler_core.api.types import Signal
from pydantic import BaseModel, Field, field_validator

from fly_ruler_std.libs.units import Length, Speed


def _smooth_floor(value: Signal, lower: float) -> Signal:
    """以平滑正部函数约束滤波尺度下限，避免长度或速度接近零时的奇异系数。"""
    return lower + fr.math.smooth_positive(value - lower, epsilon=lower * 1.0e-3)


class DrydenConfig(BaseModel):
    """Dryden 湍流模型的编译期配置。"""

    wind_speed_low: float | None = Field(
        default=None, description="Low altitude wind speed (m/s)"
    )
    """低空风速，单位 m/s，为 `None` 时取 15.0。"""
    scale_length_high: float | None = Field(
        default=None, description="High altitude scale length (m)"
    )
    """高空尺度长度，单位 m，为 `None` 时取 533.4。"""
    wing_span: float | None = Field(default=None, description="Wing span (m)")
    """翼展，单位 m，为 `None` 时取 10.0。"""
    expose_wind_speed_low: bool = Field(
        default=True,
        description="Declare low-altitude wind speed as a runtime parameter",
    )
    """是否把低空风速声明为运行时参数。"""
    expose_scale_length_high: bool = Field(
        default=True,
        description="Declare high-altitude scale length as a runtime parameter",
    )
    """是否把高空尺度长度声明为运行时参数。"""
    expose_wing_span: bool = Field(
        default=True, description="Declare wing span as a runtime parameter"
    )
    """是否把翼展声明为运行时参数。"""
    minimum_airspeed: float = Field(
        default=0.1, gt=0.0, description="Regularization floor for airspeed (m/s)"
    )
    """空速正则化下限，必须为正数，单位 m/s，默认 0.1。"""
    minimum_scale_length: float = Field(
        default=0.1, gt=0.0, description="Regularization floor for scale lengths (m)"
    )
    """尺度长度正则化下限，必须为正数，单位 m，默认 0.1。"""

    @field_validator("wind_speed_low", "scale_length_high", "wing_span")
    @classmethod
    def _validate_optional_positive(cls, value: float | None) -> float | None:
        """校验可选尺寸参数为有限正数。

        Args:
            value: 待校验的尺寸参数，`None` 表示未设置。

        Returns:
            float | None: 校验通过后原样返回的取值。

        Raises:
            ValueError: 取值非有限或非正时抛出。
        """
        if value is not None and (not np.isfinite(value) or value <= 0.0):
            raise ValueError(
                "Dryden dimensional parameters must be positive and finite"
            )
        return value


_DEFAULT_DRYDEN = DrydenConfig()


# 预计算的 sigma/rms 插值表 (MIL-F-8785C)
_H_VEC = np.array([0.5, 1.75, 3.75, 7.5, 15, 25, 35, 45, 55, 65, 75, 80]) * 1000  # feet
_SIGMA_VEC = np.array(
    [
        [0] * 12,
        [3.2, 2.2, 1.5, 0, 0, 0, 0, 0, 0, 0, 0, 0],
        [4.2, 3.6, 3.3, 1.6, 0, 0, 0, 0, 0, 0, 0, 0],
        [6.6, 6.9, 7.4, 6.7, 4.6, 2.7, 0.4, 0, 0, 0, 0, 0],
        [8.6, 9.6, 10.6, 10.1, 8.0, 6.6, 5.0, 4.2, 2.7, 0, 0, 0],
        [11.8, 13.0, 16.0, 15.1, 11.6, 9.7, 8.1, 8.2, 7.9, 4.9, 3.2, 2.1],
        [15.6, 17.6, 23.0, 23.6, 22.1, 20.0, 16.0, 15.1, 12.1, 7.9, 6.2, 5.1],
        [18.7, 21.5, 28.4, 30.2, 30.7, 31.0, 25.2, 23.1, 17.5, 10.7, 8.4, 7.2],
    ]
).T
_TURB_PROB_VEC = np.array([0, 1, 2, 3, 4, 5, 6, 7])

_MAX_HEIGHT_LOW = 1000.0  # feet
"""低空模型的适用高度上限，单位英尺。"""
_MIN_HEIGHT_HIGH = 2000.0  # feet
"""高空模型的适用高度下限，单位英尺。"""


@fr.block(config=DrydenConfig)
def DrydenTurbulence(cfg: DrydenConfig = _DEFAULT_DRYDEN) -> None:
    """构造低空与高空混合的 Dryden 湍流 Block。

    Args:
        cfg: 湍流配置，给出低空风速、高空尺度长度、翼展与正则化下限。

    Note:
        输入为带限白噪声 `noise`、真空速 `airspeed`、海拔 `altitude`、
        风向 `wind_direction`、湍流强度 `turb_prob` 与体到 NED 的
        `DCM`。状态 `u_gw`、`v_gw`、`w_gw`、`p_gw`、`q_gw`、`r_gw`
        为成形滤波器状态。低空按高度计算尺度长度与强度，高空经
        `sigma_interp` 插值表取值，两者在 1000 至 2000 ft 之间按混合
        因子加权。输出 `gust_vel_body` 与 `gust_omega_body` 为机体系
        阵风速度与角速度，单位 m/s 与 rad/s。
    """
    # Inputs
    noise = fr.input(
        "noise",
        (4,),
        unit="dimensionless",
        description="Band-limited white noise [nu, nv, nw, np]",
    )
    airspeed = fr.input("airspeed", (1,), unit="m/s", description="True airspeed")
    altitude = fr.input("altitude", (1,), unit="m", description="Altitude")
    wind_dir = fr.input(
        "wind_direction", (1,), unit="rad", description="Wind direction"
    )
    turb_prob = fr.input(
        "turb_prob",
        (1,),
        unit="dimensionless",
        description="Turbulence probability/intensity",
    )
    DCM = fr.input(
        "DCM", (3, 3), unit="dimensionless", description="Body-FRD to NED DCM"
    )

    # States
    u_gw = fr.state("u_gw", (1,), description="State for u-gust")
    v_gw = fr.state("v_gw", (2,), description="State for v-gust")
    w_gw = fr.state("w_gw", (2,), description="State for w-gust")
    p_gw = fr.state("p_gw", (1,), description="State for p-gust")
    q_gw = fr.state("q_gw", (1,), description="State for q-gust")
    r_gw = fr.state("r_gw", (1,), description="State for r-gust")

    # Parameters
    ws_low_default = np.array([cfg.wind_speed_low or 15.0])
    scale_high_default = np.array([cfg.scale_length_high or 533.4])
    wing_span_default = np.array([cfg.wing_span or 10.0])
    if cfg.expose_wind_speed_low:
        ws_low = fr.param(
            "wind_speed_low",
            (1,),
            unit="m/s",
            description="Low altitude wind speed",
            default=ws_low_default,
        )
    else:
        ws_low = fr.math.vector(ws_low_default)
    if cfg.expose_scale_length_high:
        scale_high = fr.param(
            "scale_length_high",
            (1,),
            unit="m",
            description="High altitude scale length",
            default=scale_high_default,
        )
    else:
        scale_high = fr.math.vector(scale_high_default)
    if cfg.expose_wing_span:
        wing_span = fr.param(
            "wing_span",
            (1,),
            unit="m",
            description="Wing span",
            default=wing_span_default,
        )
    else:
        wing_span = fr.math.vector(wing_span_default)

    # ---- 单位换算 ----
    alt_ft = Length.m_to_ft(altitude)
    V_fps = Speed.mps_to_fps(airspeed)
    wind_dir_value = wind_dir[0]
    ws_low_fps = Speed.mps_to_fps(ws_low)
    L_high_ft = Length.m_to_ft(scale_high)
    wing_ft = Length.m_to_ft(wing_span)

    minimum_airspeed_fps = float(Speed.mps_to_fps(cfg.minimum_airspeed))
    minimum_length_ft = float(Length.m_to_ft(cfg.minimum_scale_length))

    V_fps = _smooth_floor(V_fps, minimum_airspeed_fps)
    wing_ft = _smooth_floor(wing_ft, minimum_length_ft)

    # ---- 低空参数 ----
    alt_low = fr.math.clip(alt_ft, 0.0, _MAX_HEIGHT_LOW)
    L_ug_low = alt_low / fr.math.power(0.177 + 0.000823 * alt_low, 1.2)
    L_wg_low = alt_low
    low_intensity = 1.0 / fr.math.power(0.177 + 0.000823 * alt_low, 0.4)
    sigma_wg_low = 0.1 * ws_low_fps
    sigma_ug_low = sigma_wg_low * low_intensity
    sigma_vg_low = sigma_ug_low

    # ---- 高空参数（通过 fr.resource.interpolator 声明插值表）----
    sigma_interp = fr.resource.interpolator(
        "sigma_interp",
        grid_points=[_H_VEC.tolist(), _TURB_PROB_VEC.tolist()],
        values=_SIGMA_VEC.tolist(),
        method="linear",
        n_out=1,
    )
    sigma_high = sigma_interp(alt_ft[0], turb_prob[0])
    L_high = L_high_ft

    # ---- 混合因子 ----
    alpha = fr.math.clip(
        (alt_ft - _MAX_HEIGHT_LOW) / (_MIN_HEIGHT_HIGH - _MAX_HEIGHT_LOW), 0.0, 1.0
    )

    # ---- 速度成形滤波器 ----
    pi_val = np.pi
    sqrt3 = np.sqrt(3.0)

    def velocity_filter(
        length_u: Signal,
        length_v: Signal,
        length_w: Signal,
        sigma_u: Signal,
        sigma_v: Signal,
        sigma_w: Signal,
    ) -> tuple[Signal, Signal]:
        """声明三轴 Dryden 速度滤波状态，使用英尺单位尺度与当前空速组织连续动力学。"""
        length_u = _smooth_floor(length_u, minimum_length_ft)
        length_v = _smooth_floor(length_v, minimum_length_ft)
        length_w = _smooth_floor(length_w, minimum_length_ft)
        tau_u = length_u / V_fps
        tau_v = length_v / V_fps
        tau_w = length_w / V_fps
        du = (
            fr.math.sqrt(2.0 * length_u / (pi_val * V_fps)) * noise[0] - u_gw[0]
        ) / tau_u
        dv0 = (fr.math.sqrt(length_v / (pi_val * V_fps)) * noise[1] - v_gw[0]) / tau_v
        dv1 = (v_gw[0] - v_gw[1] + dv0 * tau_v * sqrt3) / tau_v
        dw0 = (fr.math.sqrt(length_w / (pi_val * V_fps)) * noise[2] - w_gw[0]) / tau_w
        dw1 = (w_gw[0] - w_gw[1] + dw0 * tau_w * sqrt3) / tau_w
        derivative = fr.math.vector([du, dv0, dv1, dw0, dw1])
        gust = fr.math.vector([sigma_u * u_gw[0], sigma_v * v_gw[1], sigma_w * w_gw[1]])
        return derivative, gust

    def angular_filter(
        length_w: Signal,
        sigma_w: Signal,
        lateral_gust: Signal,
        vertical_gust: Signal,
    ) -> tuple[Signal, Signal]:
        """声明由侧向与垂向阵风驱动的角速率滤波状态，保持翼展与空速的单位配对。"""
        length_w = _smooth_floor(length_w, minimum_length_ft)
        dp = (pi_val * V_fps / 4.0 / wing_ft) * (
            fr.math.sqrt(0.8 / V_fps)
            / fr.math.power(length_w, 1.0 / 3.0)
            * fr.math.power(pi_val / 4.0 / wing_ft, 1.0 / 6.0)
            * noise[3]
            - p_gw[0]
        )
        dq = V_fps * pi_val / 4.0 / wing_ft * (vertical_gust / V_fps - q_gw[0])
        dr = V_fps * pi_val / 3.0 / wing_ft * (lateral_gust / V_fps - r_gw[0])
        return fr.math.vector([dp, dq, dr]), fr.math.vector([sigma_w * p_gw[0], dq, dr])

    low_derivative, low_gust_wind = velocity_filter(
        L_ug_low,
        L_ug_low,
        L_wg_low,
        sigma_ug_low,
        sigma_vg_low,
        sigma_wg_low,
    )
    low_angular_derivative, low_angular_gust = angular_filter(
        L_wg_low,
        sigma_wg_low,
        low_gust_wind[1],
        low_gust_wind[2],
    )
    high_derivative, high_gust_wind = velocity_filter(
        L_high,
        L_high,
        L_high,
        sigma_high,
        sigma_high,
        sigma_high,
    )
    high_angular_derivative, high_angular_gust = angular_filter(
        L_high,
        sigma_high,
        high_gust_wind[1],
        high_gust_wind[2],
    )

    derivative = low_derivative * (1.0 - alpha) + high_derivative * alpha
    angular_derivative = (
        low_angular_derivative * (1.0 - alpha) + high_angular_derivative * alpha
    )

    # MATLAB/Aerospace Blockset convention:
    # - below 1000 ft, turbulence axes follow the horizontal mean-wind direction
    #   and the result is transformed to body coordinates;
    # - above 2000 ft, isotropic turbulence axes are aligned with body axes;
    # - between those altitudes, low/high outputs are blended.
    cos_dir = fr.math.cos(wind_dir_value)
    sin_dir = fr.math.sin(wind_dir_value)
    zero = wind_dir_value * 0.0
    wind_to_ned = fr.math.matrix(
        [
            [cos_dir, -sin_dir, zero],
            [sin_dir, cos_dir, zero],
            [zero, zero, zero + 1.0],
        ]
    )
    low_gust_earth = wind_to_ned @ low_gust_wind
    low_gust_body = DCM.T @ low_gust_earth
    high_gust_body = high_gust_wind
    gust_vel_body = low_gust_body * (1.0 - alpha) + high_gust_body * alpha
    gust_omega_body = low_angular_gust * (1.0 - alpha) + high_angular_gust * alpha

    # 动力学
    fr.dynamics(
        {
            u_gw: derivative[0:1],
            v_gw: derivative[1:3],
            w_gw: derivative[3:5],
            p_gw: angular_derivative[0:1],
            q_gw: angular_derivative[1:2],
            r_gw: angular_derivative[2:3],
        }
    )

    fr.output(
        "gust_vel_body",
        Speed.fps_to_mps(gust_vel_body),
        dim=(3,),
        unit="m/s",
        description="Gust velocity in body frame",
    )
    fr.output(
        "gust_omega_body",
        gust_omega_body,
        dim=(3,),
        unit="rad/s",
        description="Gust angular velocity in body frame",
    )
