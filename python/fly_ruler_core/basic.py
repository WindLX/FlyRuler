from typing import Literal

DType = Literal["Float", "Bool"]

Dimension = int | tuple[int, ...] | list[int]

ManifoldType = Literal["Euclidean", "SO3"]
SO3Integrator = Literal["rkmk", "projected"]

ManifoldIndicesPlan = dict[ManifoldType, list[tuple[int, int, int, int]]]
