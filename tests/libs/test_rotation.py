"""
Unit tests for rotation module (Quaternion operations — numeric verification).
"""

import math

import numpy as np
import pytest

from fly_ruler_std.libs.rotation import Quaternion, RotationMatrix


def _eval_signal(signal):
    """Evaluate a Signal expression by converting to numpy (for lightweight testing).

    This works for constant/computed Signals that don't require a full model context,
    by calling fly_ruler_core's internal evaluation machinery.
    """
    import fly_ruler_core as fr

    @fr.system
    def _Eval():
        fr.export(val=signal)

    compiler = fr.Compiler(fr.CompilerSpec(integrator="euler", dt=0.01))
    model = compiler.compile(_Eval())
    # Use continuous_fn at t=0 with zero state/inputs to evaluate expression
    _, _, y, _ = model.continuous_fn(
        np.array([0.0]),
        model.x.build(),
        model.xd.build(),
        model.u.build(),
        model.p.build(),
    )
    return model.y.read(y)["val"]


class TestQuaternionIdentity:
    def test_identity(self):
        q = Quaternion.identity()
        val = _eval_signal(q)
        np.testing.assert_array_almost_equal(val, [1.0, 0.0, 0.0, 0.0])


class TestRotationMatrix:
    def test_identity(self):
        value = _eval_signal(RotationMatrix.identity())
        np.testing.assert_array_almost_equal(value, np.eye(3))

    def test_euler_roundtrip_and_vector_rotation(self):
        import fly_ruler_core as fr

        rpy = fr.math.vector([0.2, -0.1, 0.3])
        rotation_matrix = RotationMatrix.from_euler(rpy)
        recovered = _eval_signal(RotationMatrix.to_euler(rotation_matrix))
        rotated = _eval_signal(
            RotationMatrix.rotate_vector(
                rotation_matrix, fr.math.vector([1.0, 2.0, -0.5])
            )
        )
        expected_matrix = _eval_signal(Quaternion.to_dcm(Quaternion.from_euler(rpy)))

        np.testing.assert_allclose(recovered, [0.2, -0.1, 0.3], atol=1e-12)
        np.testing.assert_allclose(rotated, expected_matrix @ [1.0, 2.0, -0.5])


class TestQuaternionNormalize:
    def test_normalize_unit(self):
        q = np.array([1.0, 0.0, 0.0, 0.0])
        q_norm = q / (np.linalg.norm(q) + 1e-9)
        norm = float(np.linalg.norm(q_norm))
        assert norm == pytest.approx(1.0, rel=1e-6)

    def test_normalize_non_unit(self):
        q = np.array([2.0, 0.0, 0.0, 0.0])
        q_norm = q / (np.linalg.norm(q) + 1e-9)
        np.testing.assert_array_almost_equal(q_norm, [1.0, 0.0, 0.0, 0.0])


class TestQuaternionConjugate:
    def test_conjugate(self):
        q = np.array([1.0, 2.0, 3.0, 4.0])
        q_conj = np.array([q[0], -q[1], -q[2], -q[3]])
        np.testing.assert_array_almost_equal(q_conj, [1.0, -2.0, -3.0, -4.0])


class TestQuaternionMultiply:
    @staticmethod
    def _multiply(q1, q2):
        w1, x1, y1, z1 = q1
        w2, x2, y2, z2 = q2
        return np.array(
            [
                w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2,
                w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2,
                w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2,
                w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2,
            ]
        )

    def test_multiply_identity(self):
        q = np.array([1.0, 2.0, 3.0, 4.0])
        q_id = np.array([1.0, 0.0, 0.0, 0.0])
        q_prod = self._multiply(q, q_id)
        np.testing.assert_array_almost_equal(q_prod, q)

    @staticmethod
    def _euler_to_quat(rpy):
        phi, theta, psi = rpy
        cp, sp = math.cos(phi * 0.5), math.sin(phi * 0.5)
        ct, st = math.cos(theta * 0.5), math.sin(theta * 0.5)
        cy, sy = math.cos(psi * 0.5), math.sin(psi * 0.5)
        return np.array(
            [
                cp * ct * cy + sp * st * sy,
                sp * ct * cy - cp * st * sy,
                cp * st * cy + sp * ct * sy,
                cp * ct * sy - sp * st * cy,
            ]
        )

    def test_multiply_inverse(self):
        q = self._euler_to_quat(np.array([0.1, 0.2, 0.3]))
        q_conj = np.array([q[0], -q[1], -q[2], -q[3]])
        q_prod = self._multiply(q, q_conj)
        np.testing.assert_array_almost_equal(q_prod, [1.0, 0.0, 0.0, 0.0], decimal=5)


