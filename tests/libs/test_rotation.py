"""
Unit tests for rotation module (Quaternion operations — expression-level).
"""

import math

import numpy as np
import pytest

from fly_ruler_std.backends import NumpyBackend
from fly_ruler_std.numeric.rotation import Quaternion


class TestQuaternionIdentity:
    def test_identity(self):
        q = Quaternion.identity()
        np.testing.assert_array_almost_equal(np.array(q), [1.0, 0.0, 0.0, 0.0])


class TestQuaternionNormalize:
    def test_normalize_unit(self):
        q = NumpyBackend.vector([1.0, 0.0, 0.0, 0.0])
        q_norm = Quaternion.normalize(q)
        norm = float(NumpyBackend.norm(q_norm))
        assert norm == pytest.approx(1.0, rel=1e-6)

    def test_normalize_non_unit(self):
        q = NumpyBackend.vector([2.0, 0.0, 0.0, 0.0])
        q_norm = Quaternion.normalize(q)
        np.testing.assert_array_almost_equal(np.array(q_norm), [1.0, 0.0, 0.0, 0.0])


class TestQuaternionConjugate:
    def test_conjugate(self):
        q = NumpyBackend.vector([1.0, 2.0, 3.0, 4.0])
        q_conj = Quaternion.conjugate(q)
        np.testing.assert_array_almost_equal(np.array(q_conj), [1.0, -2.0, -3.0, -4.0])


class TestQuaternionMultiply:
    def test_multiply_identity(self):
        q = NumpyBackend.vector([1.0, 2.0, 3.0, 4.0])
        q_id = Quaternion.identity()
        q_prod = Quaternion.multiply(q, q_id)
        np.testing.assert_array_almost_equal(np.array(q_prod), np.array(q))

    def test_multiply_inverse(self):
        q = Quaternion.from_euler(NumpyBackend.vector([0.1, 0.2, 0.3]))
        q_conj = Quaternion.conjugate(q)
        q_prod = Quaternion.multiply(q, q_conj)
        np.testing.assert_array_almost_equal(
            np.array(q_prod), [1.0, 0.0, 0.0, 0.0], decimal=5
        )


class TestQuaternionFromEuler:
    def test_from_euler_zero(self):
        rpy = NumpyBackend.vector([0.0, 0.0, 0.0])
        q = Quaternion.from_euler(rpy)
        np.testing.assert_array_almost_equal(
            np.array(q), [1.0, 0.0, 0.0, 0.0], decimal=6
        )

    def test_from_euler_90deg_roll(self):
        rpy = NumpyBackend.vector([math.pi / 2, 0.0, 0.0])
        q = Quaternion.from_euler(rpy)
        sqrt2_2 = math.sqrt(2) / 2
        np.testing.assert_array_almost_equal(
            np.array(q), [sqrt2_2, sqrt2_2, 0.0, 0.0], decimal=4
        )


class TestQuaternionToEuler:
    def test_to_euler_zero(self):
        q = Quaternion.identity()
        rpy = Quaternion.to_euler(q)
        np.testing.assert_array_almost_equal(np.array(rpy), [0.0, 0.0, 0.0], decimal=6)

    def test_roundtrip(self):
        orig = NumpyBackend.vector([0.5, 0.3, -0.2])
        q = Quaternion.from_euler(orig)
        rpy = Quaternion.to_euler(q)
        np.testing.assert_array_almost_equal(np.array(rpy), np.array(orig), decimal=5)


class TestQuaternionToDCM:
    def test_identity_to_dcm(self):
        q = Quaternion.identity()
        dcm = Quaternion.to_dcm(q)
        np.testing.assert_array_almost_equal(np.array(dcm), np.eye(3), decimal=6)

    def test_dcm_orthogonality(self):
        rpy = NumpyBackend.vector([0.5, 0.3, -0.2])
        q = Quaternion.from_euler(rpy)
        dcm_np = np.array(Quaternion.to_dcm(q))
        np.testing.assert_array_almost_equal(dcm_np @ dcm_np.T, np.eye(3), decimal=5)


class TestQuaternionRotateVector:
    def test_rotate_x_axis(self):
        rpy = NumpyBackend.vector([0.0, 0.0, math.pi / 2])
        q = Quaternion.from_euler(rpy)
        v = NumpyBackend.vector([1.0, 0.0, 0.0])
        v_rot = Quaternion.rotate_vector(q, v)
        np.testing.assert_array_almost_equal(
            np.array(v_rot), [0.0, 1.0, 0.0], decimal=5
        )

    def test_rotate_preserves_length(self):
        rpy = NumpyBackend.vector([0.5, 0.3, -0.2])
        q = Quaternion.from_euler(rpy)
        v = NumpyBackend.vector([1.0, 2.0, 3.0])
        v_rot = Quaternion.rotate_vector(q, v)
        assert float(NumpyBackend.norm(v_rot)) == pytest.approx(
            float(NumpyBackend.norm(v)), rel=1e-5
        )


class TestQuaternionDerivative:
    def test_derivative_at_rest(self):
        q = Quaternion.identity()
        omega = NumpyBackend.vector([0.0, 0.0, 0.0])
        q_dot = Quaternion.derivative(q, omega)
        np.testing.assert_array_almost_equal(np.array(q_dot), [0.0, 0.0, 0.0, 0.0])
