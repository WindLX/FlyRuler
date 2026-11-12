"""规范布局上的默认值解析与行优先初始缓冲区打包。"""

from __future__ import annotations

from collections.abc import Mapping

import numpy as np
from numpy.typing import NDArray

from .assets import _PAYLOADS, AssetArrays
from .description import VariableSpaceDescription


def _resolve_defaults(
    defaults: Mapping[str, object], assets: AssetArrays
) -> dict[str, NDArray[np.float64]]:
    """从显式资产解析默认值，不隐式归一化流形状态。"""
    return {
        path: np.asarray(_PAYLOADS.resolve(value, assets=assets), dtype=np.float64)
        for path, value in defaults.items()
    }


def _pack_initial(
    space: VariableSpaceDescription, defaults: Mapping[str, NDArray[np.float64]]
) -> NDArray[np.float64]:
    """按规范布局打包已有默认值；未声明的切片填零。"""
    values = np.zeros(space.total_size, dtype=np.float64)
    for info in space.infos:
        if info.path in defaults:
            values[info.slice] = defaults[info.path].reshape(info.size)
    return values