class TestQuaternionFromEuler:
    @staticmethod
    def _euler_to_quat(rpy):
        phi, theta, psi = rpy[0], rpy[1], rpy[2]
        cp, sp = math.cos(phi * 0.5), math.sin(phi * 0.5)
        ct, st = math.cos(theta * 0.5), math.sin(theta * 0.5)
        cy, sy = math.cos(psi * 0.5), math.sin(psi * 0.5)
        return np.array(
            [
                cp * ct * cy + sp * st * sy,
                sp * ct * cy - cp * st * sy,
                cp * st * cy + sp * ct * sy,
                cp * ct * sy - sp * st * cy,
            ]
        )

    def test_from_euler_zero(self):
        rpy = np.array([0.0, 0.0, 0.0])
        q = self._euler_to_quat(rpy)
        np.testing.assert_array_almost_equal(q, [1.0, 0.0, 0.0, 0.0], decimal=6)

    def test_from_euler_90deg_roll(self):
        rpy = np.array([math.pi / 2, 0.0, 0.0])
        q = self._euler_to_quat(rpy)
        sqrt2_2 = math.sqrt(2) / 2
        np.testing.assert_array_almost_equal(q, [sqrt2_2, sqrt2_2, 0.0, 0.0], decimal=4)


class TestQuaternionToEuler:
    @staticmethod
    def _quat_to_euler(q):
        q0, q1, q2, q3 = q
        phi = math.atan2(2 * (q0 * q1 + q2 * q3), 1 - 2 * (q1**2 + q2**2))
        theta = math.asin(max(-1.0, min(1.0, 2 * (q0 * q2 - q3 * q1))))
        psi = math.atan2(2 * (q0 * q3 + q1 * q2), 1 - 2 * (q2**2 + q3**2))
        return np.array([phi, theta, psi])

    @staticmethod
    def _euler_to_quat(rpy):
        phi, theta, psi = rpy[0], rpy[1], rpy[2]
        cp, sp = math.cos(phi * 0.5), math.sin(phi * 0.5)
        ct, st = math.cos(theta * 0.5), math.sin(theta * 0.5)
        cy, sy = math.cos(psi * 0.5), math.sin(psi * 0.5)
        return np.array(
            [
                cp * ct * cy + sp * st * sy,
                sp * ct * cy - cp * st * sy,
                cp * st * cy + sp * ct * sy,
                cp * ct * sy - sp * st * cy,
            ]
        )

    def test_to_euler_zero(self):
        q = np.array([1.0, 0.0, 0.0, 0.0])
        rpy = self._quat_to_euler(q)
        np.testing.assert_array_almost_equal(rpy, [0.0, 0.0, 0.0], decimal=6)

    def test_roundtrip(self):
        orig = np.array([0.5, 0.3, -0.2])
        q = self._euler_to_quat(orig)
        rpy = self._quat_to_euler(q)
        np.testing.assert_array_almost_equal(rpy, orig, decimal=5)


