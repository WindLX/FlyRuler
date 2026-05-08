"""
JAX Backend for FlyRuler

用于高性能数值计算和自动微分的 JAX 实现后端。
"""

from typing import Any, Callable, Literal

import jax.numpy as jnp
import numpy as np
from fly_ruler_core.core import IndexExpr, Interpolator, MathBackend
from jax import Array, lax
from jax.scipy.interpolate import RegularGridInterpolator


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
        method: Literal["linear", "nearest"] = "linear",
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
        """
        self.grid_points = [jnp.asarray(gp) for gp in grid_points]
        self.ndim = len(self.grid_points)
        self.method = method
        self.n_out = n_out if n_out is not None else 1
        self.name = name if name is not None else f"interp_{self.ndim}d_out{self.n_out}"

        values_array = jnp.asarray(values)

        # Handle vector output case
        if self.n_out > 1:
            if values_array.ndim == self.ndim + 1:
                if values_array.shape[-1] != self.n_out:
                    raise RuntimeError(
                        f"Last dimension of values ({values_array.shape[-1]}) "
                        f"must match n_out ({self.n_out})"
                    )
                self.values = values_array
            else:
                grid_shape = tuple(len(gp) for gp in self.grid_points)
                expected_shape = grid_shape + (self.n_out,)
                self.values = values_array.reshape(expected_shape)
        else:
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
            raise RuntimeError(
                f"Expected {self.ndim} coordinates, got {len(coords)}",
            )

        coord_array = jnp.stack(coords, axis=-1)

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
    """
    JAX implementation of MathBackend.

    适用于:
    - 高性能数值计算
    - 自动微分
    - GPU/TPU 加速
    """

    # --- Constants & Creation ---

    @staticmethod
    def asarray(data: Any) -> np.ndarray:
        """Convert JAX array to numpy array."""
        if isinstance(data, Array):
            return np.asarray(data)
        return np.asarray(data)

    @staticmethod
    def scalar(value: float) -> Array:
        return jnp.array(value)

    @staticmethod
    def vector(data: Any) -> Array:
        if isinstance(data, (list, tuple)):
            return jnp.concatenate([jnp.atleast_1d(d) for d in data])
        return jnp.asarray(data).flatten()

    @staticmethod
    def matrix(data: Any) -> Array:
        if isinstance(data, (list, tuple)):
            if len(data) > 0 and isinstance(data[0], (list, tuple)):
                rows = [
                    jnp.hstack(row) if isinstance(row, (list, tuple)) else row
                    for row in data
                ]
                return jnp.vstack(rows)
        elif isinstance(data, np.ndarray) and data.ndim == 2:
            return jnp.array(data)
        return jnp.asarray(data)

    @staticmethod
    def zeros(shape: tuple[int, ...]) -> Array:
        return jnp.zeros(shape)

    @staticmethod
    def zeros_like(x: Array) -> Array:
        return jnp.zeros_like(x)

    @staticmethod
    def ones(shape: tuple[int, ...]) -> Array:
        return jnp.ones(shape)

    @staticmethod
    def ones_like(x: Array) -> Array:
        return jnp.ones_like(x)

    @staticmethod
    def eye(n: int) -> Array:
        return jnp.eye(n)

    # --- Shape Manipulation ---

    @staticmethod
    def reshape(x: Array, shape: tuple[int, ...]) -> Array:
        return jnp.reshape(x, shape)

    @staticmethod
    def concatenate(arrays: list[Array], axis: int = 0) -> Array:
        return jnp.concatenate(arrays, axis=axis)

    @staticmethod
    def stack(arrays: list[Array], axis: int = 0) -> Array:
        return jnp.stack(arrays, axis=axis)

    @staticmethod
    def flatten(x: Array) -> Array:
        return jnp.asarray(x).flatten()

    @staticmethod
    def split(
        x: Array, indices_or_sections: int | list[int], axis: int = 0
    ) -> list[Array]:
        return list(jnp.split(x, indices_or_sections, axis=axis))

    @staticmethod
    def squeeze(x: Array, axis: int | None = None) -> Array:
        return jnp.squeeze(x, axis=axis)

    @staticmethod
    def unsqueeze(x: Array, axis: int) -> Array:
        return jnp.expand_dims(x, axis=axis)

    @staticmethod
    def expand_dims(x: Array, axis: int) -> Array:
        return jnp.expand_dims(x, axis=axis)

    # --- Element-wise Operations ---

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
    def atan(x: Array) -> Array:
        return jnp.arctan(x)

    @staticmethod
    def atan2(x: Array, y: Array) -> Array:
        return jnp.arctan2(x, y)

    @staticmethod
    def radians(x: Array) -> Array:
        return jnp.radians(x)

    @staticmethod
    def degrees(x: Array) -> Array:
        return jnp.degrees(x)

    @staticmethod
    def sinh(x: Array) -> Array:
        return jnp.sinh(x)

    @staticmethod
    def cosh(x: Array) -> Array:
        return jnp.cosh(x)

    @staticmethod
    def tanh(x: Array) -> Array:
        return jnp.tanh(x)

    @staticmethod
    def asinh(x: Array) -> Array:
        return jnp.arcsinh(x)

    @staticmethod
    def acosh(x: Array) -> Array:
        return jnp.arccosh(x)

    @staticmethod
    def atanh(x: Array) -> Array:
        return jnp.arctanh(x)

    @staticmethod
    def abs(x: Array) -> Array:
        return jnp.abs(x)

    @staticmethod
    def sign(x: Array) -> Array:
        return jnp.sign(x)

    @staticmethod
    def sqrt(x: Array) -> Array:
        return jnp.sqrt(x)

    @staticmethod
    def exp(x: Array) -> Array:
        return jnp.exp(x)

    @staticmethod
    def power(x: Array, y: Array | float) -> Array:
        return jnp.power(x, y)

    @staticmethod
    def log(x: Array) -> Array:
        return jnp.log(x)

    @staticmethod
    def log10(x: Array) -> Array:
        return jnp.log10(x)

    @staticmethod
    def ceil(x: Array) -> Array:
        return jnp.ceil(x)

    @staticmethod
    def floor(x: Array) -> Array:
        return jnp.floor(x)

    @staticmethod
    def round(x: Array) -> Array:
        return jnp.round(x)

    @staticmethod
    def max(x: Array, y: Array | float) -> Array:
        return jnp.maximum(x, y)

    @staticmethod
    def min(x: Array, y: Array | float) -> Array:
        return jnp.minimum(x, y)

    @staticmethod
    def clip(
        x: Array,
        lower: Array | np.ndarray | float,
        upper: Array | np.ndarray | float,
    ) -> Array:
        return jnp.clip(x, lower, upper)

    # --- Linear Algebra Operations ---

    @staticmethod
    def matmul(a: Array | np.ndarray, b: Array) -> Array:
        return jnp.matmul(a, b)

    @staticmethod
    def transpose(x: Array) -> Array:
        return jnp.transpose(x)

    @staticmethod
    def dot(a: Array, b: Array) -> Array:
        return jnp.dot(a, b)

    @staticmethod
    def cross(a: Array, b: Array) -> Array:
        return jnp.cross(a, b)

    @staticmethod
    def hadamard(a: Array, b: Array) -> Array:
        return a * b

    @staticmethod
    def det(x: Array) -> Array:
        return jnp.linalg.det(x)

    @staticmethod
    def inv(x: Array) -> Array:
        return jnp.linalg.inv(x)

    @staticmethod
    def norm(x: Array, ord: int | float = 2) -> Array:
        return jnp.linalg.norm(x, ord=ord)

    @staticmethod
    def solve(a: Array, b: Array) -> Array:
        return jnp.linalg.solve(a, b)

    @staticmethod
    def eig(x: Array) -> tuple[Array, Array]:
        eigenvalues, eigenvectors = jnp.linalg.eig(x)
        return eigenvalues, eigenvectors

    @staticmethod
    def svd(x: Array) -> tuple[Array, Array, Array]:
        U, S, Vh = jnp.linalg.svd(x)
        return U, S, Vh

    @staticmethod
    def pinv(x: Array) -> Array:
        return jnp.linalg.pinv(x)

    @staticmethod
    def lu(x: Array) -> tuple[Array, Array, Array]:
        from jax.scipy import linalg as jax_linalg

        P, L, U = jax_linalg.lu(x)
        return P, L, U

    @staticmethod
    def cholesky(x: Array) -> Array:
        return jnp.linalg.cholesky(x)

    @staticmethod
    def qr(x: Array) -> tuple[Array, Array]:
        Q, R = jnp.linalg.qr(x)
        return Q, R

    # --- Logical Operations ---

    @staticmethod
    def if_else(
        condition: Array,
        if_true: Array | float,
        if_false: Array | float,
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

    # --- Reduction ---

    @staticmethod
    def sum(x: Array, axis: int | None = None) -> Array:
        return jnp.sum(x, axis=axis)

    @staticmethod
    def mean(x: Array, axis: int | None = None) -> Array:
        return jnp.mean(x, axis=axis)

    @staticmethod
    def prod(x: Array, axis: int | None = None) -> Array:
        return jnp.prod(x, axis=axis)

    @staticmethod
    def max_reduce(x: Array, axis: int | None = None) -> Array:
        return jnp.max(x, axis=axis)

    @staticmethod
    def min_reduce(x: Array, axis: int | None = None) -> Array:
        return jnp.min(x, axis=axis)

    @staticmethod
    def argmax(x: Array, axis: int | None = None) -> Array:
        return jnp.argmax(x, axis=axis)

    @staticmethod
    def argmin(x: Array, axis: int | None = None) -> Array:
        return jnp.argmin(x, axis=axis)

    # --- Advanced Functions ---

    @staticmethod
    def get_at(x: Array, indices: IndexExpr) -> Array:
        return x[indices]

    @staticmethod
    def update_at(x: Array, indices: IndexExpr, values: Array | float) -> Array:
        return x.at[indices].set(values)

    @staticmethod
    def add_at(x: Array, indices: IndexExpr, values: Array | float) -> Array:
        return x.at[indices].add(values)

    @staticmethod
    def polyval(coeffs: np.ndarray, x: Array) -> Array:
        return jnp.polyval(coeffs, x)

    @staticmethod
    def create_interpolator(
        grid_points: list[np.ndarray],
        values: np.ndarray,
        method: Literal["linear", "nearest"] = "linear",
        n_out: int | None = None,
        name: str | None = None,
    ) -> JAXInterpolator:
        return JAXInterpolator(grid_points, values, method, name, n_out)

    @staticmethod
    def stop_gradient(x: Array) -> Array:
        return lax.stop_gradient(x)

    @staticmethod
    def ste(forward_value: Array, backward_value: Array) -> Array:
        """
        Straight-Through Estimator: use forward value in forward pass,
        backward value in backward pass.
        """
        return forward_value + lax.stop_gradient(backward_value - forward_value)

    @staticmethod
    def custom_call(
        func: Callable,
        args: list[Array],
        kwargs: dict[str, Any] | None = None,
        name: str | None = None,
    ) -> list[Array]:
        kwargs = kwargs or {}
        result = func(*args, **kwargs)
        if isinstance(result, (list, tuple)):
            return list(result)
        return [result]
