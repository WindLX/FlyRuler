"""
CasADi Backend for FlyRuler

用于符号计算和优化的 CasADi 实现后端。
"""

from typing import Any, Callable, Literal, cast

import casadi as ca
import numpy as np
from fly_ruler_core import IndexExpr, Interpolator, MathBackend


class CasADiInterpolator(Interpolator[ca.SX]):
    """
    Multi-dimensional interpolation table using CasADi's native interpolant.

    Supports 1D, 2D, and 3D interpolation with various methods.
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
        Initialize interpolation table using CasADi's interpolant.

        Args:
            grid_points: List of grid points for each dimension.
                        For 1D: [x_points]
                        For 2D: [x_points, y_points]
                        For 3D: [x_points, y_points, z_points]
            values: Function values at grid points.
                   For scalar output: flattened 1D array
                   For vector output: can be:
                     - Flattened 1D array (all outputs interleaved)
                     - ND array where last dimension is output dimension
            method: Interpolation method. Options:
                   - "linear": Linear interpolation (default)
                   - "bspline": B-spline interpolation
            name: Optional name for the interpolant function
            n_out: Number of output dimensions. If None, assumes scalar output.
                  If > 1, creates vector-valued interpolant.
        """
        # Convert grid points to list of lists (required by CasADi)
        self.grid_points: list[list[float]] = []
        for gp in grid_points:
            if isinstance(gp, ca.DM):
                self.grid_points.append(gp.full().flatten().tolist())
            elif isinstance(gp, list):
                self.grid_points.append(gp)
            else:
                self.grid_points.append(list(gp))

        self.ndim = len(self.grid_points)
        self.method = method
        self.n_out = n_out if n_out is not None else 1
        self.name = name if name is not None else f"interp_{self.ndim}d_out{self.n_out}"

        # Convert and process values
        if isinstance(values, np.ndarray):
            values_array = values
        elif isinstance(values, ca.DM):
            values_array = values.full()
        elif isinstance(values, list):
            values_array = np.array(values)
        else:
            values_array = np.array(values)

        # Handle vector output case
        if self.n_out > 1:
            if values_array.ndim == self.ndim + 1:
                if values_array.shape[-1] != self.n_out:
                    raise RuntimeError(
                        f"Last dimension of values ({values_array.shape[-1]}) "
                        f"must match n_out ({self.n_out})"
                    )
                values_reordered = np.moveaxis(values_array, -1, 0)
                values_list = values_reordered.flatten(order="F").tolist()
            else:
                values_list = values_array.flatten().tolist()
                expected_len = self.n_out * int(
                    np.prod([len(gp) for gp in self.grid_points])
                )
                if len(values_list) != expected_len:
                    raise RuntimeError(
                        f"For {self.n_out} outputs and grid shape "
                        f"{[len(gp) for gp in self.grid_points]}, "
                        f"expected {expected_len} values but got {len(values_list)}",
                    )
        else:
            if values_array.ndim > 1:
                values_list = values_array.flatten(order="F").tolist()
            else:
                values_list = values_array.flatten().tolist()

        # Create the interpolant function
        interp_name = (
            name if name is not None else f"interp_{self.ndim}d_out{self.n_out}"
        )
        opts = {"lookup_mode": [self.method] * self.ndim}
        self.interpolant = ca.interpolant(
            interp_name, method, self.grid_points, values_list, opts
        )

    def __call__(self, coords: list[ca.SX]) -> ca.SX:
        """
        Evaluate interpolation at given coordinates.

        Args:
            coords: Coordinates for evaluation
                   (x) for 1D, (x, y) for 2D, (x, y, z) for 3D

        Returns:
            Interpolated value(s).
        """
        if len(coords) != self.ndim:
            raise RuntimeError(f"Expected {self.ndim} coordinates, got {len(coords)}")

        coord_vec = ca.vertcat(*coords)
        result = self.interpolant(coord_vec)
        return result


