from __future__ import annotations
from enum import Enum, auto
from typing import Type, NamedTuple, Generic

from ..core import Mou, MathBackend
from ..core.exceptions import BackendError
from .rotation import Quaternion


# =========================================================
# Coordinate Transformations between Frames
# =========================================================


class Frame(Enum):
    """定义的物理坐标系"""

    NED = auto()  # North-East-Down (惯性系/导航系)
    BODY = auto()  # 机体轴 (X:前, Y:右, Z:下)
    STABILITY = auto()  # 稳定性轴 (Body 绕 Y 轴转 alpha)
    WIND = auto()  # 气流轴 (Stability 绕 Z 轴转 beta)


class TransformState(NamedTuple, Generic[Mou]):
    """
    执行坐标变换所需的上下文状态。
    """

    q_bn: Mou  # Quaternion: Body -> NED
    alpha_rad: Mou | None = None  # Angle of Attack [rad]
    beta_rad: Mou | None = None  # Sideslip Angle [rad]


class CoordinateTransformer(Generic[Mou]):
    """
    通用的矢量坐标变换器。
    支持任意矢量 (速度、力、力矩) 在 NED/Body/Wind 坐标系间转换。
    """

    def __init__(self, backend: Type[MathBackend[Mou]]):
        self.bk = backend

    def transform(
        self,
        vector: Mou,
        src: Frame,
        tgt: Frame,
        state: TransformState[Mou],
    ) -> Mou:
        """
        将矢量从源坐标系转换到目标坐标系。

        Args:
            vector: 3D 矢量 (如 [Fx, Fy, Fz] 或 [u, v, w])
            src: 源坐标系 (Frame.BODY 等)
            tgt: 目标坐标系 (Frame.NED 等)
            state: 包含姿态和气流角的状态对象
        """
        if src == tgt:
            return vector

        # 路径规划: 我们以 BODY 为中心枢纽 (Hub)
        # 转换逻辑: src -> BODY -> tgt

        # 1. Step 1: Src -> Body
        v_body = self._to_body(vector, src, state)

        # 2. Step 2: Body -> Tgt
        v_tgt = self._from_body(v_body, tgt, state)

        return v_tgt

    # --- 内部原子变换 (Hub Spoke Model) ---

    def _to_body(self, v: Mou, src: Frame, state: TransformState[Mou]) -> Mou:
        """任意 Frame -> Body"""
        if src == Frame.BODY:
            return v

        elif src == Frame.NED:
            # NED -> Body
            # q_bn 表示 Body 到 NED 的旋转。
            # v_b = q_bn* . v_n . q_bn (即用 q_bn 的共轭进行旋转)
            q_nb = Quaternion.conjugate(self.bk, state.q_bn)
            return Quaternion.rotate_vector(self.bk, q_nb, v)

        elif src == Frame.STABILITY:
            # Stability -> Body (绕 Y 轴逆旋转 -alpha)
            if state.alpha_rad is None:
                raise BackendError(
                    "Angle of Attack (alpha) is required for Stability frame transform",
                    "CoordinateTransformer",
                )
            # v_b = R_y(alpha) * v_s
            return self._rot_y(v, state.alpha_rad)

        elif src == Frame.WIND:
            # Wind -> Stability -> Body
            if state.alpha_rad is None or state.beta_rad is None:
                raise BackendError(
                    "Angle of Attack (alpha) and Sideslip Angle (beta) are required for Wind frame transform",
                    "CoordinateTransformer",
                )
            # 1. Wind -> Stability (绕 Z 轴逆旋转 -beta)
            #    v_s = R_z(beta) * v_w
            v_s = self._rot_z(v, state.beta_rad)
            # 2. Stability -> Body
            return self._rot_y(v_s, state.alpha_rad)

        else:
            raise BackendError(f"Transform from {src} not implemented", f"Frame: {src}")

    def _from_body(self, v_b: Mou, tgt: Frame, state: TransformState[Mou]) -> Mou:
        """Body -> 任意 Frame"""
        if tgt == Frame.BODY:
            return v_b

        elif tgt == Frame.NED:
            # Body -> NED
            # v_n = q_bn . v_b . q_bn*
            return Quaternion.rotate_vector(self.bk, state.q_bn, v_b)

        elif tgt == Frame.STABILITY:
            # Body -> Stability (绕 Y 轴旋转 alpha)
            if state.alpha_rad is None:
                raise BackendError(
                    "Angle of Attack (alpha) is required for Stability frame transform",
                    "CoordinateTransformer",
                )
            # v_s = R_y(-alpha) * v_b
            return self._rot_y(v_b, -state.alpha_rad)

        elif tgt == Frame.WIND:
            # Body -> Stability -> Wind
            # 1. Body -> Stability
            if state.alpha_rad is None or state.beta_rad is None:
                raise BackendError(
                    "Angle of Attack (alpha) and Sideslip Angle (beta) are required for Wind frame transform",
                    "CoordinateTransformer",
                )
            v_s = self._rot_y(v_b, -state.alpha_rad)
            # 2. Stability -> Wind (绕 Z 轴旋转 beta)
            # v_w = R_z(-beta) * v_s
            return self._rot_z(v_s, -state.beta_rad)

        else:
            raise BackendError(f"Transform to {tgt} not implemented", f"Frame: {tgt}")

    # --- 基础旋转矩阵辅助函数 ---

    def _rot_y(self, v: Mou, angle: Mou) -> Mou:
        """绕 Y 轴旋转向量 v"""
        c = self.bk.cos(angle)
        s = self.bk.sin(angle)
        x, y, z = v[0], v[1], v[2]
        # [ c  0  s]
        # [ 0  1  0]
        # [-s  0  c]
        return self.bk.vector([c * x + s * z, y, -s * x + c * z])

    def _rot_z(self, v: Mou, angle: Mou) -> Mou:
        """绕 Z 轴旋转向量 v"""
        c = self.bk.cos(angle)
        s = self.bk.sin(angle)
        x, y, z = v[0], v[1], v[2]
        # [ c -s  0]
        # [ s  c  0]
        # [ 0  0  1]
        return self.bk.vector([c * x - s * y, s * x + c * y, z])


