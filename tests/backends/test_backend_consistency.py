"""
Consistency tests for all backends.

These tests verify that NumPy, CasADi, and JAX backends produce
consistent results for the same operations.
"""

import math

import numpy as np
import pytest

from fly_ruler_std.backends import JAXBackend, NumpyBackend

jax_available = JAXBackend is not None

pytestmark = pytest.mark.skipif(not jax_available, reason="JAX is not installed")


def to_numpy(x):
    """Convert any backend result to numpy for comparison."""
    if hasattr(x, "__array__"):
        return np.asarray(x)
    return np.array(x)


class TestBackendConsistencyCreation:
    """Test that all backends create tensors consistently."""

    @pytest.mark.parametrize("backend", [NumpyBackend, JAXBackend])
    def test_scalar_consistency(self, backend):
        """Test scalar creation consistency."""
        result = to_numpy(backend.scalar(3.14))
        expected = to_numpy(NumpyBackend.scalar(3.14))
        np.testing.assert_allclose(result, expected)

    @pytest.mark.parametrize("backend", [NumpyBackend, JAXBackend])
    def test_vector_consistency(self, backend):
        """Test vector creation consistency."""
        result = to_numpy(backend.vector([1.0, 2.0, 3.0]))
        expected = to_numpy(NumpyBackend.vector([1.0, 2.0, 3.0]))
        np.testing.assert_allclose(result, expected)

    @pytest.mark.parametrize("backend", [NumpyBackend, JAXBackend])
    def test_matrix_consistency(self, backend):
        """Test matrix creation consistency."""
        result = to_numpy(backend.matrix([[1.0, 2.0], [3.0, 4.0]]))
        expected = to_numpy(NumpyBackend.matrix([[1.0, 2.0], [3.0, 4.0]]))
        np.testing.assert_allclose(result, expected)

    @pytest.mark.parametrize("backend", [NumpyBackend, JAXBackend])
    def test_zeros_consistency(self, backend):
        """Test zeros creation consistency."""
        result = to_numpy(backend.zeros((3, 4)))
        expected = to_numpy(NumpyBackend.zeros((3, 4)))
        np.testing.assert_allclose(result, expected)

    @pytest.mark.parametrize("backend", [NumpyBackend, JAXBackend])
    def test_ones_consistency(self, backend):
        """Test ones creation consistency."""
        result = to_numpy(backend.ones((2, 3)))
        expected = to_numpy(NumpyBackend.ones((2, 3)))
        np.testing.assert_allclose(result, expected)

    @pytest.mark.parametrize("backend", [NumpyBackend, JAXBackend])
    def test_eye_consistency(self, backend):
        """Test eye creation consistency."""
        result = to_numpy(backend.eye(3))
        expected = to_numpy(NumpyBackend.eye(3))
        np.testing.assert_allclose(result, expected)


class TestBackendConsistencyTrigonometric:
    """Test trigonometric function consistency across backends."""

    @pytest.mark.parametrize("backend", [NumpyBackend, JAXBackend])
    def test_sin_consistency(self, backend):
        """Test sin consistency."""
        x = backend.vector([0.0, math.pi / 6, math.pi / 4, math.pi / 2])
        result = to_numpy(backend.sin(x))
        expected = to_numpy(
            NumpyBackend.sin(
                NumpyBackend.vector([0.0, math.pi / 6, math.pi / 4, math.pi / 2])
            )
        )
        np.testing.assert_allclose(result, expected, rtol=1e-6)

    @pytest.mark.parametrize("backend", [NumpyBackend, JAXBackend])
    def test_cos_consistency(self, backend):
        """Test cos consistency."""
        x = backend.vector([0.0, math.pi / 6, math.pi / 4, math.pi / 2])
        result = to_numpy(backend.cos(x))
        expected = to_numpy(
            NumpyBackend.cos(
                NumpyBackend.vector([0.0, math.pi / 6, math.pi / 4, math.pi / 2])
            )
        )
        # Use atol for values near zero (cos(pi/2) ≈ 0)
        np.testing.assert_allclose(result, expected, rtol=1e-5, atol=1e-6)

    @pytest.mark.parametrize("backend", [NumpyBackend, JAXBackend])
    def test_tan_consistency(self, backend):
        """Test tan consistency."""
        x = backend.vector([0.0, math.pi / 6, math.pi / 4])
        result = to_numpy(backend.tan(x))
        expected = to_numpy(
            NumpyBackend.tan(NumpyBackend.vector([0.0, math.pi / 6, math.pi / 4]))
        )
        np.testing.assert_allclose(result, expected, rtol=1e-6)

    @pytest.mark.parametrize("backend", [NumpyBackend, JAXBackend])
    def test_atan2_consistency(self, backend):
        """Test atan2 consistency."""
        y = backend.vector([1.0, 1.0, -1.0])
        x = backend.vector([1.0, -1.0, 1.0])
        result = to_numpy(backend.atan2(y, x))
        expected = to_numpy(
            NumpyBackend.atan2(
                NumpyBackend.vector([1.0, 1.0, -1.0]),
                NumpyBackend.vector([1.0, -1.0, 1.0]),
            )
        )
        np.testing.assert_allclose(result, expected, rtol=1e-6)


