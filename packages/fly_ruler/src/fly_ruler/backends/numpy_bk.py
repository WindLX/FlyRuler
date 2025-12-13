from typing import Any
import numpy as np
from scipy.interpolate import RegularGridInterpolator

from fly_ruler.core.backend import Interpolator, Index, MathBackend
from fly_ruler.core.exceptions import BackendError


class NumpyInterpolator(Interpolator[np.ndarray]):
    """
    Multi-dimensional interpolation table using JAX's interpolation capabilities.

    Supports 1D, 2D, and 3D interpolation with linear method.
    Can handle both scalar and vector outputs.
    """

    def __init__(
        self,
        grid_points: list[np.ndarray],
        values: np.ndarray,
        method: str = "linear",
        name: str | None = None,
        n_out: int | None = None,
    ):
        """
        Initialize interpolation table using JAX's interpolation.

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
        # Convert grid points to JAX arrays
        self.grid_points = [np.asarray(gp) for gp in grid_points]
        self.ndim = len(self.grid_points)
        self.method = method
        self.n_out = n_out if n_out is not None else 1
        self.name = name if name is not None else f"interp_{self.ndim}d_out{self.n_out}"

        # Convert values to JAX array
        values_array = np.asarray(values)

        # Handle vector output case
        if self.n_out > 1:
            # Check if values have the right shape
            if values_array.ndim == self.ndim + 1:
                # Last dimension is output dimension
                if values_array.shape[-1] != self.n_out:
                    raise BackendError(
                        f"Last dimension of values ({values_array.shape[-1]}) "
                        f"must match n_out ({self.n_out})",
                        f"NumpyBackend: {self.name}",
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
            raise BackendError(
                f"Expected {self.ndim} coordinates, got {len(coords)}",
                f"NumpyBackend: {self.name}",
            )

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


class NumpyBackend(MathBackend[np.ndarray]):
    """Numpy 数学后端实现。"""

    @staticmethod
    def vector(data: Any) -> np.ndarray:
        # Handle nested lists/arrays of np.ndarray elements
        if isinstance(data, (list, tuple)):
            # 1D array: use np.concatenate
            return np.concatenate([np.atleast_1d(d) for d in data])
        return np.array(data)

    @staticmethod
    def matrix(data: Any) -> np.ndarray:
        # Handle nested lists/arrays of np.ndarray elements
        if isinstance(data, (list, tuple)):
            # Check if it's a 2D structure
            if len(data) > 0 and isinstance(data[0], (list, tuple)):
                # 2D array: use horzcat on rows, then vertcat
                rows = [
                    np.hstack(row) if isinstance(row, (list, tuple)) else row
                    for row in data
                ]
                return np.vstack(rows)
        elif isinstance(data, np.ndarray):
            if data.ndim == 2:
                return data
            raise BackendError(
                "Input np.ndarray must be 2-dimensional for matrix creation.",
                "NumpyBackend: matrix",
            )
        raise BackendError(
            "Input data must be a 2D list or tuple or np.ndarray for matrix creation.",
            "NumpyBackend: matrix",
        )

    @staticmethod
    def asarray(data: Any) -> np.ndarray:
        """转为 Numpy 数据类型"""
        return np.array(data)

    @staticmethod
    def to_numpy(data: np.ndarray) -> np.ndarray | float:
        """转为 Numpy"""
        arr = np.array(data)
        if arr.size == 1:
            return float(arr.item())
        return arr

    @staticmethod
    def concatenate(arrays: list[np.ndarray], axis: int = 0) -> np.ndarray:
        return np.concatenate(arrays, axis=axis)

    @staticmethod
    def reshape(x: np.ndarray, shape: tuple[int, ...]) -> np.ndarray:
        return np.reshape(x, shape)

    @staticmethod
    def to_float(x: np.ndarray) -> float:
        return float(x.item())

    @staticmethod
    def zeros(shape: tuple[int, ...]) -> np.ndarray:
        return np.zeros(shape)

    @staticmethod
    def zeros_like(x: np.ndarray) -> np.ndarray:
        return np.zeros_like(x)

    @staticmethod
    def eye(n: int) -> np.ndarray:
        return np.eye(n)

    @staticmethod
    def max(x: np.ndarray, y: np.ndarray | float) -> np.ndarray:
        return np.maximum(x, y)

    @staticmethod
    def min(x: np.ndarray, y: np.ndarray | float) -> np.ndarray:
        return np.minimum(x, y)

    @staticmethod
    def sqrt(x: np.ndarray) -> np.ndarray:
        return np.sqrt(x)

    @staticmethod
    def power(x: np.ndarray, exponent: float) -> np.ndarray:
        return np.power(x, exponent)

    @staticmethod
    def norm(x: np.ndarray, ord: int | float = 2) -> np.ndarray:
        return np.array(np.linalg.norm(x, ord=ord))

    @staticmethod
    def sum(x: np.ndarray, axis: int | None = None) -> np.ndarray:
        return np.sum(x, axis=axis)

    @staticmethod
    def log(x: np.ndarray) -> np.ndarray:
        return np.log(x)

    @staticmethod
    def round(x: np.ndarray) -> np.ndarray:
        return np.round(x)

    @staticmethod
    def clip(
        x: np.ndarray,
        lower: np.ndarray | np.ndarray | float,
        upper: np.ndarray | np.ndarray | float,
    ) -> np.ndarray:
        return np.clip(x, lower, upper)

    @staticmethod
    def cross(a: np.ndarray, b: np.ndarray) -> np.ndarray:
        return np.cross(a, b)

    @staticmethod
    def dot(a: np.ndarray, b: np.ndarray) -> np.ndarray:
        return np.dot(a, b)

    @staticmethod
    def matmul(a: np.ndarray | np.ndarray, b: np.ndarray) -> np.ndarray:
        return np.matmul(a, b)

    @staticmethod
    def hadamard(a: np.ndarray, b: np.ndarray) -> np.ndarray:
        return a * b

    @staticmethod
    def transpose(x: np.ndarray) -> np.ndarray:
        return np.transpose(x)

    @staticmethod
    def sin(x: np.ndarray) -> np.ndarray:
        return np.sin(x)

    @staticmethod
    def cos(x: np.ndarray) -> np.ndarray:
        return np.cos(x)

    @staticmethod
    def tan(x: np.ndarray) -> np.ndarray:
        return np.tan(x)

    @staticmethod
    def asin(x: np.ndarray) -> np.ndarray:
        return np.arcsin(x)

    @staticmethod
    def acos(x: np.ndarray) -> np.ndarray:
        return np.arccos(x)

    @staticmethod
    def atan2(x: np.ndarray, y: np.ndarray) -> np.ndarray:
        return np.arctan2(x, y)

    @staticmethod
    def radians(x: np.ndarray) -> np.ndarray:
        return x * (np.pi / 180.0)

    @staticmethod
    def degrees(x: np.ndarray) -> np.ndarray:
        return x * (180.0 / np.pi)

    @staticmethod
    def abs(x: np.ndarray) -> np.ndarray:
        return np.sqrt(x * x + 1e-12)

    @staticmethod
    def sign(x: np.ndarray) -> np.ndarray:
        x_abs = NumpyBackend.abs(x)
        return x / x_abs

    @staticmethod
    def if_else(
        condition: np.ndarray, if_true: np.ndarray | float, if_false: np.ndarray | float
    ) -> np.ndarray:
        return np.where(condition, if_true, if_false)

    @staticmethod
    def logic_and(x: np.ndarray, y: np.ndarray) -> np.ndarray:
        return np.logical_and(x, y)

    @staticmethod
    def logic_or(x: np.ndarray, y: np.ndarray) -> np.ndarray:
        return np.logical_or(x, y)

    @staticmethod
    def logic_not(x: np.ndarray) -> np.ndarray:
        return np.logical_not(x)

    @staticmethod
    def get_at(array: np.ndarray, indices: Index | np.ndarray) -> np.ndarray:
        return array[indices]  # type: ignore

    @staticmethod
    def update_at(
        array: np.ndarray, indices: Index | np.ndarray, value: np.ndarray | float
    ) -> np.ndarray:
        array_copy = array.copy()
        array_copy[indices] = value  # type: ignore
        return array_copy

    @staticmethod
    def add_at(
        array: np.ndarray, indices: Index | np.ndarray, value: np.ndarray | float
    ) -> np.ndarray:
        array_copy = array.copy()
        array_copy[indices] += value  # type: ignore
        return array_copy

    @staticmethod
    def polyval(coeffs: np.ndarray, x: np.ndarray) -> np.ndarray:
        return np.polyval(coeffs, x)

    @staticmethod
    def create_interpolator(
        grid_points: list[np.ndarray],
        values: np.ndarray,
        method: str = "linear",
        n_out: int | None = None,
        name: str | None = None,
    ) -> NumpyInterpolator:
        return NumpyInterpolator(grid_points, values, method, name, n_out)