# =========================================================
# State Conversions (Cartesian <-> Spherical Aero)
# =========================================================


def body_vel_to_aero(backend: Type[MathBackend[Mou]], uvw: Mou) -> tuple[Mou, Mou, Mou]:
    """
    Convert Body Velocity [u, v, w] to Aerodynamic States.

    Args:
        uvw: Velocity vector in Body frame [u, v, w] (m/s)

    Returns:
        V_tas: True Airspeed (m/s)
        alpha: Angle of Attack (rad)
        beta: Sideslip Angle (rad)
    """
    u, v, w = uvw[0], uvw[1], uvw[2]

    # 1. True Airspeed
    V2 = u**2 + v**2 + w**2
    V_tas = backend.sqrt(V2)

    # 2. Alpha (Angle of Attack)
    # alpha = atan2(w, u)
    # 即使 u=0, w=0, atan2(0,0)=0, 安全
    alpha = backend.atan2(w, u)

    # 3. Beta (Sideslip Angle)
    # 标准定义: sin(beta) = v / V
    # 但为了数值稳定 (防止 V 接近 0 或噪声导致 v/V > 1)，使用 atan2
    # beta = atan2(v, sqrt(u^2 + w^2))
    hyp = backend.sqrt(u**2 + w**2)
    beta = backend.atan2(v, hyp)

    return V_tas, alpha, beta


def aero_to_body_vel(
    backend: Type[MathBackend[Mou]],
    V_tas: Mou,
    alpha: Mou,
    beta: Mou,
) -> Mou:
    """
    Convert Aerodynamic States to Body Velocity [u, v, w].

    Args:
        V_tas: True Airspeed (m/s)
        alpha: Angle of Attack (rad)
        beta: Sideslip Angle (rad)

    Returns:
        uvw: Velocity vector [u, v, w]
    """
    # u = V * cos(a) * cos(b)
    # v = V * sin(b)
    # w = V * sin(a) * cos(b)

    ca = backend.cos(alpha)
    sa = backend.sin(alpha)
    cb = backend.cos(beta)
    sb = backend.sin(beta)

    u = V_tas * ca * cb
    v = V_tas * sb
    w = V_tas * sa * cb

    return backend.vector([u, v, w])


def body_vel_to_flight_path(
    backend: Type[MathBackend[Mou]], uvw: Mou
) -> tuple[Mou, Mou]:
    """
    Convert Body Velocity [u, v, w] to Flight Path Angle and Course Angle.

    Args:
        uvw: Velocity vector in Body frame [u, v, w] (m/s)
    Returns:
        gamma: Flight Path Angle (rad)
        chi: Course Angle (rad)
    """
    u, v, w = uvw[0], uvw[1], uvw[2]

    V2 = u**2 + v**2 + w**2
    V_tas = backend.sqrt(V2)

    # Flight Path Angle: gamma = atan2(-w, sqrt(u^2 + v^2))
    # 注意 NED 系中，下降为正方向，所以 -w
    gamma = backend.atan2(-w, backend.norm(backend.vector([u, v])))

    # Course Angle: chi = atan2(v, u)
    chi = backend.atan2(v, u)

    return gamma, chi


