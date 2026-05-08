"""
NumPy Backend for FlyRuler
"""

from typing import Any, Callable, Literal

import numpy as np
from fly_ruler_core.core import IndexExpr, Interpolator, MathBackend
from numpy.typing import NDArray
from scipy import linalg as sp_linalg
from scipy.interpolate import RegularGridInterpolator


class NumpyInterpolator(Interpolator[NDArray]):
    """
    Multi-dimensional interpolation table using Numpy's interpolation capabilities.

    Supports 1D, 2D, and 3D interpolation with linear method.
    Can handle both scalar and vector outputs.
    """

    def __init__(
        self,
        grid_points: list[NDArray],
        values: NDArray,
        method: Literal["linear", "nearest"] = "linear",
        name: str | None = None,
        n_out: int | None = None,
    ):
        """
        Initialize interpolation table using Numpy's interpolation.

        Args:
            grid_points: List of grid points for each dimension.
                        For 1D: [x_points]
                        For 2D: [x_points, y_points]
                        For 3D: [x_points, y_points, z_points]
            values: Function values at grid points.
                   For scalar output: ND array matching grid dimensions
                   For vector output: ND array where last dimension is output dimension
            method: Interpolation method. Options:
                   - "linear": Linear interpolation (default)
            name: Optional name for the interpolant function
            n_out: Number of output dimensions. If None, assumes scalar output.
                  If > 1, creates vector-valued interpolant.

        Example:
            # Scalar output
            x_grid = np.array([0, 1, 2, 3])
            y_values = np.array([0, 1, 4, 9])
            table_1d = InterpTable([x_grid], y_values.reshape(-1))

            # Vector output (2 outputs)
            x_grid = np.array([0, 1, 2])
            y_grid = np.array([0, 1])
            # data[i, j, k] where k is output index
            data = np.array([
                [[0, 10], [1, 11]],   # x=0
                [[2, 12], [3, 13]],   # x=1
                [[4, 14], [5, 15]],   # x=2
            ])
            table_2d = InterpTable([x_grid, y_grid], data, n_out=2)
        """
        # Convert grid points to Numpy arrays
        self.grid_points = [np.asarray(gp) for gp in grid_points]
        self.ndim = len(self.grid_points)
        self.method = method
        self.n_out = n_out if n_out is not None else 1
        self.name = name if name is not None else f"interp_{self.ndim}d_out{self.n_out}"

        # Convert values to Numpy array
        values_array = np.asarray(values)

        # Handle vector output case
        if self.n_out > 1:
            # Check if values have the right shape
            if values_array.ndim == self.ndim + 1:
                # Last dimension is output dimension
                if values_array.shape[-1] != self.n_out:
                    raise RuntimeError(
                        f"Last dimension of values ({values_array.shape[-1]}) "
                        f"must match n_out ({self.n_out})"
                    )
                self.values = values_array
            else:
                # Reshape flattened values
                grid_shape = tuple(len(gp) for gp in self.grid_points)
                expected_shape = grid_shape + (self.n_out,)
                self.values = values_array.reshape(expected_shape)
        else:
            # Scalar output
            grid_shape = tuple(len(gp) for gp in self.grid_points)
            if values_array.size == np.prod(np.array(grid_shape)):
                self.values = values_array.reshape(grid_shape)
            else:
                self.values = values_array

        # Create interpolator for each output dimension
        if self.n_out > 1:
            self.interpolators = []
            for i in range(self.n_out):
                interp = RegularGridInterpolator(
                    self.grid_points,
                    self.values[..., i],
                    method=method,
                    bounds_error=False,
                    fill_value=None,  # type: ignore
                )
                self.interpolators.append(interp)
        else:
            self.interpolator = RegularGridInterpolator(
                self.grid_points,
                self.values,
                method=method,
                bounds_error=False,
                fill_value=None,  # type: ignore
            )

    def __call__(self, coords: list[np.ndarray]) -> np.ndarray:
        """
        Evaluate interpolation at given coordinates.

        Args:
            coords: Coordinates for evaluation
                   (x) for 1D, (x, y) for 2D, (x, y, z) for 3D

        Returns:
            Interpolated value(s).
            For scalar output: shape ()
            For vector output: shape (n_out,)
        """
        if len(coords) != self.ndim:
            raise RuntimeError(f"Expected {self.ndim} coordinates, got {len(coords)}")

        # Stack coordinates
        coord_array = np.stack(coords, axis=-1)

        # Evaluate interpolation
        if self.n_out > 1:
            results = []
            for interp in self.interpolators:
                result = interp(coord_array)
                results.append(result)
            return np.stack(results, axis=-1).squeeze()
        else:
            result = self.interpolator(coord_array)
            return result.squeeze()


