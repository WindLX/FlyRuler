"""后端无关的插值资源准备与持久化表示。

各轴依次解带状插值系统，得到与原网格同形的 B-spline 系数张量。
CasADi/native 另保存共享结点的符号递推几何与 B-spline 系数，避免独立胞的浮点接缝。
数组后端的运行表示保存每个非退化 knot span 的四个基函数在局部坐标
u=(z-left)/width 下的升幂系数；算法及边界推导见 core 后端开发文档。
"""

import hashlib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Literal, cast

import numpy as np
from numpy.typing import ArrayLike, NDArray
from scipy.interpolate import make_interp_spline

from fly_ruler_core._core import PyCompiledPlan
from fly_ruler_core.model.payloads import PAYLOADS, AssetArrays

type ResourceMap = Mapping[str, Mapping[str, object]]


@dataclass(frozen=True)
class InterpolatorData:
    """声明注册所需的插值元数据；payload 的数学与存储细节在本模块内。"""

    payload: dict[str, object]
    method: Literal["linear", "cubic"]
    input_dims: list[list[int]]
    value_shape: list[int]
    grid_shape: list[int]
    output_shape: list[int]
    n_out: int


@dataclass(frozen=True)
class CubicSplineData:
    """局部多项式与共享 knot 符号递推两套 B-spline 表示。"""

    coefficients: NDArray[np.float64]
    breaks: tuple[NDArray[np.float64], ...]
    basis: tuple[NDArray[np.float64], ...]
    shared_axes: tuple[NDArray[np.float64], ...]
    shared_coefficients: NDArray[np.float64]


def prepare_cubic(
    grids: Sequence[NDArray[np.float64]],
    values: NDArray[np.float64],
    *,
    extrapolation: Literal["polynomial", "linear"] = "polynomial",
) -> CubicSplineData:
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
    shared_axes: list[NDArray[np.float64]] = []
    for axis, grid in enumerate(grids):
        spline = make_interp_spline(
            grid, coefficients, k=3, axis=axis, bc_type="not-a-knot"
        )
        # SciPy 的 c 总将插值轴移至首轴；恢复资源原来的轴顺序。
        coefficients = np.moveaxis(spline.c, 0, axis)
        knots = spline.t
        shared_axes.append(np.concatenate(([float(extrapolation == "linear")], knots)))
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
    shared_coefficients = coefficients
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
    return CubicSplineData(
        np.ascontiguousarray(coefficients),
        tuple(all_breaks),
        tuple(all_basis),
        tuple(shared_axes),
        np.ascontiguousarray(shared_coefficients),
    )


