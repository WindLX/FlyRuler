"""统一显式默认值解析与规范行优先初始缓冲区。"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Literal, cast

import numpy as np
from numpy.typing import NDArray

from .assets import _PAYLOADS, SourceAssets
from .layout import ModelLayout

__all__ = ["ModelInitialization", "InitialSpace"]

type InitialSpace = Literal["x", "xd", "p"]
"""允许声明默认值的连续状态、离散状态与参数空间。"""


@dataclass(frozen=True, init=False)
class ModelInitialization:
    """模型拥有的初始化规则；数值按需解析，每次返回独立可写副本。

    不隐式归一化流形，不持有仿真状态。缺失默认值的切片填零，矩阵按行优先
    展平。外置数组仍由模型 assets 拥有，不另建数值资产副本。
    """

    _layout: ModelLayout = field(repr=False)
    _assets: SourceAssets = field(repr=False, compare=False)
    _defaults_json: str = field(repr=False)

    def __init__(
        self,
        layout: ModelLayout,
        assets: SourceAssets,
        defaults: Mapping[str, Mapping[str, object]],
    ) -> None:
        """固定布局和默认值声明，隔离调用方的可变嵌套容器。

        Args:
            layout: 模型规范变量布局。
            assets: 外置默认值所引用的模型资产。
            defaults: x、xd、p 的路径到默认值声明映射，不提前读取数组。
        """
        object.__setattr__(self, "_layout", layout)
        object.__setattr__(self, "_assets", assets)
        object.__setattr__(self, "_defaults_json", json.dumps(dict(defaults)))

    def defaults(self, space: InitialSpace) -> dict[str, NDArray[np.float64]]:
        """解析一个空间的显式默认值，返回独立的宿主数组。

        Args:
            space: x、xd 或 p；不是所有变量都声明了默认值。

        Returns:
            完整路径到 float64 数组的映射，保留声明形状。

        Raises:
            KeyError: 空间无效或外置资产缺失。
        """
        declarations = cast(
            dict[str, dict[str, object]], json.loads(self._defaults_json)
        )
        return {
            path: np.array(
                _PAYLOADS.resolve(value, assets=self._assets),
                dtype=np.float64,
                copy=True,
            )
            for path, value in declarations[space].items()
        }

    def vector(self, space: InitialSpace) -> NDArray[np.float64]:
        """按规范布局打包完整初始向量，未声明切片填零。

        Args:
            space: x、xd 或 p。

        Returns:
            独立可写的 (N,) float64 行优先向量；空空间返回 (0,)。

        Raises:
            KeyError: 空间无效或外置资产缺失。
            ValueError: 默认值元素数与变量布局不符。
        """
        layout = self._layout.spaces[space]
        defaults = self.defaults(space)
        values = np.zeros(layout.total_size, dtype=np.float64)
        for info in layout.infos:
            if info.path in defaults:
                values[info.slice] = defaults[info.path].reshape(info.size)
        return values
