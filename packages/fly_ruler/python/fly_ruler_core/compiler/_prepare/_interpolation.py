"""张量积 not-a-knot 样条的数学准备；不包含目标布局。

逐轴求解控制系数，保留原 knots 与局部多项式表示；数学与边界推导见
docs/dev/components/core/09-backend-lowering.md 的张量积样条章节。
"""

from collections.abc import Sequence
from typing import Literal

import numpy as np
from numpy.typing import NDArray
from scipy.interpolate import make_interp_spline

from fly_ruler_core.model.resources._prepared import _CubicSplineData


def _prepare_cubic(
    grids: Sequence[NDArray[np.float64]],
    values: NDArray[np.float64],
    *,
    extrapolation: Literal["polynomial", "linear"] = "polynomial",
) -> _CubicSplineData:
    """按轴生成紧凑系数；不构造 Kronecker 或全胞幂系数矩阵。

    Args:
        grids: 严格递增且每轴至少四点的原始数据节点。
        values: 前导轴与网格一致的有限表值。
        extrapolation: polynomial保留端胞；linear增加切线端胞，保持域内原样条。

    Returns:
        B-spline 局部系数及基函数、共享 knot 几何和未扩展 B-spline 系数。

    Raises:
        ValueError: 节点或表值不满足 cubic 的声明契约。
    """
    if extrapolation not in ("polynomial", "linear"):
        raise ValueError(f"Unsupported extrapolation: {extrapolation!r}")
    for grid in grids:
        if (
            grid.ndim != 1
            or grid.size < 4
            or not np.all(np.isfinite(grid))
            or not np.all(np.diff(grid) > 0.0)
        ):
            raise ValueError(
                "Cubic grids require at least four finite, strictly increasing "
                "nodes in a 1-D array"
            )
    if not np.all(np.isfinite(values)):
        raise ValueError("Cubic values must be finite")

    coefficients = values
    all_breaks: list[NDArray[np.float64]] = []
    all_basis: list[NDArray[np.float64]] = []
    knots_by_axis: list[NDArray[np.float64]] = []
    for axis, grid in enumerate(grids):
        spline = make_interp_spline(
            grid, coefficients, k=3, axis=axis, bc_type="not-a-knot"
        )
        # SciPy 的 c 总将插值轴移至首轴；恢复资源原来的轴顺序。
        coefficients = np.moveaxis(spline.c, 0, axis)
        knots = spline.t
        knots_by_axis.append(knots)
        breaks = np.unique(knots)
        polynomials = np.empty((breaks.size - 1, 4, 4), dtype=np.float64)
        for cell, (lower, upper) in enumerate(
            zip(breaks[:-1], breaks[1:], strict=True)
        ):
            span = cell + 3
            width = upper - lower
            # BasisFuns 递推以多项式系数运行。只保留当前四个局部基函数，
            # 端点的重复 knots 不会令非退化 span 的分母为零。
            basis = [np.array([1.0, 0.0, 0.0, 0.0])]
            left = [np.zeros(2)]
            right = [np.zeros(2)]
            for degree in range(1, 4):
                left.append(np.array([lower - knots[span + 1 - degree], width]))
                right.append(np.array([knots[span + degree] - lower, -width]))
                saved = np.zeros(4)
                next_basis: list[NDArray[np.float64]] = []
                for index in range(degree):
                    denominator = right[index + 1][0] + left[degree - index][0]
                    divided = basis[index] / denominator
                    next_basis.append(
                        saved + np.convolve(right[index + 1], divided)[:4]
                    )
                    saved = np.convolve(left[degree - index], divided)[:4]
                next_basis.append(saved)
                basis = next_basis
            polynomials[cell] = np.stack(basis)
        all_breaks.append(breaks)
        all_basis.append(polynomials)
    # CasADi/native 保留同一 B-spline 控制点，但把 knots 作为通用
    # 递推函数的显式符号输入；不把浮点局部幂系数当成连续性的依据。
    spline_coefficients = coefficients
    if extrapolation == "linear":
        # 每轴增加两个线性端胞并复制端系数。内部胞和原系数完全不变；
        # 端点开区间B-spline只有前/后两个基函数的一阶导数非零。
        # 数组后端继续使用原 Horner/AD；CasADi/native 使用上面的共享 knots。
        coefficients = np.pad(
            coefficients,
            [(1, 1)] * len(grids) + [(0, 0)] * (coefficients.ndim - len(grids)),
            mode="edge",
        )
        for axis, (breaks, axis_basis) in enumerate(
            zip(all_breaks, all_basis, strict=True)
        ):
            wl, wr = breaks[1] - breaks[0], breaks[-1] - breaks[-2]
            dl = axis_basis[0, :, 1] / wl
            dr = (
                axis_basis[-1, :, 1]
                + 2 * axis_basis[-1, :, 2]
                + 3 * axis_basis[-1, :, 3]
            ) / wr
            left_basis, right_basis = np.zeros((4, 4)), np.zeros((4, 4))
            left_basis[1, :2] = [1 - dl[0] * wl, dl[0] * wl]
            left_basis[2, :2] = [-dl[1] * wl, dl[1] * wl]
            right_basis[1, :2] = [0, dr[2] * wr]
            right_basis[2, :2] = [1, dr[3] * wr]
            all_breaks[axis] = np.concatenate(
                ([breaks[0] - wl], breaks, [breaks[-1] + wr])
            )
            all_basis[axis] = np.concatenate(
                (left_basis[None], axis_basis, right_basis[None]), axis=0
            )
    return _CubicSplineData(
        np.ascontiguousarray(coefficients),
        tuple(all_breaks),
        tuple(all_basis),
        tuple(knots_by_axis),
        np.ascontiguousarray(spline_coefficients),
    )
