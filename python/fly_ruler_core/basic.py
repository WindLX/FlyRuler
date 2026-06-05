from typing import Literal

DType = Literal["Float", "Bool"]

Dimension = int | tuple[int, ...] | list[int]

ManifoldType = Literal["Euclidean", "SO3"]

ManifoldIndicesPlan = dict[ManifoldType, list[tuple[int, int, int, int]]]