class CasADiBackend(MathBackend[ca.SX]):
    """
    CasADi implementation of MathBackend.

    适用于:
    - 符号计算
    - 优化问题建模
    - C 代码生成
    """

    # --- Constants & Creation ---

    @staticmethod
    def asarray(data: Any) -> np.ndarray:
        """Convert CasADi array to numpy array."""
        if isinstance(data, (ca.SX, ca.MX, ca.DM)):
            # Convert to numpy, preserving shape
            # but removing singleton dimensions carefully
            arr = np.array(data.full())
            # Only squeeze if it's a 2D column/row vector, preserve 1D arrays
            if arr.ndim == 2 and (
                arr.shape[1] == 1 or arr.shape[0] == 1
            ):  # Column vector (n, 1) -> (n,)
                return arr.squeeze()
            return arr
        return np.asarray(data)

    @staticmethod
    def scalar(value: float) -> ca.SX:
        return ca.SX(value)

    @staticmethod
    def vector(data: Any) -> ca.SX:
        if isinstance(data, (list, tuple)):
            return cast(ca.SX, ca.vertcat(*data))
        return ca.SX(data)

    @staticmethod
    def matrix(data: Any) -> ca.SX:
        if isinstance(data, (list, tuple)):
            if len(data) > 0 and isinstance(data[0], (list, tuple)):
                rows = [
                    ca.horzcat(*row) if isinstance(row, (list, tuple)) else row
                    for row in data
                ]
                return cast(ca.SX, ca.vertcat(*rows))
        elif isinstance(data, np.ndarray):
            if data.ndim == 2:
                return ca.SX(data)
            else:
                raise RuntimeError("Input np.ndarray must be 2D for matrix creation.")
        raise RuntimeError(
            "Input data must be a 2D list or tuple or np.ndarray for matrix creation."
        )

    @staticmethod
    def zeros(shape: tuple[int, ...]) -> ca.SX:
        return ca.SX.zeros(*shape)  # type: ignore[arg-type]

    @staticmethod
    def zeros_like(x: ca.SX) -> ca.SX:
        return ca.SX.zeros(*x.shape)  # type: ignore[arg-type]

    @staticmethod
    def ones(shape: tuple[int, ...]) -> ca.SX:
        return ca.SX.ones(*shape)  # type: ignore[arg-type]

    @staticmethod
    def ones_like(x: ca.SX) -> ca.SX:
        return ca.SX.ones(*x.shape)  # type: ignore[arg-type]

    @staticmethod
    def eye(n: int) -> ca.SX:
        return ca.SX.eye(n)  # type: ignore[arg-type]

    # --- Shape Manipulation ---

    @staticmethod
    def reshape(x: ca.SX, shape: tuple[int, ...]) -> ca.SX:
        if len(shape) == 1:
            return ca.reshape(x, shape[0], 1)
        elif len(shape) == 2:
            return ca.reshape(x, shape[0], shape[1])
        else:
            raise RuntimeError(f"CasADi only supports 1D or 2D shapes, got {shape}")

    @staticmethod
    def concatenate(arrays: list[ca.SX], axis: int = 0) -> ca.SX:
        if axis == 0:
            return ca.vertcat(*arrays)  # type: ignore[arg-type]
        elif axis == 1:
            return ca.horzcat(*arrays)  # type: ignore[arg-type]
        raise RuntimeError("CasADi only supports axis 0 or 1 for concatenate")

    @staticmethod
    def stack(arrays: list[ca.SX], axis: int = 0) -> ca.SX:
        if axis == 0:
            return ca.vertcat(*arrays)  # type: ignore[arg-type]
        elif axis == 1:
            return ca.horzcat(*arrays)  # type: ignore[arg-type]
        raise RuntimeError("CasADi only supports axis 0 or 1 for stack")

    @staticmethod
    def flatten(x: ca.SX) -> ca.SX:
        return ca.reshape(x, -1, 1)

    @staticmethod
    def split(
        x: ca.SX, indices_or_sections: int | list[int], axis: int = 0
    ) -> list[ca.SX]:
        if isinstance(indices_or_sections, int):
            n = indices_or_sections
            if axis == 0:
                size = x.shape[0]
                section_size = size // n
                return [
                    x[i * section_size : (i + 1) * section_size, :] for i in range(n)
                ]
            elif axis == 1:
                size = x.shape[1]
                section_size = size // n
                return [
                    x[:, i * section_size : (i + 1) * section_size] for i in range(n)
                ]
        else:
            if axis == 0:
                indices = [0] + list(indices_or_sections) + [x.shape[0]]
                return [
                    x[indices[i] : indices[i + 1], :] for i in range(len(indices) - 1)
                ]
            elif axis == 1:
                indices = [0] + list(indices_or_sections) + [x.shape[1]]
                return [
                    x[:, indices[i] : indices[i + 1]] for i in range(len(indices) - 1)
                ]
        raise RuntimeError("CasADi split only supports axis 0 or 1")

    @staticmethod
    def squeeze(x: ca.SX, axis: int | None = None) -> ca.SX:
        if axis is None:
            shape = x.shape
            new_shape = tuple(s for s in shape if s != 1)
            if new_shape:
                return ca.reshape(
                    x, new_shape[0], new_shape[1] if len(new_shape) > 1 else 1
                )
            return x
        else:
            shape = list(x.shape)
            if shape[axis] == 1:
                new_shape = tuple(s for i, s in enumerate(shape) if i != axis)
                if new_shape:
                    return ca.reshape(
                        x, new_shape[0], new_shape[1] if len(new_shape) > 1 else 1
                    )
            return x

    @staticmethod
    def unsqueeze(x: ca.SX, axis: int) -> ca.SX:
        shape = list(x.shape)
        shape.insert(axis, 1)
        return ca.reshape(x, shape[0], shape[1] if len(shape) > 1 else 1)

    @staticmethod
    def expand_dims(x: ca.SX, axis: int) -> ca.SX:
        shape = list(x.shape)
        shape.insert(axis, 1)
        return ca.reshape(x, shape[0], shape[1] if len(shape) > 1 else 1)

    # --- Element-wise Operations ---

    @staticmethod
    def sin(x: ca.SX) -> ca.SX:
        return ca.sin(x)

    @staticmethod
    def cos(x: ca.SX) -> ca.SX:
        return ca.cos(x)

    @staticmethod
    def tan(x: ca.SX) -> ca.SX:
        return ca.tan(x)

    @staticmethod
    def asin(x: ca.SX) -> ca.SX:
        return ca.asin(x)

    @staticmethod
    def acos(x: ca.SX) -> ca.SX:
        return ca.acos(x)

    @staticmethod
    def atan(x: ca.SX) -> ca.SX:
        return ca.atan(x)

    @staticmethod
    def atan2(x: ca.SX, y: ca.SX) -> ca.SX:
        return ca.atan2(x, y)

    @staticmethod
    def radians(x: ca.SX) -> ca.SX:
        return x * (ca.pi / 180.0)

    @staticmethod
    def degrees(x: ca.SX) -> ca.SX:
        return x * (180.0 / ca.pi)

    @staticmethod
    def sinh(x: ca.SX) -> ca.SX:
        return ca.sinh(x)

    @staticmethod
    def cosh(x: ca.SX) -> ca.SX:
        return ca.cosh(x)

    @staticmethod
    def tanh(x: ca.SX) -> ca.SX:
        return ca.tanh(x)

    @staticmethod
    def asinh(x: ca.SX) -> ca.SX:
        return ca.asinh(x)

    @staticmethod
    def acosh(x: ca.SX) -> ca.SX:
        return ca.acosh(x)

    @staticmethod
    def atanh(x: ca.SX) -> ca.SX:
        return ca.atanh(x)

    @staticmethod
    def abs(x: ca.SX) -> ca.SX:
        # Use smooth approximation for differentiability
        return ca.sqrt(x * x + 1e-12)

    @staticmethod
    def sign(x: ca.SX) -> ca.SX:
        x_abs = CasADiBackend.abs(x)
        return x / x_abs

    @staticmethod
    def sqrt(x: ca.SX) -> ca.SX:
        return ca.sqrt(x)

    @staticmethod
    def exp(x: ca.SX) -> ca.SX:
        return ca.exp(x)

    @staticmethod
    def power(x: ca.SX, y: ca.SX | float) -> ca.SX:
        return ca.power(x, y)

    @staticmethod
    def log(x: ca.SX) -> ca.SX:
        return ca.log(x)

    @staticmethod
    def log10(x: ca.SX) -> ca.SX:
        return ca.log(x) / ca.log(10.0)

    @staticmethod
    def ceil(x: ca.SX) -> ca.SX:
        return ca.ceil(x)

    @staticmethod
    def floor(x: ca.SX) -> ca.SX:
        return ca.floor(x)

    @staticmethod
    def round(x: ca.SX) -> ca.SX:
        return ca.floor(x + 0.5)

    @staticmethod
    def max(x: ca.SX, y: ca.SX | float) -> ca.SX:
        return ca.fmax(x, y)

    @staticmethod
    def min(x: ca.SX, y: ca.SX | float) -> ca.SX:
        return ca.fmin(x, y)

    @staticmethod
    def clip(
        x: ca.SX,
        lower: ca.SX | np.ndarray | float,
        upper: ca.SX | np.ndarray | float,
    ) -> ca.SX:
        return ca.fmin(ca.fmax(x, lower), upper)

    # --- Linear Algebra Operations ---

    @staticmethod
    def matmul(a: ca.SX | np.ndarray, b: ca.SX) -> ca.SX:
        return ca.mtimes(a, b)

    @staticmethod
    def transpose(x: ca.SX) -> ca.SX:
        return ca.transpose(x)

    @staticmethod
    def dot(a: ca.SX, b: ca.SX) -> ca.SX:
        return ca.dot(a, b)

    @staticmethod
    def cross(a: ca.SX, b: ca.SX) -> ca.SX:
        return ca.cross(a, b)

    @staticmethod
    def hadamard(a: ca.SX, b: ca.SX) -> ca.SX:
        return a * b

    @staticmethod
    def det(x: ca.SX) -> ca.SX:
        return ca.det(x)

    @staticmethod
    def inv(x: ca.SX) -> ca.SX:
        return ca.inv(x)

    @staticmethod
    def norm(x: ca.SX, ord: int | float = 2) -> ca.SX:
        if ord == 2:
            return ca.norm_2(x)
        elif ord == np.inf:
            return ca.norm_inf(x)
        elif ord == 1:
            return ca.norm_1(x)
        else:
            raise RuntimeError(f"CasADi norm only supports ord=1, 2, or inf, got {ord}")

    @staticmethod
    def solve(a: ca.SX, b: ca.SX) -> ca.SX:
        return ca.solve(a, b)

    @staticmethod
    def eig(x: ca.SX) -> tuple[ca.SX, ca.SX]:
        raise RuntimeError(
            "CasADi does not support eigenvalue decomposition for symbolic SX. "
            "Use numerical methods or DM matrices instead."
        )

    @staticmethod
    def svd(x: ca.SX) -> tuple[ca.SX, ca.SX, ca.SX]:
        raise RuntimeError(
            "CasADi does not support SVD for symbolic SX. "
            "Use numerical methods or DM matrices instead."
        )

    @staticmethod
    def pinv(x: ca.SX) -> ca.SX:
        return ca.pinv(x)

    @staticmethod
    def lu(x: ca.SX) -> tuple[ca.SX, ca.SX, ca.SX]:
        raise RuntimeError(
            "CasADi does not support LU decomposition for symbolic SX. "
            "Use numerical methods or DM matrices instead."
        )

    @staticmethod
    def cholesky(x: ca.SX) -> ca.SX:
        return ca.chol(x)

    @staticmethod
    def qr(x: ca.SX) -> tuple[ca.SX, ca.SX]:
        return ca.qr(x)

    # --- Logical Operations ---

    @staticmethod
    def if_else(
        condition: ca.SX,
        if_true: ca.SX | float,
        if_false: ca.SX | float,
    ) -> ca.SX:
        return ca.if_else(condition, if_true, if_false)

    @staticmethod
    def logic_and(x: ca.SX, y: ca.SX) -> ca.SX:
        return ca.logic_and(x, y)

    @staticmethod
    def logic_or(x: ca.SX, y: ca.SX) -> ca.SX:
        return ca.logic_or(x, y)

    @staticmethod
    def logic_not(x: ca.SX) -> ca.SX:
        return ca.logic_not(x)

    # --- Reduction ---

    @staticmethod
    def sum(x: ca.SX, axis: int | None = None) -> ca.SX:
        if axis is None:
            return ca.sum1(ca.reshape(x, -1, 1))
        elif axis == 0:
            return ca.sum1(x)
        elif axis == 1:
            return ca.sum2(x)
        else:
            raise RuntimeError("CasADi sum only supports axis 0, 1, or None")

    @staticmethod
    def mean(x: ca.SX, axis: int | None = None) -> ca.SX:
        if axis is None:
            x_flat = ca.reshape(x, -1, 1)
            return ca.sum1(x_flat) / x.numel()
        elif axis == 0:
            return ca.sum1(x) / x.shape[0]
        elif axis == 1:
            return ca.sum2(x) / x.shape[1]
        else:
            raise RuntimeError("CasADi mean only supports axis 0, 1, or None")

    @staticmethod
    def prod(x: ca.SX, axis: int | None = None) -> ca.SX:
        # CasADi doesn't have built-in prod, compute via log/exp
        x_log = ca.log(ca.fabs(x) + 1e-12)
        if axis is None:
            return ca.exp(ca.sum1(ca.reshape(x_log, -1, 1)))
        elif axis == 0:
            return ca.exp(ca.sum1(x_log))
        elif axis == 1:
            return ca.exp(ca.sum2(x_log))
        else:
            raise RuntimeError("CasADi prod only supports axis 0, 1, or None")

    @staticmethod
    def max_reduce(x: ca.SX, axis: int | None = None) -> ca.SX:
        if axis is None:
            return ca.mmax(ca.reshape(x, -1, 1))
        elif axis == 0:
            return ca.mmax(x)
        elif axis == 1:
            return ca.mmax(ca.transpose(x))
        else:
            raise RuntimeError("CasADi max_reduce only supports axis 0, 1, or None")

    @staticmethod
    def min_reduce(x: ca.SX, axis: int | None = None) -> ca.SX:
        if axis is None:
            return ca.mmin(ca.reshape(x, -1, 1))
        elif axis == 0:
            return ca.mmin(x)
        elif axis == 1:
            return ca.mmin(ca.transpose(x))
        else:
            raise RuntimeError("CasADi min_reduce only supports axis 0, 1, or None")

    @staticmethod
    def argmax(x: ca.SX, axis: int | None = None) -> ca.SX:
        raise RuntimeError(
            "CasADi does not support argmax for symbolic SX. "
            "Use numerical methods instead."
        )

    @staticmethod
    def argmin(x: ca.SX, axis: int | None = None) -> ca.SX:
        raise RuntimeError(
            "CasADi does not support argmin for symbolic SX. "
            "Use numerical methods instead."
        )

    # --- Advanced Functions ---

    @staticmethod
    def get_at(x: ca.SX, indices: IndexExpr) -> ca.SX:
        return x[indices]

    @staticmethod
    def update_at(x: ca.SX, indices: IndexExpr, values: ca.SX | float) -> ca.SX:
        # SX slice assignment mutates the object in place. Copy first so helper
        # calls preserve the backend contract used by integrators: update_at
        # returns a new expression and leaves the input expression symbolic.
        y = ca.SX(x)
        y[indices] = values
        return y

    @staticmethod
    def add_at(x: ca.SX, indices: IndexExpr, values: ca.SX | float) -> ca.SX:
        y = ca.SX(x)
        y[indices] += values
        return y

    @staticmethod
    def polyval(coeffs: np.ndarray, x: ca.SX) -> ca.SX:
        # CasADi's polyval expects coefficients in reverse order
        return ca.polyval(coeffs.tolist(), x)

    @staticmethod
    def create_interpolator(
        grid_points: list[np.ndarray],
        values: np.ndarray,
        method: Literal["linear", "nearest"] = "linear",
        n_out: int | None = None,
        name: str | None = None,
    ) -> CasADiInterpolator:
        # Sanitize name: CasADi requires names starting with a letter,
        # letters/numbers only, no consecutive underscores.
        import re
        safe_name = re.sub(r"[^a-zA-Z0-9_]", "_", name) if name else name
        safe_name = re.sub(r"__+", "_", safe_name) if safe_name else safe_name
        return CasADiInterpolator(grid_points, values, method, safe_name, n_out)

    @staticmethod
    def stop_gradient(x: ca.SX) -> ca.SX:
        # CasADi doesn't have a built-in stop_gradient for SX
        # Return the value as-is (SX is symbolic, gradients are computed separately)
        return x

    @staticmethod
    def ste(forward_value: ca.SX, backward_value: ca.SX) -> ca.SX:
        # CasADi doesn't support STE directly for symbolic expressions
        # Return the forward value
        return forward_value

    @staticmethod
    def custom_call(
        func: Callable,
        args: list[ca.SX],
        kwargs: dict[str, Any] | None = None,
        name: str | None = None,
    ) -> list[ca.SX]:
        kwargs = kwargs or {}
        result = func(*args, **kwargs)
        if isinstance(result, (list, tuple)):
            return list(result)
        return [result]

    # --- CasADi-specific Methods ---

    @staticmethod
    def to_numpy(data: ca.DM | ca.SX) -> np.ndarray | float:
        """将 DM/SX 转为 numpy/float"""
        if hasattr(data, "full"):
            arr = data.full()
        else:
            try:
                arr = ca.DM(data).full()
            except Exception as e:
                raise RuntimeError(
                    "Cannot convert symbolic SX to numpy. Evaluate it first."
                ) from e

        if arr.size == 1:
            return float(arr.item())
        return arr.flatten()

    @staticmethod
    def to_float(x: ca.SX) -> float:
        return float(ca.DM(x).full().item())

    @staticmethod
    def to_function(
        name: str,
        func: Callable,
        input_shapes: list[tuple[int, ...]],
        input_names: list[str],
        output_names: list[str],
    ) -> ca.Function:
        """
        将 Python 闭包转换为 CasADi Function 对象。

        Args:
            name: 函数名
            func: 目标 Python 函数
            input_shapes: 输入参数的形状列表
            input_names: 输入参数名列表
            output_names: 输出参数名列表
        """
        args = []
        for n, s in zip(input_names, input_shapes, strict=False):
            size = int(np.prod(s))
            args.append(ca.SX.sym(n, size))  # type: ignore[arg-type]

        outs = func(*args)

        outs = [outs] if not isinstance(outs, (list, tuple)) else list(outs)

        return ca.Function(name, args, outs, input_names, output_names)
