from typing import Literal

type DType = Literal["Float", "Bool"]

type Dimension = int | tuple[int, ...] | list[int]

type ManifoldType = Literal["Euclidean", "SO3"]
type SO3Representation = Literal["Quaternion", "RotationMatrix"]
type SO3Integrator = Literal["rkmk", "projected"]


__all__ = [
    "DType",
    "Dimension",
    "ManifoldType",
    "SO3Representation",
    "SO3Integrator",
]
