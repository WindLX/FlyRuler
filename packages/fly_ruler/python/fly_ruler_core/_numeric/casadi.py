"""CasADi插值与线性求解的生成/执行共用数值内核。

用同一节点表构造可嵌套求导的 CasADi 资源。

一维 linear 直接求原节点表，多维 linear 显式组合各轴权重以保留混合 AD。
查询不裁切，内部节点选右胞，表外沿端胞延拓；推导见后端 lowering 开发文档。
"""

from __future__ import annotations

from collections.abc import Sequence
from itertools import product
from math import prod

import casadi as ca
import numpy as np
from numpy.typing import ArrayLike


def _build_linear_interpolant(
    name: str, grids: Sequence[Sequence[float]], columns: Sequence[Sequence[float]]
) -> ca.Function:
    """从按网格 Fortran 顺序排列的输出列构造多线性表。

    Args:
        name: 唯一的 CasADi 函数名。
        grids: 每轴有限且严格递增的节点，每轴至少两点。
        columns: 每个输出通道的完整节点列，首个网格轴变化最快。

    Returns:
        支持 SX/MX、序列化与 C 生成的函数，保留胞内各阶及跨轴混合导数。

    Note:
        一维只保留一个多输出节点插值器，不再先定位再调用两个整数节点读取。
        多维仍显式组合权重，不能替换成会丢失混合高阶导数的 ND 插件。
        这里不改变输出列顺序；矩阵消费所需的静态排列由资源准备阶段完成。
    """
    if len(grids) == 1:
        # 节点 × 通道交错存储；函数边界保留通道循环，不复制区间端点。
        point = ca.MX.sym(name + "_point")
        table = ca.interpolant(
            name + "_nodes",
            "linear",
            [list(grids[0])],
            np.asarray(columns, dtype=float).T.reshape(-1).tolist(),
        )
        return ca.Function(
            name, [point], [table(point)], {"never_inline": True, "ad_weight": 0}
        )
    point = ca.MX.sym(name + "_point", len(grids))
    indices: list[ca.MX] = []
    fractions: list[ca.MX] = []
    strides: list[int] = []
    size = 1
    for axis, grid in enumerate(grids):
        # 仅一维坐标变换交给插件；多维混合 AD 来自下方权重乘积。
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

    # 原节点 × 通道交错存储，绝不预复制所有胞的角点。
    # 每次只读取当前胞的 2**D 个节点向量；MX 保留通道循环。
    gather = ca.interpolant(
        name + "_nodes",
        "linear",
        [list(range(size))],
        np.asarray(columns, dtype=float).T.reshape(-1).tolist(),
        {"lookup_mode": ["exact"]},
    )
    offsets = [
        sum(stride for axis, stride in enumerate(strides) if (corner >> axis) & 1)
        for corner in range(1 << len(grids))
    ]
    base = sum((i * s for i, s in zip(indices, strides, strict=True)), ca.MX(0))
    corners = gather.map(len(offsets))(base + ca.DM(offsets).T)
    result = sum(
        (
            corners[:, corner]
            * prod(
                fraction if (corner >> axis) & 1 else 1 - fraction
                for axis, fraction in enumerate(fractions)
            )
            for corner in range(len(offsets))
        ),
        ca.MX.zeros(len(columns), 1),
    )
    return ca.Function(name, [point], [result], {"never_inline": True, "ad_weight": 0})


