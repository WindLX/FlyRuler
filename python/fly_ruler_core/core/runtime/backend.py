from abc import ABC, abstractmethod
from typing import Any, Callable, Generic, Literal

import numpy as np

from .types import IndexExpr, Symbol


class Interpolator(Generic[Symbol]):
    """
    Protocol for an interpolator function.
    """

    def __call__(self, coords: list[Symbol]) -> Symbol: ...  # type: ignore[empty-body]


class MathBackend(Generic[Symbol], ABC):
    """
    Mathematical Backend Protocol for Framework-Agnostic Computations.

    This protocol defines a common interface for mathematical operations that can be
    implemented by different backends (e.g., NumPy, CasADi, JAX). It enables writing
    dynamics code that is independent of the underlying computational framework.

    The protocol supports:
    - Array creation (vectors, matrices, zeros, identity)
    - Element-wise operations (max, min, sqrt, clip, abs, sign)
    - Mathematical functions (trigonometric, inverse trigonometric)
    - Linear algebra operations (cross product, dot product)
    - Logical operations (and, or, not, if_else)
    - Array manipulation (vertcat, update_at, add_at, flatten)
    - Interpolation and polynomial evaluation
    - Angle conversions (radians, degrees)

    Type Parameters
    ---------------
    MathOptUnit : TypeVar
        The array type used by the specific backend implementation.

    Notes
    -----
    All methods are static and abstract, requiring concrete implementations
    for each backend. Implementations should maintain consistent behavior
    across different backends to ensure portability.
    """

    # --- Constants & Creation ---

    @staticmethod
    @abstractmethod
    def asarray(data: Any) -> np.ndarray:
        """
        Convert backend-specific array type to numpy array.
        This is used for data recording and serialization.
        """
        ...

    @staticmethod
    @abstractmethod
    def scalar(value: float) -> Symbol:
        """
        Create a scalar symbol from a float value.
        """
        ...

    @staticmethod
    @abstractmethod
    def vector(data: Any) -> Symbol:
        """
        Create a 1D array (vector) from the given data.
        """
        ...

    @staticmethod
    @abstractmethod
    def matrix(data: Any) -> Symbol:
        """
        Create a 2D array (matrix) from the given data.
        """
        ...

    @staticmethod
    @abstractmethod
    def zeros(shape: tuple[int, ...]) -> Symbol:
        """
        Create an array of zeros with the specified shape.
        """
        ...

    @staticmethod
    @abstractmethod
    def zeros_like(x: Symbol) -> Symbol:
        """
        Create an array of zeros with the same shape as x.
        """
        ...

    @staticmethod
    @abstractmethod
    def ones(shape: tuple[int, ...]) -> Symbol:
        """
        Create an array of ones with the specified shape.
        """
        ...

    @staticmethod
    @abstractmethod
    def ones_like(x: Symbol) -> Symbol:
        """
        Create an array of ones with the same shape as x.
        """
        ...

    @staticmethod
    @abstractmethod
    def eye(n: int) -> Symbol:
        """
        Create an identity matrix of size n x n.
        """
        ...

    # --- Shape Manipulation ---

    @staticmethod
    @abstractmethod
    def reshape(x: Symbol, shape: tuple[int, ...]) -> Symbol:
        """
        Reshape the array to the specified shape.
        Ensures consistency between flatten (vector) and unflatten operations.
        """
        ...

    @staticmethod
    @abstractmethod
    def concatenate(arrays: list[Symbol], axis: int = 0) -> Symbol:
        """Concatenate a list of arrays along an existing axis."""
        ...

    @staticmethod
    @abstractmethod
    def stack(arrays: list[Symbol], axis: int = 0) -> Symbol:
        """Stack a list of arrays along a new axis."""
        ...

    @staticmethod
    @abstractmethod
    def flatten(x: Symbol) -> Symbol:
        """
        Flatten the array into a 1D array.
        Ensures consistency between flatten (vector) and unflatten operations.
        """
        ...

    @staticmethod
    @abstractmethod
    def split(
        x: Symbol, indices_or_sections: int | list[int], axis: int = 0
    ) -> list[Symbol]:
        """
        Split an array into multiple sub-arrays.
        """
        ...

    @staticmethod
    @abstractmethod
    def squeeze(x: Symbol, axis: int | None = None) -> Symbol:
        """
        Remove single-dimensional entries from the shape of an array.
        """
        ...

    @staticmethod
    @abstractmethod
    def unsqueeze(x: Symbol, axis: int) -> Symbol:
        """
        Add a single-dimensional entry to the shape of an array.
        """
        ...

    @staticmethod
    @abstractmethod
    def expand_dims(x: Symbol, axis: int) -> Symbol:
        """
        Expand the shape of an array by adding a new axis.
        """
        ...

    # --- Element-wise Operations ---

    @staticmethod
    @abstractmethod
    def sin(x: Symbol) -> Symbol:
        """
        Compute the element-wise sine of x.
        """
        ...

    @staticmethod
    @abstractmethod
    def cos(x: Symbol) -> Symbol:
        """
        Compute the element-wise cosine of x.
        """
        ...

    @staticmethod
    @abstractmethod
    def tan(x: Symbol) -> Symbol:
        """
        Compute the element-wise tangent of x.
        """
        ...

    @staticmethod
    @abstractmethod
    def asin(x: Symbol) -> Symbol:
        """
        Compute the element-wise arcsine of x.
        """
        ...

    @staticmethod
    @abstractmethod
    def acos(x: Symbol) -> Symbol:
        """
        Compute the element-wise arccosine of x.
        """
        ...

    @staticmethod
    @abstractmethod
    def atan(x: Symbol) -> Symbol:
        """
        Compute the element-wise arctangent of x.
        """
        ...

    @staticmethod
    @abstractmethod
    def atan2(x: Symbol, y: Symbol) -> Symbol:
        """
        Compute the element-wise arctangent of x and y.
        """
        ...

    @staticmethod
    @abstractmethod
    def radians(x: Symbol) -> Symbol:
        """
        Convert degrees to radians.
        """
        ...

    @staticmethod
    @abstractmethod
    def degrees(x: Symbol) -> Symbol:
        """
        Convert radians to degrees.
        """
        ...

    @staticmethod
    @abstractmethod
    def sinh(x: Symbol) -> Symbol:
        """
        Compute the element-wise hyperbolic sine of x.
        """
        ...

    @staticmethod
    @abstractmethod
    def cosh(x: Symbol) -> Symbol:
        """
        Compute the element-wise hyperbolic cosine of x.
        """
        ...

    @staticmethod
    @abstractmethod
    def tanh(x: Symbol) -> Symbol:
        """
        Compute the element-wise hyperbolic tangent of x.
        """
        ...

    @staticmethod
    @abstractmethod
    def asinh(x: Symbol) -> Symbol:
        """
        Compute the element-wise inverse hyperbolic sine of x.
        """
        ...

    @staticmethod
    @abstractmethod
    def acosh(x: Symbol) -> Symbol:
        """
        Compute the element-wise inverse hyperbolic cosine of x.
        """
        ...

    @staticmethod
    @abstractmethod
    def atanh(x: Symbol) -> Symbol:
        """
        Compute the element-wise inverse hyperbolic tangent of x.
        """
        ...

    @staticmethod
    @abstractmethod
    def abs(x: Symbol) -> Symbol:
        """
        Compute the element-wise absolute value of x.
        """
        ...

    @staticmethod
    @abstractmethod
    def sign(x: Symbol) -> Symbol:
        """
        Compute the element-wise sign of x.
        """
        ...

    @staticmethod
    @abstractmethod
    def sqrt(x: Symbol) -> Symbol:
        """
        Create an array containing the element-wise square root of x.
        """
        ...

    @staticmethod
    @abstractmethod
    def exp(x: Symbol) -> Symbol:
        """
        Compute the element-wise exponential of x.
        """
        ...

    @staticmethod
    @abstractmethod
    def power(x: Symbol, y: Symbol | float) -> Symbol:
        """
        Compute the element-wise power of x raised to y.
        """
        ...

    @staticmethod
    @abstractmethod
    def log(x: Symbol) -> Symbol:
        """
        Compute the element-wise natural logarithm of x.
        """
        ...

    @staticmethod
    @abstractmethod
    def log10(x: Symbol) -> Symbol:
        """
        Compute the element-wise base-10 logarithm of x.
        """
        ...

    @staticmethod
    @abstractmethod
    def ceil(x: Symbol) -> Symbol:
        """
        Compute the element-wise ceiling of x.
        """
        ...

    @staticmethod
    @abstractmethod
    def floor(x: Symbol) -> Symbol:
        """
        Compute the element-wise floor of x.
        """
        ...

    @staticmethod
    @abstractmethod
    def round(x: Symbol) -> Symbol:
        """
        Compute the element-wise rounding of x to the nearest integer.
        """
        ...

    @staticmethod
    @abstractmethod
    def max(x: Symbol, y: Symbol | float) -> Symbol:
        """
        Create an array containing the element-wise maximum of x and y.
        """
        ...

    @staticmethod
    @abstractmethod
    def min(x: Symbol, y: Symbol | float) -> Symbol:
        """
        Create an array containing the element-wise minimum of x and y.
        """
        ...

    @staticmethod
    @abstractmethod
    def clip(
        x: Symbol,
        lower: Symbol | np.ndarray | float,
        upper: Symbol | np.ndarray | float,
    ) -> Symbol:
        """
        Clip the values in x to be within the range [lower, upper].
        """
        ...

    # --- Linear Algebra Operations ---

    @staticmethod
    @abstractmethod
    def matmul(a: Symbol | np.ndarray, b: Symbol) -> Symbol:
        """
        Perform matrix multiplication between two arrays.
        """
        ...

    @staticmethod
    @abstractmethod
    def transpose(x: Symbol) -> Symbol:
        """
        Transpose the given array.
        """
        ...

    @staticmethod
    @abstractmethod
    def dot(a: Symbol, b: Symbol) -> Symbol:
        """
        Compute the dot product of two vectors.
        """
        ...

    @staticmethod
    @abstractmethod
    def cross(a: Symbol, b: Symbol) -> Symbol:
        """
        Compute the cross product of two vectors.
        """
        ...

    @staticmethod
    @abstractmethod
    def hadamard(a: Symbol, b: Symbol) -> Symbol:
        """
        Compute the element-wise (Hadamard) product of two arrays.
        """
        ...

    @staticmethod
    @abstractmethod
    def det(x: Symbol) -> Symbol:
        """
        Compute the determinant of a square matrix.
        """
        ...

    @staticmethod
    @abstractmethod
    def inv(x: Symbol) -> Symbol:
        """
        Compute the inverse of a square matrix.
        """
        ...

    @staticmethod
    @abstractmethod
    def norm(x: Symbol, ord: int | float = 2) -> Symbol:
        """
        Compute the norm of the array x with the specified order.
        """
        ...

    @staticmethod
    @abstractmethod
    def solve(a: Symbol, b: Symbol) -> Symbol:
        """
        Solve the linear matrix equation ax = b for x.
        """
        ...

    @staticmethod
    @abstractmethod
    def eig(x: Symbol) -> tuple[Symbol, Symbol]:
        """
        Compute the eigenvalues and right eigenvectors of a square matrix.
        Returns a tuple (eigenvalues, eigenvectors).
        """
        ...

    @staticmethod
    @abstractmethod
    def svd(x: Symbol) -> tuple[Symbol, Symbol, Symbol]:
        """
        Perform Singular Value Decomposition (SVD) on a matrix.
        Returns a tuple (U, S, Vh) such that x = U * S * Vh.
        """
        ...

    @staticmethod
    @abstractmethod
    def pinv(x: Symbol) -> Symbol:
        """
        Compute the Moore-Penrose pseudo-inverse of a matrix.
        """
        ...

    @staticmethod
    @abstractmethod
    def lu(x: Symbol) -> tuple[Symbol, Symbol, Symbol]:
        """
        Perform LU decomposition of a matrix.
        Returns a tuple (P, L, U) where P is the permutation matrix,
        L is the lower triangular matrix, and U is the upper triangular matrix.
        """
        ...

    @staticmethod
    @abstractmethod
    def cholesky(x: Symbol) -> Symbol:
        """
        Perform Cholesky decomposition of a positive-definite matrix.
        Returns the lower triangular matrix L such that x = L * L^T.
        """
        ...

    @staticmethod
    @abstractmethod
    def qr(x: Symbol) -> tuple[Symbol, Symbol]:
        """
        Perform QR decomposition of a matrix.
        Returns a tuple (Q, R) where Q is an orthogonal matrix
        and R is an upper triangular matrix.
        """
        ...

    # --- Logical Operations ---

    @staticmethod
    @abstractmethod
    def if_else(
        condition: Symbol,
        if_true: Symbol | float,
        if_false: Symbol | float,
    ) -> Symbol:
        """
        Element-wise selection between if_true and if_false based on the condition.
        """
        ...

    @staticmethod
    @abstractmethod
    def logic_and(x: Symbol, y: Symbol) -> Symbol:
        """
        Compute the element-wise logical AND of x and y.
        """
        ...

    @staticmethod
    @abstractmethod
    def logic_or(x: Symbol, y: Symbol) -> Symbol:
        """
        Compute the element-wise logical OR of x and y.
        """
        ...

    @staticmethod
    @abstractmethod
    def logic_not(x: Symbol) -> Symbol:
        """
        Compute the element-wise logical NOT of x.
        """
        ...

    # --- Reduction ---

    @staticmethod
    @abstractmethod
    def sum(x: Symbol, axis: int | None = None) -> Symbol:
        """
        Compute the sum of array elements over a given axis.
        """
        ...

    @staticmethod
    @abstractmethod
    def mean(x: Symbol, axis: int | None = None) -> Symbol:
        """
        Compute the mean of array elements over a given axis.
        """
        ...

    @staticmethod
    @abstractmethod
    def prod(x: Symbol, axis: int | None = None) -> Symbol:
        """
        Compute the product of array elements over a given axis.
        """
        ...

    @staticmethod
    @abstractmethod
    def max_reduce(x: Symbol, axis: int | None = None) -> Symbol:
        """
        Compute the maximum of array elements over a given axis.
        """
        ...

    @staticmethod
    @abstractmethod
    def min_reduce(x: Symbol, axis: int | None = None) -> Symbol:
        """
        Compute the minimum of array elements over a given axis.
        """
        ...

    @staticmethod
    @abstractmethod
    def argmax(x: Symbol, axis: int | None = None) -> Symbol:
        """
        Compute the indices of the maximum values along an axis.
        """
        ...

    @staticmethod
    @abstractmethod
    def argmin(x: Symbol, axis: int | None = None) -> Symbol:
        """
        Compute the indices of the minimum values along an axis.
        """
        ...

    # --- Advanced Functions ---
    @staticmethod
    @abstractmethod
    def get_at(x: Symbol, indices: IndexExpr) -> Symbol:
        """
        Get elements from x at specified indices.
        """
        ...

    @staticmethod
    @abstractmethod
    def update_at(x: Symbol, indices: IndexExpr, values: Symbol) -> Symbol:
        """
        Update elements in x at specified indices with given values.
        """
        ...

    @staticmethod
    @abstractmethod
    def add_at(x: Symbol, indices: IndexExpr, values: Symbol) -> Symbol:
        """
        Add values to elements in x at specified indices.
        """
        ...

    @staticmethod
    @abstractmethod
    def polyval(coeffs: np.ndarray, x: Symbol) -> Symbol:
        """
        Evaluate a polynomial at given points.
        """
        ...

    @staticmethod
    @abstractmethod
    def create_interpolator(
        grid_points: list[np.ndarray],
        values: np.ndarray,
        method: Literal["linear", "nearest"] = "linear",
        n_out: int | None = None,
        name: str | None = None,
    ) -> Interpolator[Symbol]:
        """
        Create an interpolator for given grid points and values.
        """
        ...

    @staticmethod
    @abstractmethod
    def stop_gradient(x: Symbol) -> Symbol:
        """
        Stop the gradient propagation through x.
        """
        ...

    @staticmethod
    @abstractmethod
    def ste(forward_value: Symbol, backward_value: Symbol) -> Symbol:
        """
        Straight-Through Estimator (STE) operation.
        Uses forward_value in the forward pass and backward_value in the backward pass.
        """
        ...

    @staticmethod
    @abstractmethod
    def custom_call(
        func: Callable[..., Any],
        args: list[Symbol],
        kwargs: dict[str, Any] | None = None,
        name: str | None = None,
    ) -> list[Symbol]:
        """
        Call a custom function within the backend framework.
        """
        ...
