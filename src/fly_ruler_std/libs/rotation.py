"""Signal-first quaternion utilities.

All functions construct FlyRuler Signal expressions and are intended for use
inside ``@fr.block`` declarations. Quaternion storage is scalar-first
``[w, x, y, z]``.
"""

from __future__ import annotations

import fly_ruler_core as fr


def normalize(q):
    return q / (fr.math.norm(q) + 1e-9)


def conjugate(q):
    return fr.math.vector([q[0], -q[1], -q[2], -q[3]])


def multiply(q1, q2):
    w1, x1, y1, z1 = q1[0], q1[1], q1[2], q1[3]
    w2, x2, y2, z2 = q2[0], q2[1], q2[2], q2[3]
    return fr.math.vector(
        [
            w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2,
            w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2,
            w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2,
            w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2,
        ]
    )


def rotate_vector(q_ab, v_a):
    u = q_ab[1:4]
    s = q_ab[0]
    uv = fr.math.cross(u, v_a)
    uuv = fr.math.cross(u, uv)
    return v_a + (uv * s + uuv) * 2.0


def euler_to_quat(rpy):
    phi, theta, psi = rpy[0], rpy[1], rpy[2]
    cp, sp = fr.math.cos(phi * 0.5), fr.math.sin(phi * 0.5)
    ct, st = fr.math.cos(theta * 0.5), fr.math.sin(theta * 0.5)
    cy, sy = fr.math.cos(psi * 0.5), fr.math.sin(psi * 0.5)
    return fr.math.vector(
        [
            cp * ct * cy + sp * st * sy,
            sp * ct * cy - cp * st * sy,
            cp * st * cy + sp * ct * sy,
            cp * ct * sy - sp * st * cy,
        ]
    )


def quat_to_euler(q):
    q0, q1, q2, q3 = q[0], q[1], q[2], q[3]
    phi = fr.math.atan2(2 * (q0 * q1 + q2 * q3), 1 - 2 * (q1**2 + q2**2))
    theta = fr.math.asin(fr.math.clip(2 * (q0 * q2 - q3 * q1), -1.0, 1.0))
    psi = fr.math.atan2(2 * (q0 * q3 + q1 * q2), 1 - 2 * (q2**2 + q3**2))
    return fr.math.vector([phi, theta, psi])


def quat_to_dcm(q):
    q0, q1, q2, q3 = q[0], q[1], q[2], q[3]
    return fr.math.matrix(
        [
            [1 - 2 * (q2**2 + q3**2), 2 * (q1 * q2 - q0 * q3), 2 * (q1 * q3 + q0 * q2)],
            [2 * (q1 * q2 + q0 * q3), 1 - 2 * (q1**2 + q3**2), 2 * (q2 * q3 - q0 * q1)],
            [2 * (q1 * q3 - q0 * q2), 2 * (q2 * q3 + q0 * q1), 1 - 2 * (q1**2 + q2**2)],
        ]
    )


class Quaternion:
    identity = staticmethod(lambda: fr.math.vector([1.0, 0.0, 0.0, 0.0]))
    normalize = staticmethod(normalize)
    conjugate = staticmethod(conjugate)
    multiply = staticmethod(multiply)
    rotate_vector = staticmethod(rotate_vector)
    from_euler = staticmethod(euler_to_quat)
    to_euler = staticmethod(quat_to_euler)
    to_dcm = staticmethod(quat_to_dcm)

    @staticmethod
    def derivative(q, omega):
        omega_quat = fr.math.vector([0.0, omega[0], omega[1], omega[2]])
        return multiply(q, omega_quat) * 0.5