def prepare_interpolator(
    path: str,
    grid_points: Sequence[ArrayLike],
    values: ArrayLike,
    method: str,
    n_out: int | None,
    *,
    extrapolation: Literal["polynomial", "linear"] = "polynomial",
) -> InterpolatorData:
    """校验固定表并准备共享 payload，不依赖后端构图或模板。

    Args:
        path: 资源在模型中的完整路径。
        grid_points: 每轴数据节点。
        values: 前导网格轴与尾部输出轴组成的表值。
        method: linear 或 cubic。
        n_out: 显式输出通道数；None 表示从尾部轴推断。
        extrapolation: cubic的端胞策略；默认polynomial，linear选择边界切线延拓。

    Returns:
        用于 Rust 声明注册的元数据与可序列化 payload。

    Raises:
        ValueError: 方法、节点、表值或输出通道数不符合声明契约。
    """
    if extrapolation not in ("polynomial", "linear"):
        raise ValueError(f"Unsupported extrapolation: {extrapolation!r}")
    if method not in {"linear", "cubic"}:
        raise ValueError(f"Unsupported interpolator method: {method!r}")
    grids = [np.asarray(grid, dtype=float) for grid in grid_points]
    if not grids:
        raise ValueError("Interpolator requires at least one grid dimension")
    if any(grid.ndim != 1 or grid.size < 2 for grid in grids):
        raise ValueError(
            "Each interpolator grid must be a 1-D array with at least two points"
        )
    if method == "linear" and any(
        not np.all(np.isfinite(grid)) or not np.all(np.diff(grid) > 0) for grid in grids
    ):
        raise ValueError("Linear grids must be finite and strictly increasing")
    array = np.asarray(values, dtype=float)
    grid_shape = tuple(grid.size for grid in grids)
    if array.ndim < len(grids):
        raise ValueError("Interpolator values must include one leading axis per grid")
    if array.shape[: len(grids)] != grid_shape:
        raise ValueError(
            "Interpolator values leading dimensions must match grid lengths"
        )
    output_shape = list(array.shape[len(grids) :])
    inferred_n_out = int(np.prod(output_shape)) if output_shape else 1
    if n_out is not None and n_out != inferred_n_out:
        raise ValueError(
            f"n_out={n_out} does not match values output size {inferred_n_out}"
        )
    data: dict[str, object] = {
        "grid_points": [
            PAYLOADS.externalize(
                grid, kind="resource", path=path, role=f"grid_points_{axis}"
            )
            for axis, grid in enumerate(grids)
        ],
        "values": PAYLOADS.externalize(
            array, kind="resource", path=path, role="values"
        ),
        "method": method,
        "n_out": inferred_n_out,
        "output_shape": output_shape,
    }
    if method == "cubic":
        cubic = prepare_cubic(grids, array, extrapolation=extrapolation)
        data.update(
            coefficients=PAYLOADS.externalize(
                cubic.coefficients,
                kind="resource",
                path=path,
                role="cubic_coefficients",
            ),
            cubic_breaks=[
                PAYLOADS.externalize(
                    breaks, kind="resource", path=path, role=f"cubic_breaks_{axis}"
                )
                for axis, breaks in enumerate(cubic.breaks)
            ],
            cubic_shared_coefficients=PAYLOADS.externalize(
                cubic.shared_coefficients,
                kind="resource",
                path=path,
                role="cubic_shared_coefficients",
            ),
            cubic_shared_axes=[
                PAYLOADS.externalize(
                    axis, kind="resource", path=path, role=f"cubic_shared_axis_{i}"
                )
                for i, axis in enumerate(cubic.shared_axes)
            ],
            cubic_basis=[
                PAYLOADS.externalize(
                    basis, kind="resource", path=path, role=f"cubic_basis_{axis}"
                )
                for axis, basis in enumerate(cubic.basis)
            ],
        )
    return InterpolatorData(
        payload=data,
        method=cast(Literal["linear", "cubic"], method),
        input_dims=[list(grid.shape) for grid in grids],
        value_shape=list(array.shape) if array.ndim <= 2 else [int(array.size)],
        grid_shape=list(grid_shape)
        if len(grid_shape) <= 2
        else [int(np.prod(grid_shape))],
        output_shape=output_shape or [1],
        n_out=inferred_n_out,
    )


def resource_map_from_plan(plan: PyCompiledPlan) -> ResourceMap:
    """读取编译计划中原有的资源数据，不引入后端专属表示。

    Args:
        plan: 已编译的 Rust 模型计划。

    Returns:
        完整资源路径到 payload 的映射。
    """
    return {
        path: cast(dict[str, object], resource["data"])
        for path, resource in plan.resources.items()
    }


@dataclass(frozen=True)
class MatrixSparsity:
    """矩阵资源内部的行索引布局，不是独立资源或用户句柄。"""

    row_ptr: object
    columns: object


@dataclass(frozen=True)
class InterpolationResource:
    """已解析布局的插值表；保留 payload 引用，避免把大数组展开进源码。"""

    path: str
    grids: tuple[object, ...]
    grid_shape: tuple[int, ...]
    values: object
    values_grid: NDArray[np.float64]
    n_out: int


@dataclass(frozen=True)
class CubicResource(InterpolationResource):
    """同一数学表的 cubic 系数与可共享轴几何，不承载后端构图对象。"""

    breaks: tuple[object, ...]
    basis: tuple[object, ...]
    span_counts: tuple[int, ...]
    axis_groups: tuple[str, ...]
    coefficients: object
    coefficient_grid: NDArray[np.float64]
    shared_axes: tuple[object, ...]
    shared_coefficients: object
    shared_coefficient_grid: NDArray[np.float64]


