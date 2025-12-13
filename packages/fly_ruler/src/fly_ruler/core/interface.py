from __future__ import annotations

from typing import Any, Literal

import numpy as np
from pydantic import BaseModel, ConfigDict, field_serializer


ManifoldType = Literal["euclidean", "quaternion"]


class PortSpec(BaseModel):
    """描述一个输入或输出端口的元数据"""

    name: str
    shape: tuple[int, ...]
    unit: str = ""
    description: str = ""
    optional: bool = False


class StateSpec(BaseModel):
    """描述一个状态变量 (State) 的元数据"""

    name: str
    shape: tuple[int, ...]
    unit: str = ""
    description: str = ""
    manifold: ManifoldType = "euclidean"


class ParamSpec(BaseModel):
    """描述一个静态参数 (Parameter) 的元数据"""

    name: str
    shape: tuple[int, ...]
    unit: str = ""
    description: str = ""
    default: Any = None

    model_config = ConfigDict(arbitrary_types_allowed=True)

    @field_serializer("default")
    def serialize_default(self, value: Any, _info):
        """当转换为 JSON 时，将 numpy array 转为 list"""
        if isinstance(value, np.ndarray):
            return value.tolist()
        return value


class BlockConfig(BaseModel):
    """Block 配置基类"""

    model_config = ConfigDict(arbitrary_types_allowed=True)


class BlockDefinition(BaseModel):
    inputs: dict[str, PortSpec] = {}
    outputs: dict[str, PortSpec] = {}
    states: dict[str, StateSpec] = {}
    discrete_states: dict[str, StateSpec] = {}
    params: dict[str, ParamSpec] = {}

    model_config = ConfigDict(arbitrary_types_allowed=True)

    def declare_input(
        self,
        name: str,
        shape: tuple[int, ...],
        unit: str = "",
        desc: str = "",
        optional: bool = False,
    ) -> "BlockDefinition":
        self.inputs[name] = PortSpec(
            name=name, shape=shape, unit=unit, description=desc, optional=optional
        )

        return self

    def declare_output(
        self,
        name: str,
        shape: tuple[int, ...],
        unit: str = "",
        desc: str = "",
        optional: bool = False,
    ) -> "BlockDefinition":
        self.outputs[name] = PortSpec(
            name=name, shape=shape, unit=unit, description=desc, optional=optional
        )

        return self

    def declare_state(
        self,
        name: str,
        shape: tuple[int, ...],
        unit: str = "",
        desc: str = "",
        manifold: ManifoldType = "euclidean",
    ) -> "BlockDefinition":
        self.states[name] = StateSpec(
            name=name, shape=shape, unit=unit, description=desc, manifold=manifold
        )

        return self

    def declare_discrete_state(
        self,
        name: str,
        shape: tuple[int, ...],
        unit: str = "",
        desc: str = "",
        manifold: ManifoldType = "euclidean",
    ) -> "BlockDefinition":
        self.discrete_states[name] = StateSpec(
            name=name, shape=shape, unit=unit, description=desc, manifold=manifold
        )

        return self

    def declare_param(
        self,
        name: str,
        shape: tuple[int, ...],
        unit: str = "",
        desc: str = "",
        default: Any = None,
    ) -> "BlockDefinition":
        self.params[name] = ParamSpec(
            name=name, shape=shape, unit=unit, description=desc, default=default
        )

        return self
