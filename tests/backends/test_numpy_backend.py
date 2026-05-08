"""
Unit tests for NumpyBackend.
"""

import math

import numpy as np

from fly_ruler_std.backends import NumpyBackend


class TestNumpyBackendCreation:
    """Tests for tensor creation functions."""

    def test_scalar(self):
        """Test scalar creation."""
        s = NumpyBackend.scalar(3.14)
        assert np.isclose(s, 3.14)

    def test_vector(self):
        """Test vector creation."""
        v = NumpyBackend.vector([1, 2, 3])
        assert v.shape == (3,)
        np.testing.assert_array_equal(v, [1, 2, 3])

    def test_matrix(self):
        """Test matrix creation."""
        m = NumpyBackend.matrix([[1, 2], [3, 4]])
        assert m.shape == (2, 2)
        np.testing.assert_array_equal(m, [[1, 2], [3, 4]])

    def test_zeros(self):
        """Test zeros creation."""
        z = NumpyBackend.zeros((3, 4))
        assert z.shape == (3, 4)
        np.testing.assert_array_equal(z, np.zeros((3, 4)))

    def test_ones(self):
        """Test ones creation."""
        o = NumpyBackend.ones((2, 3))
        assert o.shape == (2, 3)
        np.testing.assert_array_equal(o, np.ones((2, 3)))

    def test_eye(self):
        """Test identity matrix creation."""
        e = NumpyBackend.eye(3)
        assert e.shape == (3, 3)
        np.testing.assert_array_equal(e, np.eye(3))

    def test_zeros_like(self):
        """Test zeros_like creation."""
        x = NumpyBackend.vector([1, 2, 3])
        z = NumpyBackend.zeros_like(x)
        assert z.shape == x.shape
        np.testing.assert_array_equal(z, [0, 0, 0])

    def test_ones_like(self):
        """Test ones_like creation."""
        x = NumpyBackend.vector([1, 2, 3])
        o = NumpyBackend.ones_like(x)
        assert o.shape == x.shape
        np.testing.assert_array_equal(o, [1, 1, 1])


class TestNumpyBackendTrigonometric:
    """Tests for trigonometric functions."""

    def test_sin(self):
        """Test sin function."""
        x = NumpyBackend.scalar(math.pi / 2)
        result = NumpyBackend.sin(x)
        assert np.isclose(result, 1.0)

    def test_cos(self):
        """Test cos function."""
        x = NumpyBackend.scalar(0.0)
        result = NumpyBackend.cos(x)
        assert np.isclose(result, 1.0)

    def test_tan(self):
        """Test tan function."""
        x = NumpyBackend.scalar(math.pi / 4)
        result = NumpyBackend.tan(x)
        assert np.isclose(result, 1.0)

    def test_asin(self):
        """Test arcsin function."""
        x = NumpyBackend.scalar(1.0)
        result = NumpyBackend.asin(x)
        assert np.isclose(result, math.pi / 2)

    def test_acos(self):
        """Test arccos function."""
        x = NumpyBackend.scalar(1.0)
        result = NumpyBackend.acos(x)
        assert np.isclose(result, 0.0)

    def test_atan(self):
        """Test arctan function."""
        x = NumpyBackend.scalar(1.0)
        result = NumpyBackend.atan(x)
        assert np.isclose(result, math.pi / 4)

    def test_atan2(self):
        """Test atan2 function."""
        y = NumpyBackend.scalar(1.0)
        x = NumpyBackend.scalar(1.0)
        result = NumpyBackend.atan2(y, x)
        assert np.isclose(result, math.pi / 4)

    def test_radians(self):
        """Test radians conversion."""
        x = NumpyBackend.scalar(180.0)
        result = NumpyBackend.radians(x)
        assert np.isclose(result, math.pi)

    def test_degrees(self):
        """Test degrees conversion."""
        x = NumpyBackend.scalar(math.pi)
        result = NumpyBackend.degrees(x)
        assert np.isclose(result, 180.0)


