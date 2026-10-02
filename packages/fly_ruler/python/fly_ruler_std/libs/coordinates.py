"""Signal 优先的坐标与导航工具。

函数构造 FlyRuler `Signal` 表达式，供 `@fr.block` 声明使用。对外单位约定为
SI：速度用 m/s、角度用 rad；地理坐标字段 `[lat, lon, alt]` 中经纬度为度、
高度为 m。
"""

from __future__ import annotations

import fly_ruler_core as fr
from fly_ruler_core import Signal

# WGS-84 椭球参数
_WGS84_A: float = 6378137.0
_WGS84_F: float = 1.0 / 298.257223563
_WGS84_E2: float = 2 * _WGS84_F - _WGS84_F**2


def body_vel_to_aero(uvw: Signal) -> tuple[Signal, Signal, Signal]:
    """
    把机体系速度转换为气动角 (真空速、攻角、侧滑角)。

    Args:
        uvw: 机体系速度向量 (3,) `[u, v, w]` (m/s)。

    Returns:
        (v_tas, alpha, beta): 真空速 (m/s)、攻角 (rad)、侧滑角 (rad)。

    Examples:
        ```python
        import fly_ruler_core as fr
        from fly_ruler_std.libs.coordinates import body_vel_to_aero

        @fr.block
        def AirData():
            uvw = fr.input("uvw", (3,), unit="m/s")
            v_tas, alpha, beta = body_vel_to_aero(uvw)
            fr.output("alpha", alpha, dim=(1,), unit="rad")
        ```
    """
    u, v, w = uvw[0], uvw[1], uvw[2]
    v_tas: Signal = fr.math.sqrt(u**2 + v**2 + w**2)
    alpha: Signal = fr.math.atan2(w, u)
    beta: Signal = fr.math.atan2(v, fr.math.sqrt(u**2 + w**2))
    return v_tas, alpha, beta


