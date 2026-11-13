"""插值资源声明的输入规范化与快照。"""

from collections.abc import Sequence
from typing import Literal, cast

import numpy as np
from numpy.typing import ArrayLike

from fly_ruler_core.model.resources._declarations import (
    _InterpolatorDeclaration,
    _validate_interpolation,
)

from ._assets import _externalize


def _prepare_interpolator(
    path: str,
    grid_points: Sequence[ArrayLike],
    values: ArrayLike,
    method: str,
    n_out: int | None,
    *,
    extrapolation: Literal["polynomial", "linear"] = "polynomial",
) -> _InterpolatorDeclaration:
    """校验固定表并快照源数据，不求解样条或调用后端。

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
    _validate_interpolation(grids, array, method)
    data: dict[str, object] = {
        "grid_points": [
            _externalize(grid, kind="resource", path=path, role=f"grid_points_{axis}")
            for axis, grid in enumerate(grids)
        ],
        "values": _externalize(array, kind="resource", path=path, role="values"),
        "method": method,
        "extrapolation": extrapolation,
        "n_out": inferred_n_out,
        "output_shape": output_shape,
    }
    return _InterpolatorDeclaration(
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
