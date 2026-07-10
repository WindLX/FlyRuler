from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Literal, TypeAlias

import numpy as np

RecordKind: TypeAlias = Literal["x", "xd", "y", "u", "p", "effect"]

ArrayLike: TypeAlias = (
    np.ndarray | Sequence[float] | Sequence[Sequence[float]] | float | int
)
RecordValue: TypeAlias = ArrayLike | Mapping[str, ArrayLike] | None
RecordArray: TypeAlias = np.ndarray

JsonValue: TypeAlias = (
    str | int | float | bool | None | list["JsonValue"] | dict[str, "JsonValue"]
)
JsonObject: TypeAlias = dict[str, JsonValue]

RowValue: TypeAlias = int | float | str | bool | None
RecordRow: TypeAlias = dict[str, RowValue]