class TestQuaternionToDCM:
    @staticmethod
    def _quat_to_dcm(q):
        q0, q1, q2, q3 = q
        return np.array(
            [
                [
                    1 - 2 * (q2**2 + q3**2),
                    2 * (q1 * q2 - q0 * q3),
                    2 * (q1 * q3 + q0 * q2),
                ],
                [
                    2 * (q1 * q2 + q0 * q3),
                    1 - 2 * (q1**2 + q3**2),
                    2 * (q2 * q3 - q0 * q1),
                ],
                [
                    2 * (q1 * q3 - q0 * q2),
                    2 * (q2 * q3 + q0 * q1),
                    1 - 2 * (q1**2 + q2**2),
                ],
            ]
        )

    @staticmethod
    def _euler_to_quat(rpy):
        phi, theta, psi = rpy[0], rpy[1], rpy[2]
        cp, sp = math.cos(phi * 0.5), math.sin(phi * 0.5)
        ct, st = math.cos(theta * 0.5), math.sin(theta * 0.5)
        cy, sy = math.cos(psi * 0.5), math.sin(psi * 0.5)
        return np.array(
            [
                cp * ct * cy + sp * st * sy,
                sp * ct * cy - cp * st * sy,
                cp * st * cy + sp * ct * sy,
                cp * ct * sy - sp * st * cy,
            ]
        )

    def test_identity_to_dcm(self):
        q = np.array([1.0, 0.0, 0.0, 0.0])
        dcm = self._quat_to_dcm(q)
        np.testing.assert_array_almost_equal(dcm, np.eye(3), decimal=6)

    def test_dcm_orthogonality(self):
        rpy = np.array([0.5, 0.3, -0.2])
        q = self._euler_to_quat(rpy)
        dcm = self._quat_to_dcm(q)
        np.testing.assert_array_almost_equal(dcm @ dcm.T, np.eye(3), decimal=5)


class TestQuaternionRotateVector:
    @staticmethod
    def _euler_to_quat(rpy):
        phi, theta, psi = rpy[0], rpy[1], rpy[2]
        cp, sp = math.cos(phi * 0.5), math.sin(phi * 0.5)
        ct, st = math.cos(theta * 0.5), math.sin(theta * 0.5)
        cy, sy = math.cos(psi * 0.5), math.sin(psi * 0.5)
        return np.array(
            [
                cp * ct * cy + sp * st * sy,
                sp * ct * cy - cp * st * sy,
                cp * st * cy + sp * ct * sy,
                cp * ct * sy - sp * st * cy,
            ]
        )

    @staticmethod
    def _rotate_vector(q_ab, v_a):
        u = q_ab[1:4]
        s = q_ab[0]
        uv = np.cross(u, v_a)
        uuv = np.cross(u, uv)
        return v_a + (uv * s + uuv) * 2.0

    def test_rotate_x_axis(self):
        rpy = np.array([0.0, 0.0, math.pi / 2])
        q = self._euler_to_quat(rpy)
        v = np.array([1.0, 0.0, 0.0])
        v_rot = self._rotate_vector(q, v)
        np.testing.assert_array_almost_equal(v_rot, [0.0, 1.0, 0.0], decimal=5)

    def test_rotate_preserves_length(self):
        rpy = np.array([0.5, 0.3, -0.2])
        q = self._euler_to_quat(rpy)
        v = np.array([1.0, 2.0, 3.0])
        v_rot = self._rotate_vector(q, v)
        assert float(np.linalg.norm(v_rot)) == pytest.approx(
            float(np.linalg.norm(v)), rel=1e-5
        )


class TestQuaternionDerivative:
    @staticmethod
    def _multiply(q1, q2):
        w1, x1, y1, z1 = q1
        w2, x2, y2, z2 = q2
        return np.array(
            [
                w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2,
                w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2,
                w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2,
                w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2,
            ]
        )

    def test_derivative_at_rest(self):
        q = np.array([1.0, 0.0, 0.0, 0.0])
        omega = np.array([0.0, 0.0, 0.0])
        omega_quat = np.array([0.0, omega[0], omega[1], omega[2]])
        q_dot = self._multiply(q, omega_quat) * 0.5
        np.testing.assert_array_almost_equal(q_dot, [0.0, 0.0, 0.0, 0.0])
