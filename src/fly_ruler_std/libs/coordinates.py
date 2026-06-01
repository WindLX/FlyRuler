"""Signal-first coordinate and navigation utilities."""

from __future__ import annotations

import fly_ruler_core as fr


def body_vel_to_aero(uvw):
    u, v, w = uvw[0], uvw[1], uvw[2]
    v_tas = fr.math.sqrt(u**2 + v**2 + w**2)
    alpha = fr.math.atan2(w, u)
    beta = fr.math.atan2(v, fr.math.sqrt(u**2 + w**2))
    return v_tas, alpha, beta


def aero_to_body_vel(v_tas, alpha, beta):
    ca, sa = fr.math.cos(alpha), fr.math.sin(alpha)
    cb, sb = fr.math.cos(beta), fr.math.sin(beta)
    return fr.math.vector([v_tas * ca * cb, v_tas * sb, v_tas * sa * cb])


def body_vel_to_flight_path(uvw):
    u, v, w = uvw[0], uvw[1], uvw[2]
    gamma = fr.math.atan2(-w, fr.math.norm(fr.math.vector([u, v])))
    chi = fr.math.atan2(v, u)
    return gamma, chi


_WGS84_A = 6378137.0
_WGS84_F = 1.0 / 298.257223563
_WGS84_E2 = 2 * _WGS84_F - _WGS84_F**2


def ned_position_to_geodetic(pos_ned, ref_lla):
    n, e, d = pos_ned[0], pos_ned[1], pos_ned[2]
    lat0, lon0, h0 = ref_lla[0], ref_lla[1], ref_lla[2]
    lat0_rad = fr.math.radians(lat0)
    sin_lat, cos_lat = fr.math.sin(lat0_rad), fr.math.cos(lat0_rad)
    temp = 1.0 - _WGS84_E2 * sin_lat**2
    sqrt_temp = fr.math.sqrt(temp)
    rm = _WGS84_A * (1.0 - _WGS84_E2) / (temp * sqrt_temp)
    rn = _WGS84_A / sqrt_temp
    return fr.math.vector(
        [
            lat0 + fr.math.degrees(n / (rm + h0)),
            lon0 + fr.math.degrees(e / ((rn + h0) * cos_lat + 1e-9)),
            h0 - d,
        ]
    )


def geodetic_to_ned_position(lla, ref_lla):
    lat, lon, h = lla[0], lla[1], lla[2]
    lat0, lon0, h0 = ref_lla[0], ref_lla[1], ref_lla[2]
    lat0_rad = fr.math.radians(lat0)
    sin_lat, cos_lat = fr.math.sin(lat0_rad), fr.math.cos(lat0_rad)
    temp = 1.0 - _WGS84_E2 * sin_lat**2
    sqrt_temp = fr.math.sqrt(temp)
    rm = _WGS84_A * (1.0 - _WGS84_E2) / (temp * sqrt_temp)
    rn = _WGS84_A / sqrt_temp
    return fr.math.vector(
        [
            fr.math.radians(lat - lat0) * (rm + h0),
            fr.math.radians(lon - lon0) * (rn + h0) * cos_lat,
            -(h - h0),
        ]
    )


def ned_to_body(q_bn, v_ned):
    from .rotation import conjugate, rotate_vector

    return rotate_vector(conjugate(q_bn), v_ned)


def body_to_ned(q_bn, v_body):
    from .rotation import rotate_vector

    return rotate_vector(q_bn, v_body)
