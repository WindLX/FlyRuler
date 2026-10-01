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