class TestBackendConsistencyExponential:
    """Test exponential function consistency across backends."""

    @pytest.mark.parametrize("backend", [NumpyBackend, JAXBackend])
    def test_exp_consistency(self, backend):
        """Test exp consistency."""
        x = backend.vector([0.0, 1.0, 2.0])
        result = to_numpy(backend.exp(x))
        expected = to_numpy(NumpyBackend.exp(NumpyBackend.vector([0.0, 1.0, 2.0])))
        np.testing.assert_allclose(result, expected, rtol=1e-6)

    @pytest.mark.parametrize("backend", [NumpyBackend, JAXBackend])
    def test_log_consistency(self, backend):
        """Test log consistency."""
        x = backend.vector([1.0, math.e, math.e**2])
        result = to_numpy(backend.log(x))
        expected = to_numpy(
            NumpyBackend.log(NumpyBackend.vector([1.0, math.e, math.e**2]))
        )
        np.testing.assert_allclose(result, expected, rtol=1e-6)

    @pytest.mark.parametrize("backend", [NumpyBackend, JAXBackend])
    def test_sqrt_consistency(self, backend):
        """Test sqrt consistency."""
        x = backend.vector([1.0, 4.0, 9.0, 16.0])
        result = to_numpy(backend.sqrt(x))
        expected = to_numpy(
            NumpyBackend.sqrt(NumpyBackend.vector([1.0, 4.0, 9.0, 16.0]))
        )
        np.testing.assert_allclose(result, expected, rtol=1e-6)


class TestBackendConsistencyLinearAlgebra:
    """Test linear algebra consistency across backends."""

    @pytest.mark.parametrize("backend", [NumpyBackend, JAXBackend])
    def test_matmul_consistency(self, backend):
        """Test matrix multiplication consistency."""
        a = backend.matrix([[1.0, 2.0], [3.0, 4.0]])
        b = backend.matrix([[5.0, 6.0], [7.0, 8.0]])
        result = to_numpy(backend.matmul(a, b))
        expected = to_numpy(
            NumpyBackend.matmul(
                NumpyBackend.matrix([[1.0, 2.0], [3.0, 4.0]]),
                NumpyBackend.matrix([[5.0, 6.0], [7.0, 8.0]]),
            )
        )
        np.testing.assert_allclose(result, expected, rtol=1e-6)

    @pytest.mark.parametrize("backend", [NumpyBackend, JAXBackend])
    def test_transpose_consistency(self, backend):
        """Test transpose consistency."""
        a = backend.matrix([[1.0, 2.0, 3.0], [4.0, 5.0, 6.0]])
        result = to_numpy(backend.transpose(a))
        expected = to_numpy(
            NumpyBackend.transpose(
                NumpyBackend.matrix([[1.0, 2.0, 3.0], [4.0, 5.0, 6.0]])
            )
        )
        np.testing.assert_allclose(result, expected, rtol=1e-6)

    @pytest.mark.parametrize("backend", [NumpyBackend, JAXBackend])
    def test_dot_consistency(self, backend):
        """Test dot product consistency."""
        a = backend.vector([1.0, 2.0, 3.0])
        b = backend.vector([4.0, 5.0, 6.0])
        result = to_numpy(backend.dot(a, b))
        expected = to_numpy(
            NumpyBackend.dot(
                NumpyBackend.vector([1.0, 2.0, 3.0]),
                NumpyBackend.vector([4.0, 5.0, 6.0]),
            )
        )
        np.testing.assert_allclose(result, expected, rtol=1e-6)

    @pytest.mark.parametrize("backend", [NumpyBackend, JAXBackend])
    def test_cross_consistency(self, backend):
        """Test cross product consistency."""
        a = backend.vector([1.0, 0.0, 0.0])
        b = backend.vector([0.0, 1.0, 0.0])
        result = to_numpy(backend.cross(a, b))
        expected = to_numpy(
            NumpyBackend.cross(
                NumpyBackend.vector([1.0, 0.0, 0.0]),
                NumpyBackend.vector([0.0, 1.0, 0.0]),
            )
        )
        np.testing.assert_allclose(result, expected, rtol=1e-6)

    @pytest.mark.parametrize("backend", [NumpyBackend, JAXBackend])
    def test_norm_consistency(self, backend):
        """Test norm consistency."""
        a = backend.vector([3.0, 4.0])
        result = to_numpy(backend.norm(a))
        expected = to_numpy(NumpyBackend.norm(NumpyBackend.vector([3.0, 4.0])))
        np.testing.assert_allclose(result, expected, rtol=1e-6)

    @pytest.mark.parametrize("backend", [NumpyBackend, JAXBackend])
    def test_inv_consistency(self, backend):
        """Test matrix inverse consistency."""
        a = backend.matrix([[1.0, 2.0], [3.0, 4.0]])
        result = to_numpy(backend.inv(a))
        expected = to_numpy(
            NumpyBackend.inv(NumpyBackend.matrix([[1.0, 2.0], [3.0, 4.0]]))
        )
        np.testing.assert_allclose(result, expected, rtol=1e-6)

    @pytest.mark.parametrize("backend", [NumpyBackend, JAXBackend])
    def test_det_consistency(self, backend):
        """Test determinant consistency."""
        a = backend.matrix([[1.0, 2.0], [3.0, 4.0]])
        result = to_numpy(backend.det(a))
        expected = to_numpy(
            NumpyBackend.det(NumpyBackend.matrix([[1.0, 2.0], [3.0, 4.0]]))
        )
        np.testing.assert_allclose(result, expected, rtol=1e-6)


