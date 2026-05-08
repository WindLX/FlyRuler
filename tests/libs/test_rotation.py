"""
Unit tests for rotation module (Quaternion operations).
"""

import math

import numpy as np
import pytest

from fly_ruler_std.backends import NumpyBackend
from fly_ruler_std.libs.rotation import Quaternion


class TestQuaternionIdentity:
    """Tests for quaternion identity operation."""

    def test_identity(self):
        """Test identity quaternion creation."""
        q = Quaternion.identity(NumpyBackend)
        np.testing.assert_array_almost_equal(np.array(q), [1.0, 0.0, 0.0, 0.0])


class TestQuaternionNormalize:
    """Tests for quaternion normalization."""

    def test_normalize_unit_quaternion(self):
        """Test normalizing a unit quaternion."""
        q = NumpyBackend.vector([1.0, 0.0, 0.0, 0.0])
        q_norm = Quaternion.normalize(NumpyBackend, q)
        norm = float(NumpyBackend.norm(q_norm))
        assert norm == pytest.approx(1.0, rel=1e-6)

    def test_normalize_non_unit(self):
        """Test normalizing a non-unit quaternion."""
        # [2, 0, 0, 0] has norm 2, should become [1, 0, 0, 0]
        q = NumpyBackend.vector([2.0, 0.0, 0.0, 0.0])
        q_norm = Quaternion.normalize(NumpyBackend, q)
        np.testing.assert_array_almost_equal(np.array(q_norm), [1.0, 0.0, 0.0, 0.0])


class TestQuaternionConjugate:
    """Tests for quaternion conjugate."""

    def test_conjugate(self):
        """Test quaternion conjugate."""
        q = NumpyBackend.vector([1.0, 2.0, 3.0, 4.0])
        q_conj = Quaternion.conjugate(NumpyBackend, q)
        np.testing.assert_array_almost_equal(np.array(q_conj), [1.0, -2.0, -3.0, -4.0])


class TestQuaternionMultiply:
    """Tests for quaternion multiplication."""

    def test_multiply_identity(self):
        """Test multiplying by identity quaternion."""
        q = NumpyBackend.vector([1.0, 2.0, 3.0, 4.0])
        q_id = Quaternion.identity(NumpyBackend)
        q_prod = Quaternion.multiply(NumpyBackend, q, q_id)
        np.testing.assert_array_almost_equal(np.array(q_prod), np.array(q))

    def test_multiply_inverse(self):
        """Test that q * q_conj = identity."""
        q = Quaternion.from_euler(NumpyBackend, NumpyBackend.vector([0.1, 0.2, 0.3]))
        q_conj = Quaternion.conjugate(NumpyBackend, q)
        q_prod = Quaternion.multiply(NumpyBackend, q, q_conj)
        # Should be identity (or very close due to numerical precision)
        np.testing.assert_array_almost_equal(
            np.array(q_prod), [1.0, 0.0, 0.0, 0.0], decimal=5
        )


class TestQuaternionFromEuler:
    """Tests for quaternion from Euler angles."""

    def test_from_euler_zero(self):
        """Test from Euler [0, 0, 0] gives identity."""
        rpy = NumpyBackend.vector([0.0, 0.0, 0.0])
        q = Quaternion.from_euler(NumpyBackend, rpy)
        np.testing.assert_array_almost_equal(
            np.array(q), [1.0, 0.0, 0.0, 0.0], decimal=6
        )

    def test_from_euler_90deg_roll(self):
        """Test 90 degree roll rotation."""
        # 90 deg roll = 90 deg around X axis
        rpy = NumpyBackend.vector([math.pi / 2, 0.0, 0.0])
        q = Quaternion.from_euler(NumpyBackend, rpy)
        # cos(45deg) = sin(45deg) = sqrt(2)/2 ≈ 0.7071
        sqrt2_2 = math.sqrt(2) / 2
        expected = [sqrt2_2, sqrt2_2, 0.0, 0.0]
        np.testing.assert_array_almost_equal(np.array(q), expected, decimal=4)


