"""模型声明与数值设置共享的基础领域类型。"""

from typing import Literal

__all__ = [
    "DType",
    "Dimension",
    "ManifoldType",
    "SO3Representation",
    "SO3Integrator",
]


type DType = Literal["Float", "Bool"]

type Dimension = int | tuple[int, ...] | list[int]

type ManifoldType = Literal["Euclidean", "SO3"]
type SO3Representation = Literal["Quaternion", "RotationMatrix"]
type SO3Integrator = Literal["rkmk", "projected"]
