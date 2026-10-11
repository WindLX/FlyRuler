"""Construct SX-compatible multilinear resources with cell-local higher AD.

Coordinate interpolation is one-dimensional, so its second derivative really
is zero inside a cell. Mixed derivatives arise from explicit products of axis
weights, rather than the ND linear plugin's derivative implementation.
"""

from __future__ import annotations

from collections.abc import Sequence
from itertools import product
from math import prod

import casadi as ca
import numpy as np
from numpy.typing import ArrayLike


def build_linear_interpolant(
    name: str, grids: Sequence[Sequence[float]], columns: Sequence[Sequence[float]]
) -> ca.Function:
    """Build a multilinear table from Fortran-ordered output columns.

    Args:
        name: Unique CasADi function name.
        grids: Strictly increasing knot arrays, each containing at least two nodes.
        columns: Each output's table, with the first grid axis varying fastest.

    Returns:
        SX-compatible function preserving all cell-local mixed derivatives.
        Internal knots select the right cell; outer cells extrapolate.
    """
    point = ca.SX.sym(name + "_point", len(grids))
    indices: list[ca.SX] = []
    fractions: list[ca.SX] = []
    strides: list[int] = []
    cell_strides: list[int] = []
    size = 1
    cell_size = 1
    for axis, grid in enumerate(grids):
        # This 1-D table maps physical coordinates to fractional knot indices.
        # Its piecewise-constant first derivative and zero cell-local higher
        # derivatives are exactly the intended semantics, including extrapolation.
        coordinate = ca.interpolant(
            f"{name}_axis_{axis}",
            "linear",
            [[float(node) for node in grid]],
            list(range(len(grid))),
        )(point[axis])
        index = ca.fmin(ca.fmax(ca.floor(coordinate), 0), len(grid) - 2)
        indices.append(index)
        fractions.append(coordinate - index)
        strides.append(size)
        size *= len(grid)
        cell_strides.append(cell_size)
        cell_size *= len(grid) - 1

    # Keep the corners of each cell together: one vector gather per call,
    # rather than 2**ndim scalar table calls. This expands constant storage,
    # not the symbolic graph into an expression for every cell.
    offsets = [
        sum(stride for axis, stride in enumerate(strides) if (corner >> axis) & 1)
        for corner in range(1 << len(grids))
    ]
    corner_values: list[float] = []
    for cell in range(cell_size):
        base = sum(
            ((cell // cell_stride) % (len(grid) - 1)) * stride
            for grid, stride, cell_stride in zip(
                grids, strides, cell_strides, strict=True
            )
        )
        corner_values.extend(
            float(values[base + offset]) for offset in offsets for values in columns
        )
    if cell_size == 1:
        # CasADi requires two nodes even when the gather is a constant function.
        corner_values *= 2
    gather = ca.interpolant(
        name + "_corners",
        "linear",
        [list(range(max(2, cell_size)))],
        corner_values,
        {"lookup_mode": ["exact"]},
    )
    cell_index = sum(
        index * stride for index, stride in zip(indices, cell_strides, strict=True)
    )
    corners = gather(cell_index)
    weights = [
        prod(
            fraction if (corner >> axis) & 1 else 1 - fraction
            for axis, fraction in enumerate(fractions)
        )
        for corner in range(1 << len(grids))
    ]
    result = ca.vertcat(
        *[
            sum(
                corners[corner * len(columns) + output] * weight
                for corner, weight in enumerate(weights)
            )
            for output in range(len(columns))
        ]
    )
    return ca.Function(name, [point], [result])


def build_cubic_interpolant(
    name: str,
    breaks: Sequence[Sequence[float]],
    basis: Sequence[ArrayLike],
    coefficients: ArrayLike,
    grid_sizes: Sequence[int],
    n_out: int,
) -> ca.Function:
    """用紧凑系数和局部 Horner 构造可嵌套 SX/MX 求导的样条。

    Args:
        name: CasADi 函数名。
        breaks: 各轴非退化 knot span 的边界。
        basis: 每轴四个局部基函数的升幂系数。
        coefficients: 统一系数张量，或其行主序展平。
        grid_sizes: 原始数据网格的各轴节点数。
        n_out: 输出通道数。

    Returns:
        支持 SX/MX 调用、首末片外推、序列化与 C 生成的函数。
    """
    point = ca.MX.sym(name + "_point", len(breaks))
    starts: list[ca.MX] = []
    weights: list[list[ca.MX]] = []
    for axis, (raw_breaks, raw_basis) in enumerate(zip(breaks, basis, strict=True)):
        nodes = np.asarray(raw_breaks, dtype=float).reshape(-1)
        polynomials = np.asarray(raw_basis, dtype=float).reshape(-1, 4, 4)
        coordinate = ca.interpolant(
            f"{name}_axis_{axis}", "linear", [nodes.tolist()], list(range(nodes.size))
        )(point[axis])
        index = ca.fmin(ca.fmax(ca.floor(coordinate), 0), nodes.size - 2)
        starts.append(index)
        metadata = np.column_stack(
            (nodes[:-1], 1.0 / np.diff(nodes), polynomials.reshape(-1, 16))
        )
        if metadata.shape[0] == 1:
            metadata = np.repeat(metadata, 2, axis=0)
        # 整数索引的导数由 floor 自然截断。不要使用 is_diff_in=False：
        # CasADi 3.8.1 的 SX 嵌套 AD 会因此产生 NaN。
        selected = ca.interpolant(
            f"{name}_basis_{axis}",
            "linear",
            [list(range(metadata.shape[0]))],
            metadata.reshape(-1).tolist(),
            {"lookup_mode": ["exact"]},
        )(index)
        u = (point[axis] - selected[0]) * selected[1]
        weights.append(
            [
                (
                    (selected[5 + 4 * i] * u + selected[4 + 4 * i]) * u
                    + selected[3 + 4 * i]
                )
                * u
                + selected[2 + 4 * i]
                for i in range(4)
            ]
        )
    tensor = np.asarray(coefficients, dtype=float).reshape((*grid_sizes, n_out))
    columns = np.stack(
        [tensor[..., output].flatten(order="F") for output in range(n_out)], axis=1
    )
    gather = ca.interpolant(
        name + "_coefficients",
        "linear",
        [list(range(prod(grid_sizes)))],
        columns.reshape(-1).tolist(),
        {"lookup_mode": ["exact"]},
    )
    strides: list[int] = []
    stride = 1
    for size in grid_sizes:
        strides.append(stride)
        stride *= size
    base = sum(index * stride for index, stride in zip(starts, strides, strict=True))
    offsets = [
        sum(offset * stride for offset, stride in zip(offsets, strides, strict=True))
        for offsets in product(range(4), repeat=len(breaks))
    ]
    # 显式 map 与一次向量索引加法，避免 MX 解释器逐列分派读取调用。
    # map 的依赖同样进入序列化及生成 C，不复制整张系数表到工作区。
    patch = gather.map(len(offsets))(base + ca.DM(offsets).T)
    for axis in reversed(range(len(breaks))):
        patch = ca.horzcat(
            *[
                sum(patch[:, 4 * block + i] * weights[axis][i] for i in range(4))
                for block in range(patch.size2() // 4)
            ]
        )
    # 保留 MX 调用边界，让 AD 在展开标量图之前消除 floor 索引的零种子。
    # 提前 expand 到 SX 会为每个系数读取生成无用的 forward 调用；高阶
    # AD 再次复制这些读取。never_inline 仍支持 SX 调用及自包含 C 生成。
    # 查询维度远小于系数数目，固定 forward AD 避免反向扫过常量表。
    return ca.Function(name, [point], [patch], {"never_inline": True, "ad_weight": 0})


__all__: list[str] = []
