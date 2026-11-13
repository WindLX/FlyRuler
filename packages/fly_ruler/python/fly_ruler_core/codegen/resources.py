"""目标生成资源视图与规范数学结果解码。

消费 ModelProgram 的准备资源与显式资产，不求解样条；目标专属的几何拼装、
矩阵排列和资源打包由各后端生成实现负责。
"""

import hashlib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import cast

import numpy as np
from numpy.typing import NDArray

from fly_ruler_core._core import PyCompiledPlan
from fly_ruler_core.model.assets import _PAYLOADS, AssetArrays

type ResourceMap = Mapping[str, Mapping[str, object]]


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
    knots: tuple[object, ...]
    shared_coefficients: object
    shared_coefficient_grid: NDArray[np.float64]
    extrapolation: str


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
        np.asarray(_PAYLOADS.resolve(grid, assets=assets)).size for grid in grids
    )
    if not grids:
        raise ValueError(f"Resource {path!r}: missing interpolation grid")
    values = data.get("values", [])
    array = np.asarray(_PAYLOADS.resolve(values, assets=assets), dtype=np.float64)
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
        if "prepared" not in data:
            raise ValueError(f"Cubic resource {path!r} requires compiler.prepare")
        prepared = cast(Mapping[str, object], data["prepared"])
        breaks = tuple(cast(Sequence[object], prepared["breaks"]))
        basis = tuple(cast(Sequence[object], prepared["basis"]))
        nodes = tuple(
            np.asarray(_PAYLOADS.resolve(g, assets=assets), dtype=np.float64)
            for g in breaks
        )
        polynomials = tuple(
            np.asarray(_PAYLOADS.resolve(g, assets=assets), dtype=np.float64)
            for g in basis
        )
        # 同一轴几何生成同一共享函数；这是去重身份，不是文件完整性校验。
        groups = tuple(
            "axis_" + hashlib.sha256(n.tobytes() + b.tobytes()).hexdigest()
            for n, b in zip(nodes, polynomials, strict=True)
        )
        coefficients = prepared["coefficients"]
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
                _PAYLOADS.resolve(coefficients, assets=assets), dtype=np.float64
            ).reshape((*(int(g.size + 2) for g in nodes), n_out)),
            tuple(cast(Sequence[object], prepared["knots"])),
            prepared["spline_coefficients"],
            np.asarray(
                _PAYLOADS.resolve(prepared["spline_coefficients"], assets=assets),
                dtype=np.float64,
            ).reshape((*grid_shape, n_out)),
            cast(str, data["extrapolation"]),
        )
    else:
        raise ValueError(
            f"Resource {path!r}: unsupported interpolation method {method!r}"
        )