class TestNumpyBackendHyperbolic:
    """Tests for hyperbolic functions."""

    def test_sinh(self):
        """Test sinh function."""
        x = NumpyBackend.scalar(0.0)
        result = NumpyBackend.sinh(x)
        assert np.isclose(result, 0.0)

    def test_cosh(self):
        """Test cosh function."""
        x = NumpyBackend.scalar(0.0)
        result = NumpyBackend.cosh(x)
        assert np.isclose(result, 1.0)

    def test_tanh(self):
        """Test tanh function."""
        x = NumpyBackend.scalar(0.0)
        result = NumpyBackend.tanh(x)
        assert np.isclose(result, 0.0)


class TestNumpyBackendExponential:
    """Tests for exponential and logarithmic functions."""

    def test_exp(self):
        """Test exp function."""
        x = NumpyBackend.scalar(0.0)
        result = NumpyBackend.exp(x)
        assert np.isclose(result, 1.0)

    def test_log(self):
        """Test log function."""
        x = NumpyBackend.scalar(math.e)
        result = NumpyBackend.log(x)
        assert np.isclose(result, 1.0)

    def test_log10(self):
        """Test log10 function."""
        x = NumpyBackend.scalar(100.0)
        result = NumpyBackend.log10(x)
        assert np.isclose(result, 2.0)

    def test_sqrt(self):
        """Test sqrt function."""
        x = NumpyBackend.scalar(4.0)
        result = NumpyBackend.sqrt(x)
        assert np.isclose(result, 2.0)


class TestNumpyBackendLinearAlgebra:
    """Tests for linear algebra operations."""

    def test_matmul(self):
        """Test matrix multiplication."""
        a = NumpyBackend.matrix([[1, 2], [3, 4]])
        b = NumpyBackend.matrix([[5, 6], [7, 8]])
        result = NumpyBackend.matmul(a, b)
        expected = np.array([[19, 22], [43, 50]])
        np.testing.assert_array_equal(result, expected)

    def test_transpose(self):
        """Test matrix transpose."""
        a = NumpyBackend.matrix([[1, 2, 3], [4, 5, 6]])
        result = NumpyBackend.transpose(a)
        assert result.shape == (3, 2)
        np.testing.assert_array_equal(result, [[1, 4], [2, 5], [3, 6]])

    def test_inv(self):
        """Test matrix inverse."""
        a = NumpyBackend.matrix([[1, 2], [3, 4]])
        result = NumpyBackend.inv(a)
        identity = NumpyBackend.matmul(a, result)
        np.testing.assert_array_almost_equal(identity, np.eye(2))

    def test_det(self):
        """Test matrix determinant."""
        a = NumpyBackend.matrix([[1, 2], [3, 4]])
        result = NumpyBackend.det(a)
        assert np.isclose(result, -2.0)

    def test_dot(self):
        """Test dot product."""
        a = NumpyBackend.vector([1, 2, 3])
        b = NumpyBackend.vector([4, 5, 6])
        result = NumpyBackend.dot(a, b)
        assert np.isclose(result, 32.0)

    def test_cross(self):
        """Test cross product."""
        a = NumpyBackend.vector([1, 0, 0])
        b = NumpyBackend.vector([0, 1, 0])
        result = NumpyBackend.cross(a, b)
        np.testing.assert_array_almost_equal(result, [0, 0, 1])

    def test_norm(self):
        """Test vector norm."""
        a = NumpyBackend.vector([3, 4])
        result = NumpyBackend.norm(a)
        assert np.isclose(result, 5.0)