def _build_cubic_interpolant(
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
    prepared = ca.vertcat(
        *[
            _build_cubic_axis(
                f"{name}_axis_{axis}", nodes, polynomials, preserve_call=False
            )(point[axis])
            for axis, (nodes, polynomials) in enumerate(zip(breaks, basis, strict=True))
        ]
    )
    starts = [prepared[5 * axis] for axis in range(len(grid_sizes))]
    weights = [
        [prepared[5 * axis + i + 1] for i in range(4)]
        for axis in range(len(grid_sizes))
    ]
    result = _cubic_contraction(name, starts, weights, coefficients, grid_sizes, n_out)
    return ca.Function(name, [point], [result], {"never_inline": True, "ad_weight": 0})


def _build_cubic_axis(
    name: str, breaks: ArrayLike, basis: ArrayLike, *, preserve_call: bool = True
) -> ca.Function:
    """定位一轴并用 Horner 求四个权重，返回 index 与可微权重。"""
    point = ca.MX.sym(name + "_point")
    nodes = np.asarray(breaks, dtype=float).reshape(-1)
    polynomials = np.asarray(basis, dtype=float).reshape(-1, 4, 4)
    if nodes.size == 2:
        index = ca.MX(0)
    else:
        coordinate = ca.interpolant(
            name + "_coordinate",
            "linear",
            [nodes.tolist()],
            list(range(nodes.size)),
        )(point)
        index = ca.fmin(ca.fmax(ca.floor(coordinate), 0), nodes.size - 2)
    metadata = np.column_stack(
        (nodes[:-1], 1.0 / np.diff(nodes), polynomials.reshape(-1, 16))
    )
    selected: ca.DM | ca.MX
    if metadata.shape[0] == 1:
        selected = ca.DM(metadata[0])
    else:
        # 整数索引的导数由 floor 自然截断。不要使用 is_diff_in=False：
        # CasADi 3.8.1 的 SX 嵌套 AD 会因此产生 NaN。
        selected = ca.interpolant(
            name + "_basis",
            "linear",
            [list(range(metadata.shape[0]))],
            metadata.reshape(-1).tolist(),
            {"lookup_mode": ["exact"]},
        )(index)
    u = (point - selected[0]) * selected[1]
    weights = [
        ((selected[5 + 4 * i] * u + selected[4 + 4 * i]) * u + selected[3 + 4 * i]) * u
        + selected[2 + 4 * i]
        for i in range(4)
    ]
    return ca.Function(
        name,
        [point],
        [ca.vertcat(index, *weights)],
        {"never_inline": preserve_call, "always_inline": not preserve_call},
    )


def _build_cubic_prepared_interpolant(
    name: str, coefficients: ArrayLike, grid_sizes: Sequence[int], n_out: int
) -> ca.Function:
    """消费各轴 index/四权重，局部读取并收缩同一紧凑系数张量。"""
    point = ca.MX.sym(name + "_prepared", 5 * len(grid_sizes))
    # 在消费函数内部也保留离散选择的数学表达式，让该函数自己的 AD
    # 消除索引种子；只在调用者 floor 会使 opaque 边界内重算无用读取导数。
    starts = [ca.floor(point[5 * axis]) for axis in range(len(grid_sizes))]
    weights = [
        [point[5 * axis + i + 1] for i in range(4)] for axis in range(len(grid_sizes))
    ]
    patch = _cubic_contraction(name, starts, weights, coefficients, grid_sizes, n_out)
    return ca.Function(name, [point], [patch], {"never_inline": True, "ad_weight": 0})


def _cubic_contraction(
    name: str,
    starts: Sequence[ca.MX],
    weights: Sequence[Sequence[ca.MX]],
    coefficients: ArrayLike,
    grid_sizes: Sequence[int],
    n_out: int,
) -> ca.MX:
    """共用局部系数读取与收缩；调用者保留自己的坐标/权重 AD 边界。"""
    tensor = np.asarray(coefficients, dtype=float).reshape((*grid_sizes, n_out))
    # 只沿最短轴预打包重叠的四点窗口，不展开完整 N-D 胞。
    # 存储倍率 4*(n_min-3)/n_min < 4；四节点轴无额外存储。
    packed_axis = min(range(len(grid_sizes)), key=grid_sizes.__getitem__)
    axes = [i for i in range(len(grid_sizes)) if i != packed_axis]
    spans = grid_sizes[packed_axis] - 3
    windows = np.lib.stride_tricks.sliding_window_view(tensor, 4, axis=packed_axis)
    packed = np.moveaxis(np.moveaxis(windows, -1, -2), packed_axis, 0).reshape(
        (spans, *(grid_sizes[i] for i in axes), 4 * n_out)
    )
    columns = np.stack(
        [packed[..., output].flatten(order="F") for output in range(4 * n_out)],
        axis=1,
    )
    if columns.shape[0] == 1:
        patch = ca.MX(ca.DM(columns.T))
    else:
        gather = ca.interpolant(
            name + "_coefficients",
            "linear",
            [list(range(columns.shape[0]))],
            columns.reshape(-1).tolist(),
            {"lookup_mode": ["exact"]},
        )
        strides: list[int] = []
        stride = spans
        for axis in axes:
            strides.append(stride)
            stride *= grid_sizes[axis]
        base = starts[packed_axis] + sum(
            (starts[a] * stride for a, stride in zip(axes, strides, strict=True)),
            ca.MX(0),
        )
        offsets = [
            sum(i * s for i, s in zip(indices, strides, strict=True))
            for indices in product(range(4), repeat=len(axes))
        ]
        # 每次只读取 4**D*M 个支撑系数；大表留在只读常量中。
        # 成组读取把调用数降为 4**(D-1)，也避免一维整表复制。
        patch = gather.map(len(offsets))(base + ca.DM(offsets).T)
    patch = sum(
        (
            patch[i * n_out : (i + 1) * n_out, :] * weights[packed_axis][i]
            for i in range(4)
        ),
        ca.MX.zeros(n_out, patch.size2()),
    )
    for axis in reversed(axes):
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
    return patch


def _build_shared_cubic_axis(
    name: str, geometry: ArrayLike, *, preserve_call: bool = True
) -> ca.Function:
    """在显式符号 knots 的函数体内递推四个局部 B-spline 权重。

    geometry 保存 linear 标志及完整 clamped knot 向量。关键边界是
    kernel(point, knots)：即使只有一个 span，也不把 knots 固化到函数体。
    因此 CasADi 不能把 knot 差或其倒数预折叠为独立浮点字面量。
    """
    data = np.asarray(geometry, dtype=float).reshape(-1)
    knots, linear = data[1:], bool(data[0])
    nodes = np.unique(knots)
    point = ca.MX.sym(name + "_point")
    t = ca.fmin(ca.fmax(point, nodes[0]), nodes[-1]) if linear else point
    if nodes.size == 2:
        index = ca.MX(0)
    else:
        coordinate = ca.interpolant(
            name + "_coordinate", "linear", [nodes.tolist()], list(range(nodes.size))
        )(t)
        index = ca.fmin(ca.fmax(ca.floor(coordinate), 0), nodes.size - 2)
    metadata = np.stack([knots[cell + 1 : cell + 7] for cell in range(nodes.size - 1)])
    active = (
        ca.DM(metadata[0])
        if metadata.shape[0] == 1
        else ca.interpolant(
            name + "_knots",
            "linear",
            [list(range(metadata.shape[0]))],
            metadata.reshape(-1).tolist(),
            {"lookup_mode": ["exact"]},
        )(index)
    )

    kernel = _build_cubic_recurrence(name + "_recurrence", linear=linear)
    prepared = kernel(t, active)
    result = prepared[:4] + (point - t) * prepared[4:] if linear else prepared
    return ca.Function(
        name,
        [point],
        [ca.vertcat(index, result)],
        {"never_inline": preserve_call, "always_inline": not preserve_call},
    )


def _build_cubic_recurrence(
    name: str, *, linear: bool = False, preserve_call: bool = True
) -> ca.Function:
    """显式符号 knot 输入的三次递推；函数边界阻止预折叠 knot 差。"""
    # BasisFuns 算法。这里所有分母都是符号 knot 差：精确实数图上的
    # 相邻 span 共享同一结点，重复端 knots 也不进入退化 span 分母。
    q, k = ca.SX.sym("q"), ca.SX.sym("knots", 6)
    basis = [ca.SX(1)]
    left, right = [ca.SX(0)], [ca.SX(0)]
    for degree in range(1, 4):
        left.append(q - k[3 - degree])
        right.append(k[2 + degree] - q)
        saved = ca.SX(0)
        next_basis: list[ca.SX] = []
        for i in range(degree):
            divided = basis[i] / (right[i + 1] + left[degree - i])
            next_basis.append(saved + right[i + 1] * divided)
            saved = left[degree - i] * divided
        next_basis.append(saved)
        basis = next_basis
    weights = ca.vertcat(*basis)
    output = ca.vertcat(weights, ca.jacobian(weights, q)) if linear else weights
    return ca.Function(
        name,
        [q, k],
        [output],
        {"never_inline": preserve_call, "always_inline": not preserve_call},
    )


def _build_shared_cubic_prepared_interpolant(
    name: str, coefficients: ArrayLike, grid_sizes: Sequence[int], n_out: int
) -> ca.Function:
    """消费新共享 knot 轴的 index/四权重，保留原局部系数布局。"""
    return _build_cubic_prepared_interpolant(name, coefficients, grid_sizes, n_out)


def _build_linear_solver(size: int, n_rhs: int) -> ca.Function:
    """使用原生 QR 求解，保留调用而不把求解器展开到 SX。

    MX 的默认 QR 求解器没有 eval_sx。此函数边界让值和导数继续使用
    同一个可生成 C 的 MX 求解器，不改为显式逆或冻结任何系数。
    """
    matrix = ca.MX.sym("matrix", size, size)
    rhs = ca.MX.sym("rhs", size, n_rhs)
    return ca.Function(
        "linear_solve", [matrix, rhs], [ca.solve(matrix, rhs)], {"never_inline": True}
    )
