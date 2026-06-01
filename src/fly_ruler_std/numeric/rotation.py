"""NumPy quaternion utilities for offline calculations."""

from __future__ import annotations

import numpy as np


def _vector(data):
    return np.asarray(data, dtype=float).flatten()


def normalize(q):
    q = np.asarray(q, dtype=float)
    return q / (np.linalg.norm(q) + 1e-9)


def conjugate(q):
    q = np.asarray(q, dtype=float)
    return _vector([q[0], -q[1], -q[2], -q[3]])


def multiply(q1, q2):
    q1 = np.asarray(q1, dtype=float)
    q2 = np.asarray(q2, dtype=float)
    w1, x1, y1, z1 = q1
    w2, x2, y2, z2 = q2
    return _vector(
        [
            w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2,
            w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2,
            w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2,
            w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2,
        ]
    )


def rotate_vector(q_ab, v_a):
    q_ab = np.asarray(q_ab, dtype=float)
    v_a = np.asarray(v_a, dtype=float)
    u = q_ab[1:4]
    s = q_ab[0]
    uv = np.cross(u, v_a)
    uuv = np.cross(u, uv)
    return v_a + (uv * s + uuv) * 2.0


def euler_to_quat(rpy):
    phi, theta, psi = np.asarray(rpy, dtype=float)
    cp, sp = np.cos(phi * 0.5), np.sin(phi * 0.5)
    ct, st = np.cos(theta * 0.5), np.sin(theta * 0.5)
    cy, sy = np.cos(psi * 0.5), np.sin(psi * 0.5)
    return _vector(
        [
            cp * ct * cy + sp * st * sy,
            sp * ct * cy - cp * st * sy,
            cp * st * cy + sp * ct * sy,
            cp * ct * sy - sp * st * cy,
        ]
    )


def quat_to_euler(q):
    q0, q1, q2, q3 = np.asarray(q, dtype=float)
    phi = np.arctan2(2 * (q0 * q1 + q2 * q3), 1 - 2 * (q1**2 + q2**2))
    theta = np.arcsin(np.clip(2 * (q0 * q2 - q3 * q1), -1.0, 1.0))
    psi = np.arctan2(2 * (q0 * q3 + q1 * q2), 1 - 2 * (q2**2 + q3**2))
    return _vector([phi, theta, psi])


def quat_to_dcm(q):
    q0, q1, q2, q3 = np.asarray(q, dtype=float)
    return np.asarray(
        [
            [1 - 2 * (q2**2 + q3**2), 2 * (q1 * q2 - q0 * q3), 2 * (q1 * q3 + q0 * q2)],
            [2 * (q1 * q2 + q0 * q3), 1 - 2 * (q1**2 + q3**2), 2 * (q2 * q3 - q0 * q1)],
            [2 * (q1 * q3 - q0 * q2), 2 * (q2 * q3 + q0 * q1), 1 - 2 * (q1**2 + q2**2)],
        ]
    )


class Quaternion:
    identity = staticmethod(lambda: _vector([1.0, 0.0, 0.0, 0.0]))
    normalize = staticmethod(normalize)
    conjugate = staticmethod(conjugate)
    multiply = staticmethod(multiply)
    rotate_vector = staticmethod(rotate_vector)
    from_euler = staticmethod(euler_to_quat)
    to_euler = staticmethod(quat_to_euler)
    to_dcm = staticmethod(quat_to_dcm)

    @staticmethod
    def derivative(q, omega):
        omega_quat = _vector([0.0, omega[0], omega[1], omega[2]])
        return multiply(q, omega_quat) * 0.5