class TestBackendConsistencyShapeManipulation:
    """Test shape manipulation consistency across backends."""

    @pytest.mark.parametrize("backend", [NumpyBackend, JAXBackend])
    def test_reshape_consistency(self, backend):
        """Test reshape consistency."""
        x = backend.vector([1.0, 2.0, 3.0, 4.0, 5.0, 6.0])
        result = to_numpy(backend.reshape(x, (2, 3)))
        expected = to_numpy(
            NumpyBackend.reshape(
                NumpyBackend.vector([1.0, 2.0, 3.0, 4.0, 5.0, 6.0]), (2, 3)
            )
        )
        np.testing.assert_allclose(result, expected, rtol=1e-6)

    @pytest.mark.parametrize("backend", [NumpyBackend, JAXBackend])
    def test_concatenate_consistency(self, backend):
        """Test concatenate consistency."""
        a = backend.vector([1.0, 2.0])
        b = backend.vector([3.0, 4.0])
        result = to_numpy(backend.concatenate([a, b]))
        expected = to_numpy(
            NumpyBackend.concatenate(
                [NumpyBackend.vector([1.0, 2.0]), NumpyBackend.vector([3.0, 4.0])]
            )
        )
        np.testing.assert_allclose(result, expected, rtol=1e-6)

    @pytest.mark.parametrize("backend", [NumpyBackend, JAXBackend])
    def test_stack_consistency(self, backend):
        """Test stack consistency."""
        a = backend.vector([1.0, 2.0])
        b = backend.vector([3.0, 4.0])
        result = to_numpy(backend.stack([a, b]))
        expected = to_numpy(
            NumpyBackend.stack(
                [NumpyBackend.vector([1.0, 2.0]), NumpyBackend.vector([3.0, 4.0])]
            )
        )
        np.testing.assert_allclose(result, expected, rtol=1e-6)


class TestBackendConsistencyReduction:
    """Test reduction operation consistency across backends."""

    @pytest.mark.parametrize("backend", [NumpyBackend, JAXBackend])
    def test_sum_consistency(self, backend):
        """Test sum consistency."""
        x = backend.vector([1.0, 2.0, 3.0, 4.0])
        result = to_numpy(backend.sum(x))
        expected = to_numpy(NumpyBackend.sum(NumpyBackend.vector([1.0, 2.0, 3.0, 4.0])))
        np.testing.assert_allclose(result, expected, rtol=1e-6)

    @pytest.mark.parametrize("backend", [NumpyBackend, JAXBackend])
    def test_mean_consistency(self, backend):
        """Test mean consistency."""
        x = backend.vector([1.0, 2.0, 3.0, 4.0])
        result = to_numpy(backend.mean(x))
        expected = to_numpy(
            NumpyBackend.mean(NumpyBackend.vector([1.0, 2.0, 3.0, 4.0]))
        )
        np.testing.assert_allclose(result, expected, rtol=1e-6)
