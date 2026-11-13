"""可保存的规范资源表示，不含后端对象或声明状态。"""

from __future__ import annotations

import json
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from typing import cast

import numpy as np
from numpy.typing import NDArray


@dataclass(frozen=True)
class _CubicSplineData:
    """同一数学样条的局部多项式、节点和控制系数。"""

    coefficients: NDArray[np.float64]
    breaks: tuple[NDArray[np.float64], ...]
    basis: tuple[NDArray[np.float64], ...]
    knots: tuple[NDArray[np.float64], ...]
    spline_coefficients: NDArray[np.float64]


class PreparedResources(Mapping[str, Mapping[str, object]]):
    """完整模型的准备资源；查询返回独立投影，不暴露内部可变容器。

    Args:
        payloads: 完整资源路径到源声明与规范数学准备结果的映射。
    """

    def __init__(self, payloads: Mapping[str, Mapping[str, object]]) -> None:
        """保存资源投影并隔离调用方的可变字典。

        Args:
            payloads: 可 JSON 编码的资源元数据与数组引用。
        """
        self._payloads_json = {
            path: json.dumps(dict(data), sort_keys=True, allow_nan=False)
            for path, data in payloads.items()
        }
        self._paths = tuple(sorted(payloads))

    def __getitem__(self, key: str) -> Mapping[str, object]:
        """解码指定路径的独立资源投影，调用方修改嵌套容器不会改变保存事实。"""
        return cast(dict[str, object], json.loads(self._payloads_json[key]))

    def __iter__(self) -> Iterator[str]:
        """按固定的排序路径遍历，不批量反序列化全部资源。"""
        return iter(self._paths)

    def __len__(self) -> int:
        """返回完整准备资源的路径数，不按目标活根裁剪。"""
        return len(self._paths)

    def to_dict(self) -> dict[str, dict[str, object]]:
        """返回可独立修改的完整资源投影。

        Returns:
            按完整路径索引的 JSON 安全字典；修改不影响模型资源。
        """
        return {path: dict(self[path]) for path in self._paths}
