"""打包在包资源中的 F-16 气动数据表加载工具。

``.dat`` 文件保存 pyf16 的列主序张量，加载时按 ``order="F"`` 重排，使张量
索引顺序与源 C 代码一致。``ALPHA1``~``DH2`` 是各表的坐标轴向量名。
"""

from __future__ import annotations

from functools import lru_cache
from importlib import resources

import numpy as np
from numpy.typing import NDArray


@lru_cache(maxsize=None)
def load_vector(name: str) -> NDArray[np.float64]:
    """从包资源读取一维 ``.dat`` 向量。

    Args:
        name: 资源文件名，例如 ``"ALPHA1.dat"``。

    Returns:
        按空白分隔解析出的一维 ``float64`` 数组。

    Raises:
        ValueError: 资源为空或包含非有限值。
    """

    text = resources.files("fr_f16.data").joinpath(name).read_text()
    values = np.fromstring(text, sep=" ", dtype=np.float64)
    if values.size == 0 or not np.isfinite(values).all():
        raise ValueError(f"{name}: expected finite nonempty resource")
    values.setflags(write=False)
    return values


@lru_cache(maxsize=None)
def load_table(name: str, shape: tuple[int, ...]) -> NDArray[np.float64]:
    """按源 C 代码的列主序约定读取 pyf16 张量。

    Args:
        name: 资源文件名，例如 ``"CX0120_ALPHA1_BETA1_DH1_201.dat"``。
        shape: 目标张量形状，其元素总数必须等于表值个数。

    Returns:
        形状为 ``shape`` 的 ``float64`` 数组，按 ``order="F"`` 重排。

    Raises:
        ValueError: 表值个数与 ``shape`` 的元素总数不一致。
    """

    raw = load_vector(name)
    expected = int(np.prod(shape))
    if raw.size != expected:
        raise ValueError(f"{name}: expected {expected} values, found {raw.size}")
    return raw.reshape(shape, order="F")


ALPHA1 = "ALPHA1.dat"
"""迎角坐标轴，`-20`~`90` deg，20 个点，用于覆盖失速后的大迎角表。"""
ALPHA2 = "ALPHA2.dat"
"""迎角坐标轴，`-20`~`45` deg，14 个点，用于常规迎角范围的表。"""
BETA1 = "BETA1.dat"
"""侧滑角坐标轴，`-30`~`30` deg，19 个点，非等间距。"""
DH1 = "DH1.dat"
"""升降舵偏度坐标轴，`-25`~`25` deg，5 个点，用于俯仰主操纵表。"""
DH2 = "DH2.dat"
"""升降舵偏度坐标轴，`-25`~`25` deg，3 个点，用于稀疏的偏航/滚转表。"""


def load_axis(name: str) -> NDArray[np.float64]:
    """读取并校验严格递增的标定轴。

    Args:
        name: 包资源轴文件名。

    Returns:
        至少两个有限点的只读一维数组。

    Raises:
        ValueError: 轴点不足或顺序未严格递增。
    """
    values = load_vector(name)
    if values.size < 2 or np.any(np.diff(values) <= 0):
        raise ValueError(f"{name}: axis must be strictly increasing")
    return values
