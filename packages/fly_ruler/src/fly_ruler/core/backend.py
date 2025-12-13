from typing import Protocol, Any, runtime_checkable
from abc import abstractmethod

import numpy as np

from .types import Mou, Index


@runtime_checkable
class Interpolator(Protocol[Mou]):
    """
    Protocol for an interpolator function.
    """

    def __call__(self, coords: list[Mou]) -> Mou: ...


@runtime_checkable
class MathBackend(Protocol[Mou]):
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

    @staticmethod
    @abstractmethod
    def vector(data: Any) -> Mou:
        """
        Create a 1D array (vector) from the given data.
        """
        ...

    @staticmethod
    @abstractmethod
    def matrix(data: Any) -> Mou:
        """
        Create a 2D array (matrix) from the given data.
        """
        ...

    @staticmethod
    @abstractmethod
    def concatenate(arrays: list[Mou], axis: int = 0) -> Mou:
        """Concatenate a list of arrays along an existing axis."""
        ...

    @staticmethod
    @abstractmethod
    def reshape(x: Mou, shape: tuple[int, ...]) -> Mou:
        """
        Reshape the array to the specified shape.
        Ensures consistency between flatten (vector) and unflatten operations.
        """
        ...

    @staticmethod
    @abstractmethod
    def asarray(data: Any) -> Any:
        """
        将 Python/Numpy 数据转换为该后端的高性能数值格式。
        用于 Executor 在仿真循环开始前将数据搬运到计算设备/格式。
        CasADi -> ca.DM
        JAX    -> jax.Array
        """
        ...

    @staticmethod
    @abstractmethod
    def to_numpy(data: Mou) -> np.ndarray | float:
        """
        将后端数据转回 Numpy，用于存盘或绘图。
        """
        ...

    @staticmethod
    @abstractmethod
    def to_float(x: Mou) -> float:
        """
        Convert a single-element backend-specific array to a float.
        """
        ...

    @staticmethod
    @abstractmethod
    def zeros(shape: tuple[int, ...]) -> Mou:
        """
        Create an array of zeros with the specified shape.
        """
        ...

    @staticmethod
    @abstractmethod
    def zeros_like(x: Mou) -> Mou:
        """
        Create an array of zeros with the same shape as x.
        """
        ...

    @staticmethod
    @abstractmethod
    def eye(n: int) -> Mou:
        """
        Create an identity matrix of size n x n.
        """
        ...

    @staticmethod
    @abstractmethod
    def max(x: Mou, y: Mou | float) -> Mou:
        """
        Create an array containing the element-wise maximum of x and y.
        """
        ...

    @staticmethod
    @abstractmethod
    def min(x: Mou, y: Mou | float) -> Mou:
        """
        Create an array containing the element-wise minimum of x and y.
        """
        ...

    @staticmethod
    @abstractmethod
    def sqrt(x: Mou) -> Mou:
        """
        Create an array containing the element-wise square root of x.
        """
        ...

    @staticmethod
    @abstractmethod
    def power(x: Mou, exponent: float) -> Mou:
        """
        Compute the element-wise power of x raised to the given exponent.
        """
        ...

    @staticmethod
    @abstractmethod
    def norm(x: Mou, ord: int | float = 2) -> Mou:
        """
        Compute the norm of the array x with the specified order.
        """
        ...

    @staticmethod
    @abstractmethod
    def sum(x: Mou, axis: int | None = None) -> Mou:
        """
        Compute the sum of array elements over a given axis.
        """
        ...

    @staticmethod
    @abstractmethod
    def log(x: Mou) -> Mou:
        """
        Compute the element-wise natural logarithm of x.
        """
        ...

    @staticmethod
    @abstractmethod
    def round(x: Mou) -> Mou:
        """
        Compute the element-wise rounding of x to the nearest integer.
        """
        ...

    @staticmethod
    @abstractmethod
    def clip(
        x: Mou,
        lower: Mou | np.ndarray | float,
        upper: Mou | np.ndarray | float,
    ) -> Mou:
        """
        Clip the values in x to be within the range [lower, upper].
        """
        ...

    @staticmethod
    @abstractmethod
    def cross(a: Mou, b: Mou) -> Mou:
        """
        Compute the cross product of two vectors.
        """
        ...

    @staticmethod
    @abstractmethod
    def dot(a: Mou, b: Mou) -> Mou:
        """
        Compute the dot product of two vectors.
        """
        ...

    @staticmethod
    @abstractmethod
    def matmul(a: Mou | np.ndarray, b: Mou) -> Mou:
        """
        Perform matrix multiplication between two arrays.
        """
        ...

    @staticmethod
    @abstractmethod
    def hadamard(a: Mou, b: Mou) -> Mou:
        """
        Compute the element-wise (Hadamard) product of two arrays.
        """
        ...

    @staticmethod
    @abstractmethod
    def transpose(x: Mou) -> Mou:
        """
        Transpose the given array.
        """
        ...

    @staticmethod
    @abstractmethod
    def sin(x: Mou) -> Mou:
        """
        Compute the element-wise sine of x.
        """
        ...

    @staticmethod
    @abstractmethod
    def cos(x: Mou) -> Mou:
        """
        Compute the element-wise cosine of x.
        """
        ...

    @staticmethod
    @abstractmethod
    def tan(x: Mou) -> Mou:
        """
        Compute the element-wise tangent of x.
        """
        ...

    @staticmethod
    @abstractmethod
    def asin(x: Mou) -> Mou:
        """
        Compute the element-wise arcsine of x.
        """
        ...

    @staticmethod
    @abstractmethod
    def acos(x: Mou) -> Mou:
        """
        Compute the element-wise arccosine of x.
        """
        ...

    @staticmethod
    @abstractmethod
    def atan2(x: Mou, y: Mou) -> Mou:
        """
        Compute the element-wise arctangent of x and y.
        """
        ...

    @staticmethod
    @abstractmethod
    def radians(x: Mou) -> Mou:
        """
        Convert degrees to radians.
        """
        ...

    @staticmethod
    @abstractmethod
    def degrees(x: Mou) -> Mou:
        """
        Convert radians to degrees.
        """
        ...

    @staticmethod
    @abstractmethod
    def abs(x: Mou) -> Mou:
        """
        Compute the element-wise absolute value of x.
        """
        ...

    @staticmethod
    @abstractmethod
    def sign(x: Mou) -> Mou:
        """
        Compute the element-wise sign of x.
        """
        ...

    @staticmethod
    @abstractmethod
    def if_else(
        condition: Mou,
        if_true: Mou | float,
        if_false: Mou | float,
    ) -> Mou:
        """
        Element-wise selection between if_true and if_false based on the condition.
        """
        ...

    @staticmethod
    @abstractmethod
    def logic_and(x: Mou, y: Mou) -> Mou:
        """
        Compute the element-wise logical AND of x and y.
        """
        ...

    @staticmethod
    @abstractmethod
    def logic_or(x: Mou, y: Mou) -> Mou:
        """
        Compute the element-wise logical OR of x and y.
        """
        ...

    @staticmethod
    @abstractmethod
    def logic_not(x: Mou) -> Mou:
        """
        Compute the element-wise logical NOT of x.
        """
        ...

    @staticmethod
    @abstractmethod
    def get_at(array: Mou, indices: Index | Mou) -> Mou:
        """
        Returns a new array with elements selected at the specified indices.
        """
        ...

    @staticmethod
    @abstractmethod
    def update_at(array: Mou, indices: Index | Mou, value: Mou | float) -> Mou:
        """Returns a new array with the value updated at the specified index."""
        ...

    @staticmethod
    @abstractmethod
    def add_at(array: Mou, indices: Index | Mou, value: Mou | float) -> Mou:
        """Returns a new array with the value added at the specified index."""
        ...

    @staticmethod
    @abstractmethod
    def polyval(coeffs: np.ndarray, x: Mou) -> Mou:
        """
        Evaluate a polynomial at given points.
        """
        ...

    @staticmethod
    @abstractmethod
    def create_interpolator(
        grid_points: list[np.ndarray],
        values: np.ndarray,
        method: str = "linear",
        n_out: int | None = None,
        name: str | None = None,
    ) -> Interpolator:
        """
        Create an interpolator for given grid points and values.
        """
        ...
