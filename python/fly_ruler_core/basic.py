from typing import Literal

DType = Literal["Float", "Bool"]

Dimension = tuple[int, ...]

ManifoldType = Literal["Euclidean", "Quaternion", "SO3", "SE3"]

ManifoldIndicesPlan = dict[ManifoldType, list[tuple[int, int]]]
