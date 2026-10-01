"""记录子包共用的类型别名。

`RecordKind` 枚举变量空间类别，`RecordValue` 覆盖用户可传入的取值形式，
`JsonValue` / `JsonObject` 描述元数据可序列化的 JSON 结构。
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Literal

import numpy as np
from fly_ruler_core import NumpyArray

type RecordKind = Literal["x", "xd", "y", "u", "p", "effect"]

type ArrayLike = np.ndarray | Sequence[float] | Sequence[Sequence[float]] | float | int
type RecordValue = ArrayLike | Mapping[str, ArrayLike] | None
type RecordArray = NumpyArray

type JsonValue = (
    str | int | float | bool | None | list["JsonValue"] | dict[str, "JsonValue"]
)
type JsonObject = dict[str, JsonValue]


__all__ = [
    "RecordKind",
    "ArrayLike",
    "RecordValue",
    "RecordArray",
    "JsonValue",
    "JsonObject",
]