class TestQuaternionToEuler:
    """Tests for quaternion to Euler angles."""

    def test_to_euler_zero(self):
        """Test identity quaternion to Euler."""
        q = Quaternion.identity(NumpyBackend)
        rpy = Quaternion.to_euler(NumpyBackend, q)
        np.testing.assert_array_almost_equal(np.array(rpy), [0.0, 0.0, 0.0], decimal=6)

    def test_roundtrip(self):
        """Test euler -> quat -> euler roundtrip."""
        original_rpy = NumpyBackend.vector([0.5, 0.3, -0.2])
        q = Quaternion.from_euler(NumpyBackend, original_rpy)
        recovered_rpy = Quaternion.to_euler(NumpyBackend, q)
        np.testing.assert_array_almost_equal(
            np.array(recovered_rpy), np.array(original_rpy), decimal=5
        )


class TestQuaternionToDCM:
    """Tests for quaternion to Direction Cosine Matrix."""

    def test_identity_to_dcm(self):
        """Test identity quaternion gives identity matrix."""
        q = Quaternion.identity(NumpyBackend)
        dcm = Quaternion.to_dcm(NumpyBackend, q)
        np.testing.assert_array_almost_equal(np.array(dcm), np.eye(3), decimal=6)

    def test_dcm_orthogonality(self):
        """Test DCM is orthogonal (DCM @ DCM.T = I)."""
        rpy = NumpyBackend.vector([0.5, 0.3, -0.2])
        q = Quaternion.from_euler(NumpyBackend, rpy)
        dcm = Quaternion.to_dcm(NumpyBackend, q)
        dcm_np = np.array(dcm)
        identity = dcm_np @ dcm_np.T
        np.testing.assert_array_almost_equal(identity, np.eye(3), decimal=5)


class TestQuaternionRotateVector:
    """Tests for vector rotation using quaternions."""

    def test_rotate_x_axis(self):
        """Test rotating [1, 0, 0] by 90 deg around Z."""
        # 90 deg around Z should map [1, 0, 0] to [0, 1, 0]
        rpy = NumpyBackend.vector([0.0, 0.0, math.pi / 2])  # yaw = 90 deg
        q = Quaternion.from_euler(NumpyBackend, rpy)
        v = NumpyBackend.vector([1.0, 0.0, 0.0])
        v_rot = Quaternion.rotate_vector(NumpyBackend, q, v)
        np.testing.assert_array_almost_equal(
            np.array(v_rot), [0.0, 1.0, 0.0], decimal=5
        )

    def test_rotate_y_axis(self):
        """Test rotating [0, 1, 0] by 90 deg around Z."""
        # 90 deg around Z should map [0, 1, 0] to [-1, 0, 0]
        rpy = NumpyBackend.vector([0.0, 0.0, math.pi / 2])
        q = Quaternion.from_euler(NumpyBackend, rpy)
        v = NumpyBackend.vector([0.0, 1.0, 0.0])
        v_rot = Quaternion.rotate_vector(NumpyBackend, q, v)
        np.testing.assert_array_almost_equal(
            np.array(v_rot), [-1.0, 0.0, 0.0], decimal=5
        )

    def test_rotate_preserves_length(self):
        """Test that rotation preserves vector magnitude."""
        rpy = NumpyBackend.vector([0.5, 0.3, -0.2])
        q = Quaternion.from_euler(NumpyBackend, rpy)
        v = NumpyBackend.vector([1.0, 2.0, 3.0])
        v_rot = Quaternion.rotate_vector(NumpyBackend, q, v)
        original_norm = float(NumpyBackend.norm(v))
        rotated_norm = float(NumpyBackend.norm(v_rot))
        assert rotated_norm == pytest.approx(original_norm, rel=1e-5)


class TestQuaternionDerivative:
    """Tests for quaternion derivative."""

    def test_derivative_at_rest(self):
        """Test derivative when angular velocity is zero."""
        q = Quaternion.identity(NumpyBackend)
        omega = NumpyBackend.vector([0.0, 0.0, 0.0])
        q_dot = Quaternion.derivative(NumpyBackend, q, omega)
        np.testing.assert_array_almost_equal(np.array(q_dot), [0.0, 0.0, 0.0, 0.0])


class TestQuaternionRotationType:
    """Tests for RotationType enum."""

    def test_rotation_types(self):
        """Test that all rotation types exist."""
        from fly_ruler_std.libs.rotation import RotationType

        assert RotationType.QUATERNION.value == "quat"
        assert RotationType.DCM.value == "dcm"
        assert RotationType.EULER.value == "euler"
