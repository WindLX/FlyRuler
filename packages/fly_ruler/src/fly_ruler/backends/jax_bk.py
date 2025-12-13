from typing import Any

import numpy as np
from jax import Array
import jax.numpy as jnp
from jax.scipy.interpolate import RegularGridInterpolator

from fly_ruler.core.backend import Interpolator, Index, MathBackend
from fly_ruler.core.exceptions import BackendError


class JAXInterpolator(Interpolator[Array]):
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
            x_grid = jnp.array([0, 1, 2, 3])
            y_values = jnp.array([0, 1, 4, 9])
            table_1d = InterpTable([x_grid], y_values.reshape(-1))

            # Vector output (2 outputs)
            x_grid = jnp.array([0, 1, 2])
            y_grid = jnp.array([0, 1])
            # data[i, j, k] where k is output index
            data = jnp.array([
                [[0, 10], [1, 11]],   # x=0
                [[2, 12], [3, 13]],   # x=1
                [[4, 14], [5, 15]],   # x=2
            ])
            table_2d = InterpTable([x_grid, y_grid], data, n_out=2)
        """
        # Convert grid points to JAX arrays
        self.grid_points = [jnp.asarray(gp) for gp in grid_points]
        self.ndim = len(self.grid_points)
        self.method = method
        self.n_out = n_out if n_out is not None else 1
        self.name = name if name is not None else f"interp_{self.ndim}d_out{self.n_out}"

        # Convert values to JAX array
        values_array = jnp.asarray(values)

        # Handle vector output case
        if self.n_out > 1:
            # Check if values have the right shape
            if values_array.ndim == self.ndim + 1:
                # Last dimension is output dimension
                if values_array.shape[-1] != self.n_out:
                    raise ValueError(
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
            if values_array.size == jnp.prod(jnp.array(grid_shape)):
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

    def __call__(self, coords: list[Array]) -> Array:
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
                f"Backend: JAX {self.name}",
            )

        # Stack coordinates
        coord_array = jnp.stack(coords, axis=-1)

        # Evaluate interpolation
        if self.n_out > 1:
            results = []
            for interp in self.interpolators:
                result = interp(coord_array)
                results.append(result)
            return jnp.stack(results, axis=-1).squeeze()
        else:
            result = self.interpolator(coord_array)
            return result.squeeze()


class JAXBackend(MathBackend[Array]):
    """JAX 数学后端实现。"""

    @staticmethod
    def vector(data: Any) -> Array:
        # Handle nested lists/arrays of Array elements
        if isinstance(data, (list, tuple)):
            # 1D array: use jnp.concatenate
            return jnp.concatenate([jnp.atleast_1d(d) for d in data])
        return jnp.array(data)

    @staticmethod
    def matrix(data: Any) -> Array:
        # Handle nested lists/arrays of Array elements
        if isinstance(data, (list, tuple)):
            # Check if it's a 2D structure
            if len(data) > 0 and isinstance(data[0], (list, tuple)):
                # 2D array: use horzcat on rows, then vertcat
                rows = [
                    jnp.hstack(row) if isinstance(row, (list, tuple)) else row
                    for row in data
                ]
                return jnp.vstack(rows)
        elif isinstance(data, np.ndarray):
            if data.ndim == 2:
                return jnp.array(data)
            else:
                raise BackendError(
                    "Input np.ndarray must be 2D for matrix creation.",
                    "Backend: JAX",
                )
        raise BackendError(
            "Input data must be a 2D list or tuple or np.ndarray for matrix creation.",
            "Backend: JAX",
        )

    @staticmethod
    def asarray(data: Any) -> Array:
        """转为 JAX Array"""
        return jnp.array(data)

    @staticmethod
    def to_numpy(data: Array) -> np.ndarray | float:
        """转为 Numpy (会触发 Device -> Host 拷贝)"""
        arr = np.array(data)
        if arr.size == 1:
            return float(arr.item())
        return arr

    @staticmethod
    def concatenate(arrays: list[Array], axis: int = 0) -> Array:
        return jnp.concatenate(arrays, axis=axis)

    @staticmethod
    def reshape(x: Array, shape: tuple[int, ...]) -> Array:
        return jnp.reshape(x, shape)

    @staticmethod
    def to_float(x: Array) -> float:
        return float(x.item())

    @staticmethod
    def zeros(shape: tuple[int, ...]) -> Array:
        return jnp.zeros(shape)

    @staticmethod
    def zeros_like(x: Array) -> Array:
        return jnp.zeros_like(x)

    @staticmethod
    def eye(n: int) -> Array:
        return jnp.eye(n)

    @staticmethod
    def max(x: Array, y: Array | float) -> Array:
        return jnp.maximum(x, y)

    @staticmethod
    def min(x: Array, y: Array | float) -> Array:
        return jnp.minimum(x, y)

    @staticmethod
    def sqrt(x: Array) -> Array:
        return jnp.sqrt(x)

    @staticmethod
    def power(x: Array, exponent: float) -> Array:
        return jnp.power(x, exponent)

    @staticmethod
    def norm(x: Array, ord: int | float = 2) -> Array:
        return jnp.linalg.norm(x, ord=ord)

    @staticmethod
    def sum(x: Array, axis: int | None = None) -> Array:
        return jnp.sum(x, axis=axis)

    @staticmethod
    def log(x: Array) -> Array:
        return jnp.log(x)

    @staticmethod
    def round(x: Array) -> Array:
        return jnp.round(x)

    @staticmethod
    def clip(
        x: Array, lower: Array | np.ndarray | float, upper: Array | np.ndarray | float
    ) -> Array:
        return jnp.clip(x, lower, upper)

    @staticmethod
    def cross(a: Array, b: Array) -> Array:
        return jnp.cross(a, b)

    @staticmethod
    def dot(a: Array, b: Array) -> Array:
        return jnp.dot(a, b)

    @staticmethod
    def matmul(a: Array | np.ndarray, b: Array) -> Array:
        return jnp.matmul(a, b)

    @staticmethod
    def hadamard(a: Array, b: Array) -> Array:
        return a * b

    @staticmethod
    def transpose(x: Array) -> Array:
        return jnp.transpose(x)

    @staticmethod
    def sin(x: Array) -> Array:
        return jnp.sin(x)

    @staticmethod
    def cos(x: Array) -> Array:
        return jnp.cos(x)

    @staticmethod
    def tan(x: Array) -> Array:
        return jnp.tan(x)

    @staticmethod
    def asin(x: Array) -> Array:
        return jnp.arcsin(x)

    @staticmethod
    def acos(x: Array) -> Array:
        return jnp.arccos(x)

    @staticmethod
    def atan2(x: Array, y: Array) -> Array:
        return jnp.arctan2(x, y)

    @staticmethod
    def radians(x: Array) -> Array:
        return x * (jnp.pi / 180.0)

    @staticmethod
    def degrees(x: Array) -> Array:
        return x * (180.0 / jnp.pi)

    @staticmethod
    def abs(x: Array) -> Array:
        return jnp.sqrt(x * x + 1e-12)

    @staticmethod
    def sign(x: Array) -> Array:
        x_abs = JAXBackend.abs(x)
        return x / x_abs

    @staticmethod
    def if_else(
        condition: Array, if_true: Array | float, if_false: Array | float
    ) -> Array:
        return jnp.where(condition, if_true, if_false)

    @staticmethod
    def logic_and(x: Array, y: Array) -> Array:
        return jnp.logical_and(x, y)

    @staticmethod
    def logic_or(x: Array, y: Array) -> Array:
        return jnp.logical_or(x, y)

    @staticmethod
    def logic_not(x: Array) -> Array:
        return jnp.logical_not(x)

    @staticmethod
    def get_at(array: Array, indices: Index | Array) -> Array:
        return array[indices]

    @staticmethod
    def update_at(array: Array, indices: Index | Array, value: Array | float) -> Array:
        return array.at[indices].set(value)

    @staticmethod
    def add_at(array: Array, indices: Index | Array, value: Array | float) -> Array:
        return array.at[indices].add(value)

    @staticmethod
    def polyval(coeffs: np.ndarray, x: Array) -> Array:
        return jnp.polyval(coeffs, x)

    @staticmethod
    def create_interpolator(
        grid_points: list[np.ndarray],
        values: np.ndarray,
        method: str = "linear",
        n_out: int | None = None,
        name: str | None = None,
    ) -> JAXInterpolator:
        return JAXInterpolator(grid_points, values, method, name, n_out)