# =========================================================
# Navigation Transforms (NED <-> Geodetic WGS84)
# =========================================================

# ==========================================
# WGS84 地球参数
# ==========================================
WGS84_A = 6378137.0  # 长半轴 (赤道半径) [m]
WGS84_B = 6356752.314245  # 短半轴 (极半径) [m]
WGS84_F = 1 / 298.257223563  # 扁率
WGS84_E2 = 2 * WGS84_F - WGS84_F**2  # 第一偏心率平方
WGS84_EE2 = WGS84_E2 / (1 - WGS84_E2)  # 第二偏心率平方


def down_to_altitude(backend: Type[MathBackend[Mou]], down: Mou) -> Mou:
    """
    Convert NED Down Position to Altitude (WGS84).

    Args:
        down: Down position in NED frame (m)

    Returns:
        altitude: Altitude above mean sea level (m)
    """
    altitude = -down
    return altitude


def ned_position_to_geodetic(
    backend: Type[MathBackend[Mou]],
    pos_ned: Mou,
    ref_lla: Mou,
) -> Mou:
    """
    Convert NED Position to Geodetic Coordinates (WGS84).
    Using Local Tangent Plane (LTP) approximation.

    Args:
        pos_ned: Relative position [North, East, Down] in meters.
        ref_lla: Reference origin [Lat_deg, Lon_deg, Alt_meter].

    Returns:
        lla: [Latitude_deg, Longitude_deg, Altitude_meter]
    """
    n, e, d = pos_ned[0], pos_ned[1], pos_ned[2]
    lat0_deg, lon0_deg, h0 = ref_lla[0], ref_lla[1], ref_lla[2]

    # WGS84 Constants
    a = WGS84_A  # Semi-major axis (m)
    e2 = WGS84_E2  # Eccentricity squared

    # Convert reference lat to radians for curvature calc
    lat0_rad = backend.radians(lat0_deg)
    sin_lat = backend.sin(lat0_rad)
    cos_lat = backend.cos(lat0_rad)

    # Calculate Radii of Curvature
    # 1 - e^2 * sin^2(lat)
    temp = 1.0 - e2 * sin_lat**2
    sqrt_temp = backend.sqrt(temp)

    # Meridian Radius of Curvature (Rm) - North/South
    Rm = a * (1.0 - e2) / (temp * sqrt_temp)

    # Prime Vertical Radius of Curvature (Rn) - East/West
    Rn = a / sqrt_temp

    # Calculate change in coords (in radians)
    # dLat = dNorth / (Rm + h)
    d_lat_rad = n / (Rm + h0)

    # dLon = dEast / ((Rn + h) * cos(lat))
    # Add small epsilon to cos_lat to avoid div by zero at poles
    d_lon_rad = e / ((Rn + h0) * cos_lat + 1e-9)

    # New LLA
    new_lat = lat0_deg + backend.degrees(d_lat_rad)
    new_lon = lon0_deg + backend.degrees(d_lon_rad)
    new_alt = h0 - d  # NED z is positive down

    return backend.vector([new_lat, new_lon, new_alt])


def geodetic_to_ned_position(
    backend: Type[MathBackend[Mou]],
    lla: Mou,
    ref_lla: Mou,
) -> Mou:
    """
    Convert Geodetic Coordinates to NED Position (WGS84).
    Inverse of ned_position_to_geodetic.

    Args:
        lla: Target [Lat_deg, Lon_deg, Alt_meter]
        ref_lla: Reference origin [Lat_deg, Lon_deg, Alt_meter]

    Returns:
        pos_ned: [North, East, Down] in meters
    """
    lat_deg, lon_deg, h = lla[0], lla[1], lla[2]
    lat0_deg, lon0_deg, h0 = ref_lla[0], ref_lla[1], ref_lla[2]

    # WGS84 Constants
    a = WGS84_A
    e2 = WGS84_E2

    # Calculation is done at the reference latitude
    lat0_rad = backend.radians(lat0_deg)
    sin_lat = backend.sin(lat0_rad)
    cos_lat = backend.cos(lat0_rad)

    temp = 1.0 - e2 * sin_lat**2
    sqrt_temp = backend.sqrt(temp)

    Rm = a * (1.0 - e2) / (temp * sqrt_temp)
    Rn = a / sqrt_temp

    # Difference in degrees
    d_lat_deg = lat_deg - lat0_deg
    d_lon_deg = lon_deg - lon0_deg

    d_lat_rad = backend.radians(d_lat_deg)
    d_lon_rad = backend.radians(d_lon_deg)

    # NED calculation
    north = d_lat_rad * (Rm + h0)
    east = d_lon_rad * (Rn + h0) * cos_lat
    down = -(h - h0)

    return backend.vector([north, east, down])
