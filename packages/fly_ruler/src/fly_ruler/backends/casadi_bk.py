from typing import Any, cast

import numpy as np
import casadi as ca

from fly_ruler.core.backend import Interpolator, Index, MathBackend
from fly_ruler.core.exceptions import BackendError
from fly_ruler.compiler.core import StepFnType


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
        method: str = "linear",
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

        Example:
            # Scalar output (traditional)
            x_grid = [0, 1, 2, 3]
            y_values = [0, 1, 4, 9]
            table_1d = InterpTable([x_grid], y_values)

            # Vector output (2 outputs)
            x_grid = [0, 1, 2]
            y_grid = [0, 1]
            # data[i, j, k] where k is output index
            data = np.array([
                [[0, 10], [1, 11]],   # x=0
                [[2, 12], [3, 13]],   # x=1
                [[4, 14], [5, 15]],   # x=2
            ])
            table_2d = InterpTable([x_grid, y_grid], data, n_out=2)
        """
        # Convert grid points to list of lists (required by CasADi)
        self.grid_points = []
        for gp in grid_points:
            if isinstance(gp, ca.DM):
                # Convert DM to Python list
                self.grid_points.append(gp.full().flatten().tolist())
            elif isinstance(gp, list):
                self.grid_points.append(gp)
            else:
                # Handle numpy arrays or other iterables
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
            # Check if values have the right shape
            if values_array.ndim == self.ndim + 1:
                # Last dimension is output dimension
                # e.g., shape (nx, ny, n_out) for 2D grid with n_out outputs
                if values_array.shape[-1] != self.n_out:
                    raise BackendError(
                        f"Last dimension of values ({values_array.shape[-1]}) "
                        f"must match n_out ({self.n_out})",
                        f"Backend: CasADi {name}",
                    )
                # CasADi expects outputs interleaved at each grid point
                # Move output dimension to front, then flatten with column-major order
                # e.g., (nx, ny, n_out) -> (n_out, nx, ny) -> flatten('F')
                values_reordered = np.moveaxis(values_array, -1, 0)
                values_list = values_reordered.flatten(order="F").tolist()
            else:
                # Already flattened - just convert to list
                values_list = values_array.flatten().tolist()

                # Verify length
                expected_len = self.n_out * np.prod(
                    [len(gp) for gp in self.grid_points]
                )
                if len(values_list) != expected_len:
                    raise BackendError(
                        f"For {self.n_out} outputs and grid shape "
                        f"{[len(gp) for gp in self.grid_points]}, "
                        f"expected {expected_len} values but got {len(values_list)}",
                        f"Backend: CasADi {name}",
                    )
        else:
            # Scalar output - original behavior
            if values_array.ndim > 1:
                # Need to flatten
                values_list = values_array.flatten(order="F").tolist()
            else:
                values_list = values_array.flatten().tolist()

        # Create the interpolant function
        if name is None:
            name = f"interp_{self.ndim}d_out{self.n_out}"

        opts = {"lookup_mode": [self.method] * self.ndim}
        # Create CasADi interpolant with native Python lists
        self.interpolant = ca.interpolant(
            name, method, self.grid_points, values_list, opts
        )

    def __call__(self, coords: list[ca.SX]) -> ca.SX:
        """
        Evaluate interpolation at given coordinates.

        Args:
            coords: Coordinates for evaluation
                   (x) for 1D, (x, y) for 2D, (x, y, z) for 3D

        Returns:
            Interpolated value(s).
            For scalar output: shape (1, 1)
            For vector output: shape (n_out, 1)
        """
        if len(coords) != self.ndim:
            raise BackendError(
                f"Expected {self.ndim} coordinates, got {len(coords)}",
                f"Backend: CasADi {self.name}",
            )

        # Stack coordinates into a single vector
        coord_vec = ca.vertcat(*coords)

        # Evaluate interpolant
        result = self.interpolant(coord_vec)

        return result


class CasADiBackend(MathBackend[ca.SX]):
    """CasADi 数学后端实现。"""

    @staticmethod
    def vector(data: Any) -> ca.SX:
        # Handle nested lists/arrays of SX elements
        if isinstance(data, (list, tuple)):
            # 1D array: use vertcat
            return cast(ca.SX, ca.vertcat(*data))
        return ca.SX(data)

    @staticmethod
    def matrix(data: Any) -> ca.SX:
        # Handle nested lists/arrays of SX elements
        if isinstance(data, (list, tuple)):
            # Check if it's a 2D structure
            if len(data) > 0 and isinstance(data[0], (list, tuple)):
                # 2D array: use horzcat on rows, then vertcat
                rows = [
                    ca.horzcat(*row) if isinstance(row, (list, tuple)) else row
                    for row in data
                ]
                return cast(ca.SX, ca.vertcat(*rows))
        elif isinstance(data, np.ndarray):
            if data.ndim == 2:
                return ca.SX(data)
            else:
                raise BackendError(
                    "Input np.ndarray must be 2D for matrix creation.",
                    "Backend: CasADi",
                )
        raise BackendError(
            "Input data must be a 2D list or tuple or np.ndarray for matrix creation.",
            "Backend: CasADi",
        )

    @staticmethod
    def asarray(data: Any) -> ca.DM:
        """强制转换为数值矩阵 (DM)"""
        if isinstance(data, ca.DM):
            return data
        return ca.DM(data)

    @staticmethod
    def to_numpy(data: ca.DM | ca.SX) -> np.ndarray | float:
        """将 DM/SX 转为 numpy/float"""
        # 即使是 SX (如果在 debug 模式下)，也能尝试转 full()
        if hasattr(data, "full"):  # DM
            arr = data.full()
        else:  # SX (Symbolic), 尝试求值(如果它是常数)或者报错
            try:
                arr = ca.DM(data).full()
            except:
                raise BackendError(
                    "Cannot convert symbolic SX to numpy. Evaluate it first.",
                    "Backend: CasADi",
                )

        if arr.size == 1:
            return float(arr.item())
        return arr.flatten()  # 统一返回 1D array

    @staticmethod
    def concatenate(arrays: list[ca.SX], axis: int = 0) -> ca.SX:
        if axis == 0:
            return ca.vertcat(*arrays)  # type: ignore[arg-type]
        elif axis == 1:
            return ca.horzcat(*arrays)  # type: ignore[arg-type]
        raise ValueError("CasADi currently supports axis 0 or 1")

    @staticmethod
    def reshape(x: ca.SX, shape: tuple[int, ...]) -> ca.SX:
        # CasADi 的 reshape 接受 (rows, cols)
        # 如果 shape 是 (n,)，CasADi 会视为 (n, 1)
        if len(shape) == 1:
            return ca.reshape(x, shape[0], 1)
        elif len(shape) == 2:
            return ca.reshape(x, shape[0], shape[1])
        else:
            raise ValueError(
                f"CasADi backend only supports 1D or 2D shapes, got {shape}"
            )

    @staticmethod
    def to_float(x: ca.SX) -> float:
        return float(ca.DM(x).full().item())

    @staticmethod
    def zeros(shape: tuple[int, ...]) -> ca.SX:
        return ca.SX.zeros(*shape)  # type: ignore[arg-type]

    @staticmethod
    def zeros_like(x: ca.SX) -> ca.SX:
        return ca.SX.zeros(*x.shape)  # type: ignore[arg-type]

    @staticmethod
    def eye(n: int) -> ca.SX:
        return ca.SX.eye(n)  # type: ignore[arg-type]

    @staticmethod
    def max(x: ca.SX, y: ca.SX | float) -> ca.SX:
        return ca.fmax(x, y)

    @staticmethod
    def min(x: ca.SX, y: ca.SX | float) -> ca.SX:
        return ca.fmin(x, y)

    @staticmethod
    def sqrt(x: ca.SX) -> ca.SX:
        return ca.sqrt(x)

    @staticmethod
    def power(x: ca.SX, exponent: float) -> ca.SX:
        return ca.power(x, exponent)

    @staticmethod
    def norm(x: ca.SX, ord: int | float = 2) -> ca.SX:
        return (
            ca.norm_2(x)
            if ord == 2
            else ca.norm_inf(x) if ord == np.inf else ca.norm_1(x)
        )

    @staticmethod
    def sum(x: ca.SX, axis: int | None = None) -> ca.SX:
        if axis is None:
            return ca.sum1(ca.reshape(x, -1, 1))
        elif axis == 0:
            return ca.sum1(x)
        elif axis == 1:
            return ca.sum2(x)
        else:
            raise ValueError("CasADi sum only supports axis 0, 1, or None")

    @staticmethod
    def log(x: ca.SX) -> ca.SX:
        return ca.log(x)

    @staticmethod
    def round(x: ca.SX) -> ca.SX:
        return ca.floor(x + 0.5)

    @staticmethod
    def clip(
        x: ca.SX, lower: ca.SX | np.ndarray | float, upper: ca.SX | np.ndarray | float
    ) -> ca.SX:
        return ca.fmin(ca.fmax(x, lower), upper)

    @staticmethod
    def cross(a: ca.SX, b: ca.SX) -> ca.SX:
        return ca.cross(a, b)

    @staticmethod
    def dot(a: ca.SX, b: ca.SX) -> ca.SX:
        return ca.dot(a, b)

    @staticmethod
    def matmul(a: ca.SX | np.ndarray, b: ca.SX) -> ca.SX:
        """
        Matrix multiplication using CasADi's mtimes.

        Supports:
        - Matrix @ Matrix
        - Matrix @ Vector (column vector)
        - Vector (row vector) @ Matrix
        - Vector @ Vector (inner product, returns scalar)

        Note: CasADi automatically handles shape compatibility.
        For vector @ vector, treats first as row vector and second as column vector.
        """
        return ca.mtimes(a, b)

    @staticmethod
    def hadamard(a: ca.SX, b: ca.SX) -> ca.SX:
        return a * b

    @staticmethod
    def transpose(x: ca.SX) -> ca.SX:
        return ca.transpose(x)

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
    def atan2(x: ca.SX, y: ca.SX) -> ca.SX:
        return ca.atan2(x, y)

    @staticmethod
    def radians(x: ca.SX) -> ca.SX:
        return x * (ca.pi / 180.0)

    @staticmethod
    def degrees(x: ca.SX) -> ca.SX:
        return x * (180.0 / ca.pi)

    @staticmethod
    def abs(x: ca.SX) -> ca.SX:
        return ca.sqrt(x * x + 1e-12)

    @staticmethod
    def sign(x: ca.SX) -> ca.SX:
        x_abs = CasADiBackend.abs(x)
        return x / x_abs

    @staticmethod
    def if_else(
        condition: ca.SX, if_true: ca.SX | float, if_false: ca.SX | float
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

    @staticmethod
    def get_at(array: ca.SX, indices: Index | ca.SX) -> ca.SX:
        return array[indices]

    @staticmethod
    def update_at(array: ca.SX, indices: Index | ca.SX, value: ca.SX | float) -> ca.SX:
        array[indices] = value
        return array

    @staticmethod
    def add_at(array: ca.SX, indices: Index | ca.SX, value: ca.SX | float) -> ca.SX:
        array[indices] += value
        return array

    @staticmethod
    def polyval(coeffs: np.ndarray, x: ca.SX) -> ca.SX:
        return ca.polyval(coeffs, x)

    @staticmethod
    def create_interpolator(
        grid_points: list[np.ndarray],
        values: np.ndarray,
        method: str = "linear",
        n_out: int | None = None,
        name: str | None = None,
    ) -> CasADiInterpolator:
        return CasADiInterpolator(grid_points, values, method, name, n_out)

    @staticmethod
    def to_function(
        name: str,
        func: StepFnType,
        input_shapes: list[tuple[int, ...]],
        input_names: list[str],
        output_names: list[str],
    ) -> ca.Function:
        """
        将 Python 闭包转换为 CasADi Function 对象。

        Args:
            name: 函数名
            func: 目标 Python 函数 (t, x, xd, u, p) -> (...)
            input_shapes: 输入参数的形状列表
            input_names: 输入参数名列表
            output_names: 输出参数名列表
        """
        # 1. 创建符号输入
        args = []
        for n, s in zip(input_names, input_shapes):
            # 扁平化 size
            size = np.prod(s)
            args.append(ca.SX.sym(n, int(size)))  # type: ignore[arg-type]

        # 2. 执行一次 Python 函数以构建计算图
        #    func(*args) 会返回符号表达式结果
        outs = func(*args)

        # 3. 处理输出
        if not isinstance(outs, (list, tuple)):
            outs = [outs]
        else:
            outs = list(outs)

        # 4. 构建 CasADi Function
        #    CasADi 允许 list of outputs，生成的 C 代码会处理指针数组
        return ca.Function(name, args, outs, input_names, output_names)

    @staticmethod
    def generate_c_code(func: ca.Function, filename: str, options: dict | None = None):
        """生成 C 代码"""
        if options is None:
            options = {"main": False, "with_header": True}
        func.generate(filename, options)
