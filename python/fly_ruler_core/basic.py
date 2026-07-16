from typing import Literal

DType = Literal["Float", "Bool"]

Dimension = int | tuple[int, ...] | list[int]

ManifoldType = Literal["Euclidean", "SO3"]
SO3Representation = Literal["Quaternion", "RotationMatrix"]
SO3Integrator = Literal["rkmk", "projected"]
