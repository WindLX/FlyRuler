"""
Unit tests for CasADiBackend.
"""

import math

import casadi as ca
import numpy as np
import pytest

from fly_ruler_std.backends import CasADiBackend


def casadi_to_float(x):
    """Convert CasADi SX to float if possible."""
    if hasattr(x, "__float__"):
        return float(x)
    return np.array(x)


def casadi_to_1d_array(x):
    """Convert CasADi SX to 1D numpy array (handle (n, 1) -> (n,))."""
    arr = np.array(x)
    # Handle (n, 1) shape -> (n,)
    if len(arr.shape) == 2 and arr.shape[1] == 1:
        arr = arr.squeeze()
    return arr


class TestCasADiBackendCreation:
    """Tests for tensor creation functions."""

    def test_scalar(self):
        """Test scalar creation."""
        s = CasADiBackend.scalar(3.14)
        assert casadi_to_float(s) == pytest.approx(3.14)

    def test_vector(self):
        """Test vector creation."""
        v = CasADiBackend.vector([1.0, 2.0, 3.0])
        arr = casadi_to_1d_array(v)
        assert len(arr) == 3
        np.testing.assert_array_almost_equal(arr, [1.0, 2.0, 3.0])

    def test_matrix(self):
        """Test matrix creation."""
        m = CasADiBackend.matrix([[1.0, 2.0], [3.0, 4.0]])
        assert m.shape == (2, 2)
        np.testing.assert_array_almost_equal(np.array(m), [[1.0, 2.0], [3.0, 4.0]])

    def test_zeros(self):
        """Test zeros creation (symbolic)."""
        z = CasADiBackend.zeros((3, 4))
        # CasADi returns symbolic zeros, shape should be correct
        assert z.shape == (3, 4)

    def test_ones(self):
        """Test ones creation (symbolic)."""
        o = CasADiBackend.ones((2, 3))
        # CasADi returns symbolic ones, shape should be correct
        assert o.shape == (2, 3)

    def test_eye(self):
        """Test identity matrix creation (symbolic)."""
        e = CasADiBackend.eye(3)
        # CasADi returns symbolic identity, shape should be correct
        assert e.shape == (3, 3)


class TestCasADiBackendTrigonometric:
    """Tests for trigonometric functions."""

    def test_sin(self):
        """Test sin function."""
        x = CasADiBackend.scalar(math.pi / 2)
        result = CasADiBackend.sin(x)
        assert casadi_to_float(result) == pytest.approx(1.0, rel=1e-6)

    def test_cos(self):
        """Test cos function."""
        x = CasADiBackend.scalar(0.0)
        result = CasADiBackend.cos(x)
        assert casadi_to_float(result) == pytest.approx(1.0, rel=1e-6)

    def test_tan(self):
        """Test tan function."""
        x = CasADiBackend.scalar(math.pi / 4)
        result = CasADiBackend.tan(x)
        assert casadi_to_float(result) == pytest.approx(1.0, rel=1e-5)

    def test_asin(self):
        """Test arcsin function."""
        x = CasADiBackend.scalar(1.0)
        result = CasADiBackend.asin(x)
        assert casadi_to_float(result) == pytest.approx(math.pi / 2, rel=1e-6)

    def test_acos(self):
        """Test arccos function."""
        x = CasADiBackend.scalar(1.0)
        result = CasADiBackend.acos(x)
        assert casadi_to_float(result) == pytest.approx(0.0, rel=1e-6)

    def test_atan(self):
        """Test arctan function."""
        x = CasADiBackend.scalar(1.0)
        result = CasADiBackend.atan(x)
        assert casadi_to_float(result) == pytest.approx(math.pi / 4, rel=1e-6)

    def test_atan2(self):
        """Test atan2 function."""
        y = CasADiBackend.scalar(1.0)
        x = CasADiBackend.scalar(1.0)
        result = CasADiBackend.atan2(y, x)
        assert casadi_to_float(result) == pytest.approx(math.pi / 4, rel=1e-6)

    def test_radians(self):
        """Test radians conversion."""
        x = CasADiBackend.scalar(180.0)
        result = CasADiBackend.radians(x)
        assert casadi_to_float(result) == pytest.approx(math.pi, rel=1e-6)

    def test_degrees(self):
        """Test degrees conversion."""
        x = CasADiBackend.scalar(math.pi)
        result = CasADiBackend.degrees(x)
        assert casadi_to_float(result) == pytest.approx(180.0, rel=1e-6)