def body_vel_to_aero_regularized(
    uvw: Signal, *, speed_epsilon: float = 1.0e-3
) -> tuple[Signal, Signal, Signal]:
    """把前飞状态下的机体系速度转换为可微气动角。

    本函数假设前飞：它在零速处平滑趋近零攻角与零侧滑角，不能用于表示
    反向飞行。`speed_epsilon` 与 `uvw` 使用相同速度单位。

    Args:
        uvw: 机体系速度向量 (3,) `[u, v, w]` (m/s)。
        speed_epsilon: 平滑参数，与 `uvw` 同速度单位，默认 `1.0e-3`。

    Returns:
        (v_tas, alpha, beta): 平滑真空速 (m/s)、攻角 (rad)、侧滑角 (rad)。

    Examples:
        ```python
        import fly_ruler_core as fr
        from fly_ruler_std.libs.coordinates import body_vel_to_aero_regularized

        @fr.block
        def AirData():
            air_velocity = fr.input("air_velocity", (3,), unit="m/s")
            v_tas, alpha, beta = body_vel_to_aero_regularized(air_velocity)
            fr.output("v_tas", v_tas, dim=(1,), unit="m/s")
        ```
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
    """返回连续的水平方向向量，而不是航向角。

    该向量随水平速度趋近于零；与航向角不同，它在零速处仍有定义。

    Args:
        velocity_ned: NED 系速度向量 (3,) (m/s)。
        speed_epsilon: 平滑参数，与 `velocity_ned` 同速度单位，默认 `1.0e-3`。

    Returns:
        水平方向单位向量 (2,)。

    Examples:
        ```python
        import fly_ruler_core as fr
        from fly_ruler_std.libs.coordinates import horizontal_velocity_direction

        @fr.block
        def GroundTrack():
            vel_ned = fr.input("vel_ned", (3,), unit="m/s")
            fr.output("track", horizontal_velocity_direction(vel_ned), dim=(2,))
        ```
    """
    horizontal = velocity_ned[0:2]
    return horizontal / fr.math.smooth_norm(horizontal, epsilon=speed_epsilon)


def aero_to_body_vel(v_tas: Signal, alpha: Signal, beta: Signal) -> Signal:
    """
    把气动角转换为机体系速度向量。

    Args:
        v_tas: 真空速 (m/s)。
        alpha: 攻角 (rad)。
        beta: 侧滑角 (rad)。

    Returns:
        机体系速度向量 (3,) (m/s)。

    Examples:
        ```python
        import fly_ruler_core as fr
        from fly_ruler_std.libs.coordinates import aero_to_body_vel

        @fr.block
        def BodyVelocity():
            v_tas = fr.input("v_tas", (1,), unit="m/s")
            alpha = fr.input("alpha", (1,), unit="rad")
            beta = fr.input("beta", (1,), unit="rad")
            fr.output("uvw", aero_to_body_vel(v_tas, alpha, beta), dim=(3,))
        ```
    """
    ca: Signal = fr.math.cos(alpha)
    sa: Signal = fr.math.sin(alpha)
    cb: Signal = fr.math.cos(beta)
    sb: Signal = fr.math.sin(beta)
    return fr.math.vector([v_tas * ca * cb, v_tas * sb, v_tas * sa * cb])


def body_vel_to_flight_path(uvw: Signal) -> tuple[Signal, Signal]:
    """
    把机体系速度转换为飞行航迹角。

    Args:
        uvw: 机体系速度向量 (3,) `[u, v, w]` (m/s)。

    Returns:
        (gamma, chi): 航迹倾角 (rad)、航迹偏角 (rad)。

    Examples:
        ```python
        import fly_ruler_core as fr
        from fly_ruler_std.libs.coordinates import body_vel_to_flight_path

        @fr.block
        def FlightPath():
            vel_body = fr.input("vel_body", (3,), unit="m/s")
            gamma, chi = body_vel_to_flight_path(vel_body)
            fr.output("gamma", gamma, dim=(1,), unit="rad")
        ```
    """
    u, v, w = uvw[0], uvw[1], uvw[2]
    gamma: Signal = fr.math.atan2(-w, fr.math.norm(fr.math.vector([u, v])))
    chi: Signal = fr.math.atan2(v, u)
    return gamma, chi


def ned_position_to_geodetic(pos_ned: Signal, ref_lla: Signal) -> Signal:
    """
    把 NED 相对位置转换为 WGS-84 地理坐标。

    Args:
        pos_ned: NED 位移向量 (3,) `[n, e, d]` (m)。
        ref_lla: 参考点 `[lat(deg), lon(deg), alt(m)]` (3,)。

    Returns:
        地理坐标 (3,) `[lat(deg), lon(deg), alt(m)]`。

    Examples:
        ```python
        import fly_ruler_core as fr
        from fly_ruler_std.libs.coordinates import ned_position_to_geodetic

        @fr.block
        def Geodetic():
            pos_ned = fr.input("pos_ned", (3,), unit="m")
            ref_lla = fr.param("ref_lla", (3,), default=[0.0, 0.0, 0.0])
            fr.output("lla", ned_position_to_geodetic(pos_ned, ref_lla), dim=(3,))
        ```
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
    把 WGS-84 地理坐标转换为 NED 相对位置。

    Args:
        lla: 地理坐标 (3,) `[lat(deg), lon(deg), alt(m)]`。
        ref_lla: 参考点 `[lat(deg), lon(deg), alt(m)]` (3,)。

    Returns:
        NED 位移向量 (3,) `[n, e, d]` (m)。

    Examples:
        ```python
        import fly_ruler_core as fr
        from fly_ruler_std.libs.coordinates import geodetic_to_ned_position

        @fr.block
        def NedPosition():
            lla = fr.input("lla", (3,))
            ref_lla = fr.param("ref_lla", (3,), default=[0.0, 0.0, 0.0])
            fr.output("pos_ned", geodetic_to_ned_position(lla, ref_lla), dim=(3,))
        ```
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
    把 NED 向量旋转到机体坐标系。

    `q_bn` 是历史参数名；其实际语义与 `RigidBody6DOFQuaternion.quat` 一致，
    表示 Body → NED。函数内部取共轭，因此把 `v_ned` 视为纯四元数时
    `v_body = q_bn^* * v_ned * q_bn`。

    Args:
        q_bn: Body→NED 的姿态四元数 (4, scalar-first)。
        v_ned: NED 系中的向量 (3,)。

    Returns:
        机体坐标系中的向量 (3,)。

    Examples:
        ```python
        import fly_ruler_core as fr
        from fly_ruler_std.libs.coordinates import ned_to_body

        @fr.block
        def VelocityBody():
            quat = fr.input("quat", (4,))
            vel_ned = fr.input("vel_ned", (3,), unit="m/s")
            vel_body = Quaternion.rotate_vector(Quaternion.conjugate(quat), vel_ned)
            fr.output("vel_body", vel_body, dim=(3,))
        ```
    """
    from .rotation import Quaternion

    return Quaternion.rotate_vector(Quaternion.conjugate(q_bn), v_ned)


def body_to_ned(q_bn: Signal, v_body: Signal) -> Signal:
    """
    把机体坐标系向量旋转到 NED 坐标系。

    等价于 `v_ned = q_bn * v_body * q_bn^*`。

    Args:
        q_bn: Body→NED 的姿态四元数 (4, scalar-first)。
        v_body: 机体坐标系中的向量 (3,)。

    Returns:
        NED 坐标系中的向量 (3,)。

    Examples:
        ```python
        import fly_ruler_core as fr
        from fly_ruler_std.libs.coordinates import body_to_ned

        @fr.block
        def VelocityNed():
            quat = fr.input("quat", (4,))
            vel_body = fr.input("vel_body", (3,), unit="m/s")
            fr.output("vel_ned", Quaternion.rotate_vector(quat, vel_body), dim=(3,))
        ```
    """
    from .rotation import Quaternion

    return Quaternion.rotate_vector(q_bn, v_body)


__all__ = [
    "body_vel_to_aero",
    "body_vel_to_aero_regularized",
    "horizontal_velocity_direction",
    "aero_to_body_vel",
    "body_vel_to_flight_path",
    "ned_position_to_geodetic",
    "geodetic_to_ned_position",
    "ned_to_body",
    "body_to_ned",
]