class NumpyBackend(MathBackend[NDArray]):
    """
    NumPy implementation of MathBackend.

    适用于:
    - 单元测试
    - 数值仿真
    - 调试和验证
    """

    # --- Constants & Creation ---
    @staticmethod
    def asarray(data: Any) -> np.ndarray:
        """Convert data to numpy array."""
        return np.asarray(data)

    @staticmethod
    def scalar(value: float) -> NDArray:
        return np.array(value)

    @staticmethod
    def vector(data: Any) -> NDArray:
        return np.asarray(data).flatten()

    @staticmethod
    def matrix(data: Any) -> NDArray:
        return np.asarray(data)

    @staticmethod
    def zeros(shape: tuple[int, ...]) -> NDArray:
        return np.zeros(shape)

    @staticmethod
    def zeros_like(x: NDArray) -> NDArray:
        return np.zeros_like(x)

    @staticmethod
    def ones(shape: tuple[int, ...]) -> NDArray:
        return np.ones(shape)

    @staticmethod
    def ones_like(x: NDArray) -> NDArray:
        return np.ones_like(x)

    @staticmethod
    def eye(n: int) -> NDArray:
        return np.eye(n)

    # --- Shape Manipulation ---

    @staticmethod
    def reshape(x: NDArray, shape: tuple[int, ...]) -> NDArray:
        return np.reshape(x, shape)

    @staticmethod
    def concatenate(arrays: list[NDArray], axis: int = 0) -> NDArray:
        return np.concatenate(arrays, axis=axis)

    @staticmethod
    def stack(arrays: list[NDArray], axis: int = 0) -> NDArray:
        return np.stack(arrays, axis=axis)

    @staticmethod
    def flatten(x: NDArray) -> NDArray:
        return np.asarray(x).flatten()

    @staticmethod
    def split(
        x: NDArray, indices_or_sections: int | list[int], axis: int = 0
    ) -> list[NDArray]:
        return list(np.split(x, indices_or_sections, axis=axis))

    @staticmethod
    def squeeze(x: NDArray, axis: int | None = None) -> NDArray:
        return np.squeeze(x, axis=axis)

    @staticmethod
    def unsqueeze(x: NDArray, axis: int) -> NDArray:
        return np.expand_dims(x, axis=axis)

    @staticmethod
    def expand_dims(x: NDArray, axis: int) -> NDArray:
        return np.expand_dims(x, axis=axis)

    # --- Element-wise Operations ---

    @staticmethod
    def sin(x: NDArray) -> NDArray:
        return np.sin(x)

    @staticmethod
    def cos(x: NDArray) -> NDArray:
        return np.cos(x)

    @staticmethod
    def tan(x: NDArray) -> NDArray:
        return np.tan(x)

    @staticmethod
    def asin(x: NDArray) -> NDArray:
        return np.arcsin(x)

    @staticmethod
    def acos(x: NDArray) -> NDArray:
        return np.arccos(x)

    @staticmethod
    def atan(x: NDArray) -> NDArray:
        return np.arctan(x)

    @staticmethod
    def atan2(x: NDArray, y: NDArray) -> NDArray:
        return np.arctan2(x, y)

    @staticmethod
    def radians(x: NDArray) -> NDArray:
        return np.radians(x)

    @staticmethod
    def degrees(x: NDArray) -> NDArray:
        return np.degrees(x)

    @staticmethod
    def sinh(x: NDArray) -> NDArray:
        return np.sinh(x)

    @staticmethod
    def cosh(x: NDArray) -> NDArray:
        return np.cosh(x)

    @staticmethod
    def tanh(x: NDArray) -> NDArray:
        return np.tanh(x)

    @staticmethod
    def asinh(x: NDArray) -> NDArray:
        return np.arcsinh(x)

    @staticmethod
    def acosh(x: NDArray) -> NDArray:
        return np.arccosh(x)

    @staticmethod
    def atanh(x: NDArray) -> NDArray:
        return np.arctanh(x)

    @staticmethod
    def abs(x: NDArray) -> NDArray:
        return np.abs(x)

    @staticmethod
    def sign(x: NDArray) -> NDArray:
        return np.sign(x)

    @staticmethod
    def sqrt(x: NDArray) -> NDArray:
        return np.sqrt(x)

    @staticmethod
    def exp(x: NDArray) -> NDArray:
        return np.exp(x)

    @staticmethod
    def power(x: NDArray, y: NDArray | float) -> NDArray:
        return np.power(x, y)

    @staticmethod
    def log(x: NDArray) -> NDArray:
        return np.log(x)

    @staticmethod
    def log10(x: NDArray) -> NDArray:
        return np.log10(x)

    @staticmethod
    def ceil(x: NDArray) -> NDArray:
        return np.ceil(x)

    @staticmethod
    def floor(x: NDArray) -> NDArray:
        return np.floor(x)

    @staticmethod
    def round(x: NDArray) -> NDArray:
        return np.round(x)

    @staticmethod
    def max(x: NDArray, y: NDArray | float) -> NDArray:
        return np.maximum(x, y)

    @staticmethod
    def min(x: NDArray, y: NDArray | float) -> NDArray:
        return np.minimum(x, y)

    @staticmethod
    def clip(
        x: NDArray,
        lower: NDArray | np.ndarray | float,
        upper: NDArray | np.ndarray | float,
    ) -> NDArray:
        return np.clip(x, lower, upper)

    # --- Linear Algebra Operations ---

    @staticmethod
    def matmul(a: NDArray | np.ndarray, b: NDArray) -> NDArray:
        return np.matmul(a, b)

    @staticmethod
    def transpose(x: NDArray) -> NDArray:
        return np.transpose(x)

    @staticmethod
    def dot(a: NDArray, b: NDArray) -> NDArray:
        return np.dot(a, b)

    @staticmethod
    def cross(a: NDArray, b: NDArray) -> NDArray:
        return np.cross(a, b)

    @staticmethod
    def hadamard(a: NDArray, b: NDArray) -> NDArray:
        return a * b

    @staticmethod
    def det(x: NDArray) -> NDArray:
        return np.linalg.det(x)

    @staticmethod
    def inv(x: NDArray) -> NDArray:
        return np.linalg.inv(x)

    @staticmethod
    def norm(x: NDArray, ord: int | float = 2) -> NDArray:
        return np.array(np.linalg.norm(x, ord=ord))

    @staticmethod
    def solve(a: NDArray, b: NDArray) -> NDArray:
        return np.linalg.solve(a, b)

    @staticmethod
    def eig(x: NDArray) -> tuple[NDArray, NDArray]:
        eigenvalues, eigenvectors = np.linalg.eig(x)
        return eigenvalues, eigenvectors

    @staticmethod
    def svd(x: NDArray) -> tuple[NDArray, NDArray, NDArray]:
        U, S, Vh = np.linalg.svd(x)
        return U, S, Vh

    @staticmethod
    def pinv(x: NDArray) -> NDArray:
        return np.linalg.pinv(x)

    @staticmethod
    def lu(x: NDArray) -> tuple[NDArray, NDArray, NDArray]:
        P, L, U = sp_linalg.lu(x)  # type: ignore
        return P, L, U

    @staticmethod
    def cholesky(x: NDArray) -> NDArray:
        return np.linalg.cholesky(x)

    @staticmethod
    def qr(x: NDArray) -> tuple[NDArray, NDArray]:
        Q, R = np.linalg.qr(x)
        return Q, R

    # --- Logical Operations ---

    @staticmethod
    def if_else(
        condition: NDArray,
        if_true: NDArray | float,
        if_false: NDArray | float,
    ) -> NDArray:
        return np.where(condition, if_true, if_false)

    @staticmethod
    def logic_and(x: NDArray, y: NDArray) -> NDArray:
        return np.logical_and(x, y)

    @staticmethod
    def logic_or(x: NDArray, y: NDArray) -> NDArray:
        return np.logical_or(x, y)

    @staticmethod
    def logic_not(x: NDArray) -> NDArray:
        return np.logical_not(x)

    # --- Reduction ---

    @staticmethod
    def sum(x: NDArray, axis: int | None = None) -> NDArray:
        return np.sum(x, axis=axis)

    @staticmethod
    def mean(x: NDArray, axis: int | None = None) -> NDArray:
        return np.mean(x, axis=axis)

    @staticmethod
    def prod(x: NDArray, axis: int | None = None) -> NDArray:
        return np.prod(x, axis=axis)

    @staticmethod
    def max_reduce(x: NDArray, axis: int | None = None) -> NDArray:
        return np.max(x, axis=axis)

    @staticmethod
    def min_reduce(x: NDArray, axis: int | None = None) -> NDArray:
        return np.min(x, axis=axis)

    @staticmethod
    def argmax(x: NDArray, axis: int | None = None) -> NDArray:
        return np.asarray(np.argmax(x, axis=axis))

    @staticmethod
    def argmin(x: NDArray, axis: int | None = None) -> NDArray:
        return np.asarray(np.argmin(x, axis=axis))

    # --- Advanced Functions ---

    @staticmethod
    def get_at(x: NDArray, indices: IndexExpr) -> NDArray:
        return x[indices]

    @staticmethod
    def update_at(x: NDArray, indices: IndexExpr, values: NDArray) -> NDArray:
        x_copy = np.array(x)
        x_copy[indices] = values
        return x_copy

    @staticmethod
    def add_at(x: NDArray, indices: IndexExpr, values: NDArray) -> NDArray:
        x_copy = np.array(x)
        x_copy[indices] += values
        return x_copy

    @staticmethod
    def polyval(coeffs: np.ndarray, x: NDArray) -> NDArray:
        return np.polyval(coeffs, x)

    @staticmethod
    def create_interpolator(
        grid_points: list[np.ndarray],
        values: np.ndarray,
        method: Literal["linear", "nearest"] = "linear",
        n_out: int | None = None,
        name: str | None = None,
    ) -> Interpolator:
        return NumpyInterpolator(
            grid_points=grid_points,
            values=values,
            method=method,
            name=name,
            n_out=n_out,
        )

    @staticmethod
    def stop_gradient(x: NDArray) -> NDArray:
        # NumPy doesn't have gradients, just return the value
        return x

    @staticmethod
    def ste(forward_value: NDArray, backward_value: NDArray) -> NDArray:
        # NumPy doesn't have gradients, just return the forward value
        return forward_value

    @staticmethod
    def custom_call(
        func: Callable,
        args: list[NDArray],
        kwargs: dict[str, Any] | None = None,
        name: str | None = None,
    ) -> list[NDArray]:
        kwargs = kwargs or {}
        result = func(*args, **kwargs)
        if isinstance(result, (list, tuple)):
            return list(result)
        return [result]