@dataclass(frozen=True)
class MatrixResource:
    """逻辑二维矩阵与紧凑系数，插值仍使用同一资源表示。"""

    path: str
    shape: tuple[int, int]
    sparsity: MatrixSparsity | None
    values: object
    table: InterpolationResource | None


class ResourceCatalog:
    """一次解码活资源；canonical 与 fused 编译复用同一份布局和几何身份。"""

    specs: tuple[InterpolationResource | MatrixResource, ...]

    def __init__(
        self, payloads: ResourceMap, *, assets: AssetArrays | None = None
    ) -> None:
        self.payloads = payloads
        specs: list[InterpolationResource | MatrixResource] = []
        for path, data in payloads.items():
            if data.get("kind") == "matrix":
                shape = tuple(cast(Sequence[int], data["shape"]))
                if len(shape) != 2:
                    raise ValueError(f"Matrix resource {path!r} requires two axes")
                sparsity = (
                    MatrixSparsity(data["row_ptr"], data["columns"])
                    if data["sparse"]
                    else None
                )
                table = None
                if data.get("grid_points"):
                    table = _decode_interpolation(path, data, assets=assets)
                specs.append(
                    MatrixResource(
                        path, (shape[0], shape[1]), sparsity, data["values"], table
                    )
                )
                continue
            specs.append(_decode_interpolation(path, data, assets=assets))
        self.specs = tuple(specs)
        self.has_cubic = any(
            isinstance(spec, CubicResource)
            or isinstance(spec, MatrixResource)
            and isinstance(spec.table, CubicResource)
            for spec in specs
        )


def _decode_interpolation(
    path: str, data: Mapping[str, object], *, assets: AssetArrays | None = None
) -> InterpolationResource:
    """共用固定表的形状/样条解码，矩阵与普通通道使用相同数学。"""
    grids = tuple(cast(Sequence[object], data.get("grid_points", ())))
    grid_shape = tuple(
        np.asarray(PAYLOADS.resolve(grid, assets=assets)).size for grid in grids
    )
    if not grids:
        raise ValueError(f"Resource {path!r}: missing interpolation grid")
    values = data.get("values", [])
    array = np.asarray(PAYLOADS.resolve(values, assets=assets), dtype=np.float64)
    if array.shape[: len(grids)] != grid_shape:
        raise ValueError(f"Resource {path!r}: values leading shape does not match grid")
    values_grid = array.reshape((*grid_shape, -1))
    n_out = int(values_grid.shape[-1])
    method = data.get("method", "linear")
    if method == "linear":
        return InterpolationResource(
            path, grids, grid_shape, values, values_grid, n_out
        )
    elif method == "cubic":
        breaks = tuple(cast(Sequence[object], data["cubic_breaks"]))
        basis = tuple(cast(Sequence[object], data["cubic_basis"]))
        nodes = tuple(
            np.asarray(PAYLOADS.resolve(g, assets=assets), dtype=np.float64)
            for g in breaks
        )
        polynomials = tuple(
            np.asarray(PAYLOADS.resolve(g, assets=assets), dtype=np.float64)
            for g in basis
        )
        # 同一轴几何生成同一共享函数；这是去重身份，不是文件完整性校验。
        groups = tuple(
            "axis_" + hashlib.sha256(n.tobytes() + b.tobytes()).hexdigest()
            for n, b in zip(nodes, polynomials, strict=True)
        )
        coefficients = data["coefficients"]
        return CubicResource(
            path,
            grids,
            grid_shape,
            values,
            values_grid,
            n_out,
            breaks,
            basis,
            tuple(int(g.size - 1) for g in nodes),
            groups,
            coefficients,
            np.asarray(
                PAYLOADS.resolve(coefficients, assets=assets), dtype=np.float64
            ).reshape((*(int(g.size + 2) for g in nodes), n_out)),
            tuple(cast(Sequence[object], data["cubic_shared_axes"])),
            data["cubic_shared_coefficients"],
            np.asarray(
                PAYLOADS.resolve(data["cubic_shared_coefficients"], assets=assets),
                dtype=np.float64,
            ).reshape((*grid_shape, n_out)),
        )
    else:
        raise ValueError(
            f"Resource {path!r}: unsupported interpolation method {method!r}"
        )
