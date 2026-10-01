"""Signal-first coordinate and navigation utilities."""

from __future__ import annotations

import fly_ruler_core as fr
from fly_ruler_core import Signal

# WGS-84 椭球参数
_WGS84_A: float = 6378137.0
_WGS84_F: float = 1.0 / 298.257223563
_WGS84_E2: float = 2 * _WGS84_F - _WGS84_F**2


def body_vel_to_aero(uvw: Signal) -> tuple[Signal, Signal, Signal]:
    """
    机体系速度 → 气动角 (风速、攻角、侧滑角)。

    Args:
        uvw: 机体系速度向量 (3,) [u, v, w]。

    Returns:
        (v_tas, alpha, beta): 真空速、攻角、侧滑角。
    """
    u, v, w = uvw[0], uvw[1], uvw[2]
    v_tas: Signal = fr.math.sqrt(u**2 + v**2 + w**2)
    alpha: Signal = fr.math.atan2(w, u)
    beta: Signal = fr.math.atan2(v, fr.math.sqrt(u**2 + w**2))
    return v_tas, alpha, beta


def body_vel_to_aero_regularized(
    uvw: Signal, *, speed_epsilon: float = 1.0e-3
) -> tuple[Signal, Signal, Signal]:
    """Convert forward-flight body velocity to differentiable air data.

    This chart assumes forward flight. It smoothly approaches zero alpha and
    beta at zero speed and must not be used to represent reverse flight.
    ``speed_epsilon`` is expressed in the same speed unit as ``uvw``.
    """
    u, v, w = uvw[0], uvw[1], uvw[2]
    v_tas = fr.math.smooth_norm(uvw, epsilon=speed_epsilon)
    forward_speed = fr.math.smooth_positive(u, epsilon=speed_epsilon)
    longitudinal_speed = fr.math.smooth_norm(
        fr.math.vector([u, w]), epsilon=speed_epsilon
    )
    alpha = fr.math.atan(w / forward_speed)
    beta = fr.math.atan(v / longitudinal_speed)
    return v_tas, alpha, beta


def horizontal_velocity_direction(
    velocity_ned: Signal, *, speed_epsilon: float = 1.0e-3
) -> Signal:
    """Return a continuous horizontal direction vector instead of heading.

    The vector approaches zero with horizontal speed; unlike heading angle it
    remains well-defined at zero speed.
    """
    horizontal = velocity_ned[0:2]
    return horizontal / fr.math.smooth_norm(horizontal, epsilon=speed_epsilon)


def aero_to_body_vel(v_tas: Signal, alpha: Signal, beta: Signal) -> Signal:
    """
    气动角 → 机体系速度。

    Args:
        v_tas: 真空速。
        alpha: 攻角。
        beta: 侧滑角。

    Returns:
        机体系速度向量 (3,)。
    """
    ca: Signal = fr.math.cos(alpha)
    sa: Signal = fr.math.sin(alpha)
    cb: Signal = fr.math.cos(beta)
    sb: Signal = fr.math.sin(beta)
    return fr.math.vector([v_tas * ca * cb, v_tas * sb, v_tas * sa * cb])


def body_vel_to_flight_path(uvw: Signal) -> tuple[Signal, Signal]:
    """
    机体系速度 → 飞行航迹角。

    Args:
        uvw: 机体系速度向量 (3,) [u, v, w]。

    Returns:
        (gamma, chi): 航迹倾角、航迹偏角。
    """
    u, v, w = uvw[0], uvw[1], uvw[2]
    gamma: Signal = fr.math.atan2(-w, fr.math.norm(fr.math.vector([u, v])))
    chi: Signal = fr.math.atan2(v, u)
    return gamma, chi


def ned_position_to_geodetic(pos_ned: Signal, ref_lla: Signal) -> Signal:
    """
    NED 相对位置 → 地理坐标 (WGS-84)。

    Args:
        pos_ned: NED 位移向量 (3,) [n, e, d]。
        ref_lla: 参考点经纬高 (3,) [lat(deg), lon(deg), alt(m)]。

    Returns:
        地理坐标 (3,) [lat(deg), lon(deg), alt(m)]。
    """
    n, e, d = pos_ned[0], pos_ned[1], pos_ned[2]
    lat0, lon0, h0 = ref_lla[0], ref_lla[1], ref_lla[2]
    lat0_rad: Signal = fr.math.radians(lat0)
    sin_lat: Signal = fr.math.sin(lat0_rad)
    cos_lat: Signal = fr.math.cos(lat0_rad)
    temp: Signal = 1.0 - _WGS84_E2 * sin_lat**2
    sqrt_temp: Signal = fr.math.sqrt(temp)
    rm: Signal = _WGS84_A * (1.0 - _WGS84_E2) / (temp * sqrt_temp)
    rn: Signal = _WGS84_A / sqrt_temp
    return fr.math.vector(
        [
            lat0 + fr.math.degrees(n / (rm + h0)),
            lon0 + fr.math.degrees(e / ((rn + h0) * cos_lat)),
            h0 - d,
        ]
    )


def geodetic_to_ned_position(lla: Signal, ref_lla: Signal) -> Signal:
    """
    地理坐标 (WGS-84) → NED 相对位置。

    Args:
        lla: 地理坐标 (3,) [lat(deg), lon(deg), alt(m)]。
        ref_lla: 参考点经纬高 (3,) [lat(deg), lon(deg), alt(m)]。

    Returns:
        NED 位移向量 (3,) [n, e, d]。
    """
    lat, lon, h = lla[0], lla[1], lla[2]
    lat0, lon0, h0 = ref_lla[0], ref_lla[1], ref_lla[2]
    lat0_rad: Signal = fr.math.radians(lat0)
    sin_lat: Signal = fr.math.sin(lat0_rad)
    cos_lat: Signal = fr.math.cos(lat0_rad)
    temp: Signal = 1.0 - _WGS84_E2 * sin_lat**2
    sqrt_temp: Signal = fr.math.sqrt(temp)
    rm: Signal = _WGS84_A * (1.0 - _WGS84_E2) / (temp * sqrt_temp)
    rn: Signal = _WGS84_A / sqrt_temp
    return fr.math.vector(
        [
            fr.math.radians(lat - lat0) * (rm + h0),
            fr.math.radians(lon - lon0) * (rn + h0) * cos_lat,
            -(h - h0),
        ]
    )


def ned_to_body(q_bn: Signal, v_ned: Signal) -> Signal:
    """
    将 NED 向量旋转到机体坐标系。

    ``q_bn`` 是历史参数名；其实际语义与 ``RigidBody6DOFQuaternion.quat`` 一致，
    表示 Body → NED。函数内部取共轭，因此：
        v_body = q_bn^* * v_ned * q_bn (将 v_ned 视为纯四元数)

    Args:
        q_bn: Body→NED 的姿态四元数 (4, scalar-first)。
        v_ned: NED 系中的向量 (3,)。

    Returns:
        机体坐标系中的向量 (3,)。
    """
    from .rotation import conjugate, rotate_vector

    return rotate_vector(conjugate(q_bn), v_ned)


def body_to_ned(q_bn: Signal, v_body: Signal) -> Signal:
    """
    将机体坐标系向量旋转到 NED 坐标系。

    v_ned = q_bn * v_body * q_bn^*

    Args:
        q_bn: Body→NED 的姿态四元数 (4, scalar-first)。
        v_body: 机体坐标系中的向量 (3,)。

    Returns:
        NED 坐标系中的向量 (3,)。
    """
    from .rotation import rotate_vector

    return rotate_vector(q_bn, v_body)