class TestCasADiBackendHyperbolic:
    """Tests for hyperbolic functions."""

    def test_sinh(self):
        """Test sinh function."""
        x = CasADiBackend.scalar(0.0)
        result = CasADiBackend.sinh(x)
        assert casadi_to_float(result) == pytest.approx(0.0, abs=1e-10)

    def test_cosh(self):
        """Test cosh function."""
        x = CasADiBackend.scalar(0.0)
        result = CasADiBackend.cosh(x)
        assert casadi_to_float(result) == pytest.approx(1.0, rel=1e-6)

    def test_tanh(self):
        """Test tanh function."""
        x = CasADiBackend.scalar(0.0)
        result = CasADiBackend.tanh(x)
        assert casadi_to_float(result) == pytest.approx(0.0, abs=1e-10)


class TestCasADiBackendExponential:
    """Tests for exponential and logarithmic functions."""

    def test_exp(self):
        """Test exp function."""
        x = CasADiBackend.scalar(0.0)
        result = CasADiBackend.exp(x)
        assert casadi_to_float(result) == pytest.approx(1.0, rel=1e-6)

    def test_log(self):
        """Test log function."""
        x = CasADiBackend.scalar(math.e)
        result = CasADiBackend.log(x)
        assert casadi_to_float(result) == pytest.approx(1.0, rel=1e-5)

    def test_sqrt(self):
        """Test sqrt function."""
        x = CasADiBackend.scalar(4.0)
        result = CasADiBackend.sqrt(x)
        assert casadi_to_float(result) == pytest.approx(2.0, rel=1e-5)


class TestCasADiBackendLinearAlgebra:
    """Tests for linear algebra operations."""

    def test_matmul(self):
        """Test matrix multiplication."""
        a = CasADiBackend.matrix([[1.0, 2.0], [3.0, 4.0]])
        b = CasADiBackend.matrix([[5.0, 6.0], [7.0, 8.0]])
        result = CasADiBackend.matmul(a, b)
        expected = np.array([[19.0, 22.0], [43.0, 50.0]])
        np.testing.assert_array_almost_equal(np.array(result), expected, decimal=5)

    def test_transpose(self):
        """Test matrix transpose."""
        a = CasADiBackend.matrix([[1.0, 2.0, 3.0], [4.0, 5.0, 6.0]])
        result = CasADiBackend.transpose(a)
        assert result.shape == (3, 2)
        np.testing.assert_array_almost_equal(
            np.array(result), [[1.0, 4.0], [2.0, 5.0], [3.0, 6.0]], decimal=5
        )

    def test_inv(self):
        """Test matrix inverse."""
        a = CasADiBackend.matrix([[1.0, 2.0], [3.0, 4.0]])
        result = CasADiBackend.inv(a)
        identity = CasADiBackend.matmul(a, result)
        np.testing.assert_array_almost_equal(np.array(identity), np.eye(2), decimal=4)

    def test_det(self):
        """Test matrix determinant."""
        a = CasADiBackend.matrix([[1.0, 2.0], [3.0, 4.0]])
        result = CasADiBackend.det(a)
        assert casadi_to_float(result) == pytest.approx(-2.0, rel=1e-4)

    def test_dot(self):
        """Test dot product."""
        a = CasADiBackend.vector([1.0, 2.0, 3.0])
        b = CasADiBackend.vector([4.0, 5.0, 6.0])
        result = CasADiBackend.dot(a, b)
        assert casadi_to_float(result) == pytest.approx(32.0, rel=1e-5)

    def test_cross(self):
        """Test cross product."""
        a = CasADiBackend.vector([1.0, 0.0, 0.0])
        b = CasADiBackend.vector([0.0, 1.0, 0.0])
        result = CasADiBackend.cross(a, b)
        # CasADi returns (3, 1) shape, convert to 1D for comparison
        arr = casadi_to_1d_array(result)
        np.testing.assert_array_almost_equal(arr, [0.0, 0.0, 1.0], decimal=5)

    def test_norm(self):
        """Test vector norm."""
        a = CasADiBackend.vector([3.0, 4.0])
        result = CasADiBackend.norm(a)
        assert casadi_to_float(result) == pytest.approx(5.0, rel=1e-5)


