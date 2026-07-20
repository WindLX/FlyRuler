"""Signal-first quaternion and rotation-matrix utilities.

All functions construct FlyRuler Signal expressions and are intended for use
inside ``@fr.block`` declarations. Quaternion storage is scalar-first
``[w, x, y, z]``.
"""

from __future__ import annotations

import fly_ruler_core as fr
from fly_ruler_core import Signal


def normalize(q: Signal) -> Signal:
    """Normalize a nonzero quaternion to unit length.

    A zero quaternion has no physical orientation and is intentionally not
    assigned a silent fallback value.
    """
    return q / fr.math.norm(q)


def conjugate(q: Signal) -> Signal:
    """Quaternion conjugate: [w, -x, -y, -z]."""
    return fr.math.vector([q[0], -q[1], -q[2], -q[3]])


def multiply(q1: Signal, q2: Signal) -> Signal:
    """Hamilton product: q1 ⊗ q2."""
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


def rotate_vector(q_ab: Signal, v_a: Signal) -> Signal:
    """
    Rotate vector *v_a* from frame A to frame B using quaternion *q_ab*.

    v_b = q_ab ⊗ [0, v_a] ⊗ q_ab^*
    """
    u: Signal = q_ab[1:4]
    s: Signal = q_ab[0]
    uv: Signal = fr.math.cross(u, v_a)
    uuv: Signal = fr.math.cross(u, uv)
    return v_a + (uv * s + uuv) * 2.0


def euler_to_quat(rpy: Signal) -> Signal:
    """Roll-Pitch-Yaw (rad) → quaternion (scalar-first)."""
    phi, theta, psi = rpy[0], rpy[1], rpy[2]
    cp: Signal = fr.math.cos(phi * 0.5)
    sp: Signal = fr.math.sin(phi * 0.5)
    ct: Signal = fr.math.cos(theta * 0.5)
    st: Signal = fr.math.sin(theta * 0.5)
    cy: Signal = fr.math.cos(psi * 0.5)
    sy: Signal = fr.math.sin(psi * 0.5)
    return fr.math.vector(
        [
            cp * ct * cy + sp * st * sy,
            sp * ct * cy - cp * st * sy,
            cp * st * cy + sp * ct * sy,
            cp * ct * sy - sp * st * cy,
        ]
    )


def quat_to_euler(q: Signal) -> Signal:
    """Quaternion (scalar-first) → Roll-Pitch-Yaw (rad).

    Euler coordinates have an unavoidable singular Jacobian at pitch ±π/2.
    Use the quaternion or DCM directly in gradient-based algorithms.
    """
    q0, q1, q2, q3 = q[0], q[1], q[2], q[3]
    phi: Signal = fr.math.atan2(2 * (q0 * q1 + q2 * q3), 1 - 2 * (q1**2 + q2**2))
    theta: Signal = fr.math.asin(fr.math.clip(2 * (q0 * q2 - q3 * q1), -1.0, 1.0))
    psi: Signal = fr.math.atan2(2 * (q0 * q3 + q1 * q2), 1 - 2 * (q2**2 + q3**2))
    return fr.math.vector([phi, theta, psi])


def quat_to_dcm(q: Signal) -> Signal:
    """Quaternion (scalar-first) → Direction Cosine Matrix (3×3)."""
    q0, q1, q2, q3 = q[0], q[1], q[2], q[3]
    return fr.math.matrix(
        [
            [1 - 2 * (q2**2 + q3**2), 2 * (q1 * q2 - q0 * q3), 2 * (q1 * q3 + q0 * q2)],
            [2 * (q1 * q2 + q0 * q3), 1 - 2 * (q1**2 + q3**2), 2 * (q2 * q3 - q0 * q1)],
            [2 * (q1 * q3 - q0 * q2), 2 * (q2 * q3 + q0 * q1), 1 - 2 * (q1**2 + q2**2)],
        ]
    )


class Quaternion:
    """Quaternion operations as static methods (for use inside @fr.block)."""

    identity = staticmethod(lambda: fr.math.vector([1.0, 0.0, 0.0, 0.0]))
    normalize = staticmethod(normalize)
    conjugate = staticmethod(conjugate)
    multiply = staticmethod(multiply)
    rotate_vector = staticmethod(rotate_vector)
    from_euler = staticmethod(euler_to_quat)
    to_euler = staticmethod(quat_to_euler)
    to_dcm = staticmethod(quat_to_dcm)

    @staticmethod
    def derivative(q: Signal, omega: Signal) -> Signal:
        """
        Quaternion kinematics.

        q̇ = 0.5 * q ⊗ [0, ω]

        Args:
            q: Current quaternion (scalar-first).
            omega: Angular velocity in body frame (3,)。

        Returns:
            Quaternion derivative。
        """
        omega_quat: Signal = fr.math.vector([0.0, omega[0], omega[1], omega[2]])
        return multiply(q, omega_quat) * 0.5


def euler_to_matrix(rpy: Signal) -> Signal:
    """Roll-Pitch-Yaw (rad) to a body-to-NED rotation matrix."""
    phi, theta, psi = rpy[0], rpy[1], rpy[2]
    cp, sp = fr.math.cos(phi), fr.math.sin(phi)
    ct, st = fr.math.cos(theta), fr.math.sin(theta)
    cy, sy = fr.math.cos(psi), fr.math.sin(psi)
    return fr.math.matrix(
        [
            [ct * cy, sp * st * cy - cp * sy, cp * st * cy + sp * sy],
            [ct * sy, sp * st * sy + cp * cy, cp * st * sy - sp * cy],
            [-st, sp * ct, cp * ct],
        ]
    )


def matrix_to_euler(rotation_matrix: Signal) -> Signal:
    """Body-to-NED rotation matrix to Roll-Pitch-Yaw angles (rad).

    Euler coordinates have an unavoidable singular Jacobian at pitch ±π/2.
    """
    flat = fr.math.reshape(rotation_matrix, (9,))
    phi = fr.math.atan2(flat[7], flat[8])
    theta = fr.math.asin(fr.math.clip(-flat[6], -1.0, 1.0))
    psi = fr.math.atan2(flat[3], flat[0])
    return fr.math.vector([phi, theta, psi])


def matrix_rotate_vector(rotation_matrix: Signal, vector: Signal) -> Signal:
    """Rotate a vector with a body-to-NED rotation matrix."""
    return rotation_matrix @ vector


class RotationMatrix:
    """Rotation-matrix operations for use inside ``@fr.block`` declarations."""

    identity = staticmethod(
        lambda: fr.math.matrix([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]])
    )
    from_euler = staticmethod(euler_to_matrix)
    to_euler = staticmethod(matrix_to_euler)
    rotate_vector = staticmethod(matrix_rotate_vector)
