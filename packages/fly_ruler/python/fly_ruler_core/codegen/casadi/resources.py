"""Construct SX-compatible multilinear resources with cell-local higher AD.

Coordinate interpolation is one-dimensional, so its second derivative really
is zero inside a cell. Mixed derivatives arise from explicit products of axis
weights, rather than the ND linear plugin's derivative implementation.
"""

from __future__ import annotations

from collections.abc import Sequence
from math import prod

import casadi as ca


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


__all__: list[str] = []
