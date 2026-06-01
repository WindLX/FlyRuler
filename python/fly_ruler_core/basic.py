from typing import Literal

DType = Literal["Float", "Bool"]

Dimension = tuple[int, ...]

ManifoldType = Literal["Euclidean", "SO3"]

ManifoldIndicesPlan = dict[ManifoldType, list[tuple[int, int, int, int]]]