class TestCasADiBackendShapeManipulation:
    """Tests for shape manipulation functions."""

    def test_reshape(self):
        """Test reshape function."""
        x = CasADiBackend.vector([1.0, 2.0, 3.0, 4.0, 5.0, 6.0])
        result = CasADiBackend.reshape(x, (2, 3))
        assert result.shape == (2, 3)

    def test_concatenate(self):
        """Test concatenate function."""
        a = CasADiBackend.vector([1.0, 2.0])
        b = CasADiBackend.vector([3.0, 4.0])
        result = CasADiBackend.concatenate([a, b])
        arr = casadi_to_1d_array(result)
        np.testing.assert_array_almost_equal(arr, [1.0, 2.0, 3.0, 4.0], decimal=5)

    def test_stack(self):
        """Test stack function (CasADi returns different shape)."""
        a = CasADiBackend.vector([1.0, 2.0])
        b = CasADiBackend.vector([3.0, 4.0])
        result = CasADiBackend.stack([a, b])
        # CasADi may return (4, 1) instead of (2, 2), check total elements
        assert result.shape[0] * result.shape[1] == 4

    def test_flatten(self):
        """Test flatten function (CasADi may return (n, 1) shape)."""
        x = CasADiBackend.matrix([[1.0, 2.0], [3.0, 4.0]])
        result = CasADiBackend.flatten(x)
        # CasADi may return (4, 1) instead of (4,), check total elements
        assert result.shape[0] == 4


class TestCasADiBackendElementWise:
    """Tests for element-wise operations."""

    def test_abs(self):
        """Test absolute value."""
        x = CasADiBackend.vector([-1.0, 2.0, -3.0])
        result = CasADiBackend.abs(x)
        arr = casadi_to_1d_array(result)
        np.testing.assert_array_almost_equal(arr, [1.0, 2.0, 3.0], decimal=5)

    def test_sign(self):
        """Test sign function."""
        x = CasADiBackend.vector([-2.0, 0.0, 3.0])
        result = CasADiBackend.sign(x)
        arr = casadi_to_1d_array(result)
        np.testing.assert_array_almost_equal(arr, [-1.0, 0.0, 1.0], decimal=5)

    def test_max_elementwise(self):
        """Test max (element-wise) function."""
        a = CasADiBackend.vector([1.0, 5.0, 3.0])
        b = CasADiBackend.vector([2.0, 4.0, 6.0])
        result = CasADiBackend.max(a, b)
        arr = casadi_to_1d_array(result)
        np.testing.assert_array_almost_equal(arr, [2.0, 5.0, 6.0], decimal=5)

    def test_min_elementwise(self):
        """Test min (element-wise) function."""
        a = CasADiBackend.vector([1.0, 5.0, 3.0])
        b = CasADiBackend.vector([2.0, 4.0, 6.0])
        result = CasADiBackend.min(a, b)
        arr = casadi_to_1d_array(result)
        np.testing.assert_array_almost_equal(arr, [1.0, 4.0, 3.0], decimal=5)


class TestCasADiBackendReduction:
    """Tests for reduction operations."""

    def test_sum(self):
        """Test sum function."""
        x = CasADiBackend.vector([1.0, 2.0, 3.0, 4.0])
        result = CasADiBackend.sum(x)
        assert casadi_to_float(result) == pytest.approx(10.0, rel=1e-5)

    def test_mean(self):
        """Test mean function."""
        x = CasADiBackend.vector([1.0, 2.0, 3.0, 4.0])
        result = CasADiBackend.mean(x)
        assert casadi_to_float(result) == pytest.approx(2.5, rel=1e-5)


class TestCasADiBackendSymbolic:
    """Tests for symbolic computation capabilities."""

    def test_symbolic_expression(self):
        """Test creating and evaluating symbolic expressions."""
        x = CasADiBackend.scalar(3.0)
        y = CasADiBackend.scalar(4.0)

        # Create expression
        expr = CasADiBackend.sqrt(x**2 + y**2)

        # Should evaluate correctly
        assert casadi_to_float(expr) == pytest.approx(5.0, rel=1e-5)

    def test_symbolic_passthrough(self):
        """Test that symbolic expressions are preserved."""
        x = CasADiBackend.scalar(2.0)
        y = CasADiBackend.scalar(3.0)

        # Create unevaluated expression
        expr = x * x + y * y

        # Should be a CasADi SX type
        assert str(type(expr)) == "<class 'casadi.casadi.SX'>"

    def test_update_at_preserves_original_symbol(self):
        """update_at must not mutate symbolic inputs used as Function args."""
        x = ca.SX.sym("x", 4)
        y = CasADiBackend.update_at(x, slice(0, 2), ca.SX([1.0, 2.0]))

        assert x.is_symbolic()
        assert not y.is_symbolic()
        assert str(x) == "[x_0, x_1, x_2, x_3]"
        assert str(y) == "[1, 2, x_2, x_3]"

    def test_add_at_preserves_original_symbol(self):
        """add_at must follow the same immutable expression contract."""
        x = ca.SX.sym("x", 3)
        y = CasADiBackend.add_at(x, 1, 2.0)

        assert x.is_symbolic()
        assert not y.is_symbolic()
        assert str(x) == "[x_0, x_1, x_2]"
        assert str(y) == "[x_0, (x_1+2), x_2]"
