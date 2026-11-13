"""源资源的声明元数据与即时数学约束。"""

from dataclasses import dataclass
from typing import Literal

import numpy as np
from numpy.typing import NDArray


@dataclass(frozen=True)
class _InterpolatorDeclaration:
    """声明注册所需的插值元数据；payload 只包含源数据与数学规则。"""

    payload: dict[str, object]
    method: Literal["linear", "cubic"]
    input_dims: list[list[int]]
    value_shape: list[int]
    grid_shape: list[int]
    output_shape: list[int]
    n_out: int


def _validate_interpolation(
    grids: list[NDArray[np.float64]], values: NDArray[np.float64], method: str
) -> None:
    """检查节点与表值，不求解样条，不依赖后端。"""
    minimum = 4 if method == "cubic" else 2
    if any(
        grid.ndim != 1
        or grid.size < minimum
        or not np.all(np.isfinite(grid))
        or not np.all(np.diff(grid) > 0)
        for grid in grids
    ):
        raise ValueError(
            f"{method.title()} grids require at least {minimum} finite, "
            "strictly increasing nodes in a 1-D array"
        )
    if method == "cubic" and not np.all(np.isfinite(values)):
        raise ValueError("Cubic values must be finite")
