"""
Dryden Turbulence Component。

实现 MIL-F-8785C Dryden 湍流模型。
"""

import fly_ruler_core as fr
import numpy as np
from pydantic import BaseModel, Field

from fly_ruler_std.libs.rotation import Quaternion
from fly_ruler_std.libs.units import Length, Speed


class DrydenConfig(BaseModel):
    wind_speed_low: float | None = Field(
        None, description="Low altitude wind speed (m/s)"
    )
    scale_length_high: float | None = Field(
        None, description="High altitude scale length (m)"
    )
    wing_span: float | None = Field(None, description="Wing span (m)")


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

MAX_HEIGHT_LOW = 1000.0  # feet
MIN_HEIGHT_HIGH = 2000.0  # feet


@fr.block
def DrydenTurbulence(cfg: DrydenConfig = _DEFAULT_DRYDEN):
    """
    Dryden 湍流模型 Component (MIL-F-8785C)。

    端口:
        noise:            带限白噪声 [nu, nv, nw, np] (4,)
        airspeed:         真空速 (m/s)
        altitude:         海拔高度 (m)
        wind_direction:   风向 (rad)
        turb_prob:        湍流概率/强度
        quat:             姿态四元数 (Body to Earth)
        gust_vel_body:    机体轴系阵风速度 [u, v, w] (m/s)
        gust_omega_body:  机体轴系阵风角速度 [p, q, r] (rad/s)

    状态:
        u_gw, v_gw(2), w_gw(2), p_gw, q_gw, r_gw: 成形滤波器状态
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
    quat = fr.input(
        "quat", (4,), unit="dimensionless", description="Quaternion (Body to Earth)"
    )

    # States
    u_gw = fr.state("u_gw", (1,), description="State for u-gust")
    v_gw = fr.state("v_gw", (2,), description="State for v-gust")
    w_gw = fr.state("w_gw", (2,), description="State for w-gust")
    p_gw = fr.state("p_gw", (1,), description="State for p-gust")
    q_gw = fr.state("q_gw", (1,), description="State for q-gust")
    r_gw = fr.state("r_gw", (1,), description="State for r-gust")

    # Parameters
    ws_low = fr.param(
        "wind_speed_low",
        (1,),
        unit="m/s",
        description="Low altitude wind speed",
        default=np.array([cfg.wind_speed_low or 15.0]),
    )
    scale_high = fr.param(
        "scale_length_high",
        (1,),
        unit="m",
        description="High altitude scale length",
        default=np.array([cfg.scale_length_high or 533.4]),
    )
    wing_span = fr.param(
        "wing_span",
        (1,),
        unit="m",
        description="Wing span",
        default=np.array([cfg.wing_span or 10.0]),
    )

    # ---- 单位换算 ----
    alt_ft = Length.m_to_ft(altitude)
    V_fps = Speed.mps_to_fps(airspeed)
    ws_low_fps = Speed.mps_to_fps(ws_low)
    L_high_ft = Length.m_to_ft(scale_high)
    wing_ft = Length.m_to_ft(wing_span)

    # ---- 低空参数 ----
    alt_low = fr.math.clip(alt_ft, 0.0, MAX_HEIGHT_LOW)
    L_ug_low = alt_low / fr.math.power(0.177 + 0.000823 * alt_low, 1.2)
    low_intensity = 1.0 / fr.math.power(0.177 + 0.000823 * alt_low, 0.4)
    sigma_wg_low = fr.math.vector(np.array([0.1])) * ws_low_fps
    sigma_ug_low = sigma_wg_low * low_intensity

    # ---- 高空参数（通过 fr.resource.interpolator 声明插值表）----
    sigma_interp = fr.resource.interpolator(
        "sigma_interp",
        grid_points=[_H_VEC.tolist(), _TURB_PROB_VEC.tolist()],
        values=_SIGMA_VEC.tolist(),
        method="linear",
        n_out=1,
    )
    sigma_high = sigma_interp(alt_ft[0], turb_prob[0])

    # ---- 混合因子 ----
    alpha = fr.math.clip(
        (alt_ft - MAX_HEIGHT_LOW) / (MIN_HEIGHT_HIGH - MAX_HEIGHT_LOW), 0.0, 1.0
    )

    # ---- 合成 L 和 sigma ----
    L_u = L_ug_low * (1.0 - alpha) + L_high_ft * alpha
    sigma_u = sigma_ug_low * (1.0 - alpha) + sigma_high * alpha

    # ---- 速度成形滤波器 ----
    pi_val = np.pi
    sqrt_2_over_pi = fr.math.vector(np.array([np.sqrt(2.0 / pi_val)]))

    # u_gust dynamics
    du_gw = (sqrt_2_over_pi * L_u / V_fps * noise[0] - u_gw) / (L_u / V_fps)

    # v_gust dynamics (二阶滤波器)
    v0 = v_gw[0]
    v1 = v_gw[1]
    dv0 = (fr.math.sqrt(L_u / (pi_val * V_fps)) * noise[1] - v0) / (L_u / V_fps)
    dv1 = (
        v0 - v1 + dv0 * L_u / V_fps * fr.math.sqrt(fr.math.vector(np.array([3.0])))
    ) / (L_u / V_fps)

    # w_gust dynamics (二阶滤波器)
    w0 = w_gw[0]
    w1 = w_gw[1]
    dw0 = (fr.math.sqrt(L_u / (pi_val * V_fps)) * noise[2] - w0) / (L_u / V_fps)
    dw1 = (
        w0 - w1 + dw0 * L_u / V_fps * fr.math.sqrt(fr.math.vector(np.array([3.0])))
    ) / (L_u / V_fps)

    # ---- 角速度成形滤波器 ----
    # p-gust
    dp_gw = (pi_val * V_fps / 4.0 / wing_ft) * (
        fr.math.sqrt(0.8 / V_fps)
        / fr.math.power(L_u, 1.0 / 3.0)
        * fr.math.power(pi_val / 4.0 / wing_ft, 1.0 / 6.0)
        * noise[3]
        - p_gw
    )

    # q-gust and r-gust
    dq_gw = V_fps * pi_val / 4.0 / wing_ft * (w1 / V_fps - q_gw)
    dr_gw = V_fps * pi_val / 3.0 / wing_ft * (v1 / V_fps - r_gw)

    # ---- 速度输出 ----
    gust_vel_earth = fr.math.vector([sigma_u * u_gw, sigma_u * v1, sigma_u * w1])
    cos_dir = fr.math.cos(wind_dir)
    sin_dir = fr.math.sin(wind_dir)
    R = fr.math.matrix([[cos_dir, -sin_dir, 0], [sin_dir, cos_dir, 0], [0, 0, 1]])
    gust_vel_earth_rot = R @ gust_vel_earth
    gust_vel_body = Quaternion.rotate_vector(
        Quaternion.conjugate(quat), gust_vel_earth_rot
    )
    gust_omega_body = fr.math.vector([dp_gw, dq_gw, dr_gw])


    # 将 v/w 的二阶滤波器导数打包
    dv_gw = fr.math.concatenate([dv0, dv1], axis=0)
    dw_gw = fr.math.concatenate([dw0, dw1], axis=0)

    # 动力学
    dx = fr.dynamics(
        {
            u_gw: du_gw,
            v_gw: dv_gw,
            w_gw: dw_gw,
            p_gw: dp_gw,
            q_gw: dq_gw,
            r_gw: dr_gw,
        }
    )

    return fr.io(
        gust_vel_body=fr.output(
            Speed.fps_to_mps(gust_vel_body),
            dim=(3,),
            unit="m/s",
            description="Gust velocity in body frame",
        ),
        gust_omega_body=fr.output(
            gust_omega_body,
            dim=(3,),
            unit="rad/s",
            description="Gust angular velocity in body frame",
        ),
        dynamics=dx,
    )
