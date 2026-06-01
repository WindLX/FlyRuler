"""NumPy coordinate utilities for offline calculations."""

from __future__ import annotations

import numpy as np

from .rotation import conjugate, rotate_vector


def body_vel_to_aero(uvw):
    u, v, w = np.asarray(uvw, dtype=float)
    v_tas = np.sqrt(u**2 + v**2 + w**2)
    alpha = np.arctan2(w, u)
    beta = np.arctan2(v, np.sqrt(u**2 + w**2))
    return v_tas, alpha, beta


def aero_to_body_vel(v_tas, alpha, beta):
    ca, sa = np.cos(alpha), np.sin(alpha)
    cb, sb = np.cos(beta), np.sin(beta)
    return np.asarray([v_tas * ca * cb, v_tas * sb, v_tas * sa * cb]).flatten()


def body_vel_to_flight_path(uvw):
    u, v, w = np.asarray(uvw, dtype=float)
    gamma = np.arctan2(-w, np.linalg.norm([u, v]))
    chi = np.arctan2(v, u)
    return gamma, chi


_WGS84_A = 6378137.0
_WGS84_F = 1.0 / 298.257223563
_WGS84_E2 = 2 * _WGS84_F - _WGS84_F**2


def ned_position_to_geodetic(pos_ned, ref_lla):
    n, e, d = np.asarray(pos_ned, dtype=float)
    lat0, lon0, h0 = np.asarray(ref_lla, dtype=float)
    lat0_rad = np.radians(lat0)
    sin_lat, cos_lat = np.sin(lat0_rad), np.cos(lat0_rad)
    temp = 1.0 - _WGS84_E2 * sin_lat**2
    sqrt_temp = np.sqrt(temp)
    rm = _WGS84_A * (1.0 - _WGS84_E2) / (temp * sqrt_temp)
    rn = _WGS84_A / sqrt_temp
    return np.asarray(
        [
            lat0 + np.degrees(n / (rm + h0)),
            lon0 + np.degrees(e / ((rn + h0) * cos_lat + 1e-9)),
            h0 - d,
        ]
    ).flatten()


def geodetic_to_ned_position(lla, ref_lla):
    lat, lon, h = np.asarray(lla, dtype=float)
    lat0, lon0, h0 = np.asarray(ref_lla, dtype=float)
    lat0_rad = np.radians(lat0)
    sin_lat, cos_lat = np.sin(lat0_rad), np.cos(lat0_rad)
    temp = 1.0 - _WGS84_E2 * sin_lat**2
    sqrt_temp = np.sqrt(temp)
    rm = _WGS84_A * (1.0 - _WGS84_E2) / (temp * sqrt_temp)
    rn = _WGS84_A / sqrt_temp
    return np.asarray(
        [
            np.radians(lat - lat0) * (rm + h0),
            np.radians(lon - lon0) * (rn + h0) * cos_lat,
            -(h - h0),
        ]
    ).flatten()


def ned_to_body(q_bn, v_ned):
    return rotate_vector(conjugate(q_bn), v_ned)


def body_to_ned(q_bn, v_body):
    return rotate_vector(q_bn, v_body)