class TestNumpyBackendShapeManipulation:
    """Tests for shape manipulation functions."""

    def test_reshape(self):
        """Test reshape function."""
        x = NumpyBackend.vector([1, 2, 3, 4, 5, 6])
        result = NumpyBackend.reshape(x, (2, 3))
        assert result.shape == (2, 3)

    def test_concatenate(self):
        """Test concatenate function."""
        a = NumpyBackend.vector([1, 2])
        b = NumpyBackend.vector([3, 4])
        result = NumpyBackend.concatenate([a, b])
        np.testing.assert_array_equal(result, [1, 2, 3, 4])

    def test_stack(self):
        """Test stack function."""
        a = NumpyBackend.vector([1, 2])
        b = NumpyBackend.vector([3, 4])
        result = NumpyBackend.stack([a, b])
        assert result.shape == (2, 2)

    def test_flatten(self):
        """Test flatten function."""
        x = NumpyBackend.matrix([[1, 2], [3, 4]])
        result = NumpyBackend.flatten(x)
        assert result.shape == (4,)

    def test_squeeze(self):
        """Test squeeze function."""
        x = NumpyBackend.zeros((1, 3, 1))
        result = NumpyBackend.squeeze(x)
        assert result.shape == (3,)

    def test_expand_dims(self):
        """Test expand_dims function."""
        x = NumpyBackend.vector([1, 2, 3])
        result = NumpyBackend.expand_dims(x, axis=0)
        assert result.shape == (1, 3)


class TestNumpyBackendElementWise:
    """Tests for element-wise operations."""

    def test_abs(self):
        """Test absolute value."""
        x = NumpyBackend.vector([-1, 2, -3])
        result = NumpyBackend.abs(x)
        np.testing.assert_array_equal(result, [1, 2, 3])

    def test_sign(self):
        """Test sign function."""
        x = NumpyBackend.vector([-2, 0, 3])
        result = NumpyBackend.sign(x)
        np.testing.assert_array_equal(result, [-1, 0, 1])

    def test_floor(self):
        """Test floor function."""
        x = NumpyBackend.vector([1.7, 2.3, -1.5])
        result = NumpyBackend.floor(x)
        np.testing.assert_array_equal(result, [1, 2, -2])

    def test_ceil(self):
        """Test ceil function."""
        x = NumpyBackend.vector([1.2, 2.7, -1.5])
        result = NumpyBackend.ceil(x)
        np.testing.assert_array_equal(result, [2, 3, -1])

    def test_clip(self):
        """Test clip function."""
        x = NumpyBackend.vector([1, 5, 10])
        result = NumpyBackend.clip(x, 2, 8)
        np.testing.assert_array_equal(result, [2, 5, 8])

    def test_max_elementwise(self):
        """Test max (element-wise) function."""
        a = NumpyBackend.vector([1, 5, 3])
        b = NumpyBackend.vector([2, 4, 6])
        result = NumpyBackend.max(a, b)
        np.testing.assert_array_equal(result, [2, 5, 6])

    def test_min_elementwise(self):
        """Test min (element-wise) function."""
        a = NumpyBackend.vector([1, 5, 3])
        b = NumpyBackend.vector([2, 4, 6])
        result = NumpyBackend.min(a, b)
        np.testing.assert_array_equal(result, [1, 4, 3])


class TestNumpyBackendReduction:
    """Tests for reduction operations."""

    def test_sum(self):
        """Test sum function."""
        x = NumpyBackend.vector([1, 2, 3, 4])
        result = NumpyBackend.sum(x)
        assert np.isclose(result, 10.0)

    def test_mean(self):
        """Test mean function."""
        x = NumpyBackend.vector([1, 2, 3, 4])
        result = NumpyBackend.mean(x)
        assert np.isclose(result, 2.5)

    def test_max_reduce(self):
        """Test max_reduce function."""
        x = NumpyBackend.vector([1, 5, 3])
        result = NumpyBackend.max_reduce(x)
        assert np.isclose(result, 5.0)

    def test_min_reduce(self):
        """Test min_reduce function."""
        x = NumpyBackend.vector([1, 5, 3])
        result = NumpyBackend.min_reduce(x)
        assert np.isclose(result, 1.0)
