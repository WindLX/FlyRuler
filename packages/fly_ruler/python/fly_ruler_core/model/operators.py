"""用户纯函数算子的数学契约。

定义只描述有序 Tensor、静态属性与数学语义，不依赖提供者注册或执行后端。
用 ``fr.math.call`` 把契约封入声明；后端实现在 ``fly_ruler_core.operators`` 注册。
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from math import isfinite
from types import MappingProxyType
from typing import Literal, cast

from .types import DType

__all__ = [
    "TensorSpec",
    "AttributeSpec",
    "OperatorDefinition",
    "OperatorError",
    "StaticValue",
]


type StaticValue = bool | int | float | str
"""可持久化的静态标量属性值。"""


def _tensor_spec(raw: object) -> TensorSpec:
    """从保存的逻辑 shape 与 dtype 重建 TensorSpec，不请求后端数组实现。"""
    item = cast(dict[str, object], raw)
    return TensorSpec(tuple(cast(list[int], item["shape"])), cast(DType, item["dtype"]))


@dataclass(frozen=True)
class TensorSpec:
    """用户算子的静态 Tensor 元数据。

    Args:
        shape: 零至二维形状；长度一的向量按 FlyRuler 标量规范化。
        dtype: Float 或 Bool；Float 精度沿用所选后端/target 的精度。
    """

    shape: tuple[int, ...] = ()
    """静态形状；空元组表示标量。"""
    dtype: DType = "Float"
    """逻辑数据类型；不覆盖后端的浮点精度策略。"""

    def __post_init__(self) -> None:
        """限制零至二维正整数形状与逻辑 dtype，把长度一向量规范为标量。"""
        if len(self.shape) > 2 or any(
            type(size) is not int or size < 1 for size in self.shape
        ):
            raise ValueError(
                "TensorSpec.shape must have zero to two positive dimensions"
            )
        if self.dtype not in ("Float", "Bool"):
            raise ValueError("TensorSpec.dtype must be Float or Bool")
        object.__setattr__(
            self, "shape", () if tuple(self.shape) == (1,) else tuple(self.shape)
        )

    def _schema(self) -> dict[str, object]:
        """投影可持久化的逻辑 shape 与 dtype，不加入任何后端精度或数组类型。"""
        return {"shape": list(self.shape), "dtype": self.dtype}


@dataclass(frozen=True)
class AttributeSpec:
    """静态属性的标量类型、默认值与可选闭区间。

    Args:
        kind: float、int、bool 或 str。
        default: 默认值；None 表示调用者必须指定。
        minimum: 数值属性的下界，None 不限制。
        maximum: 数值属性的上界，None 不限制。
    """

    kind: Literal["float", "int", "bool", "str"]
    """静态标量类型。"""
    default: StaticValue | None = None
    """属性默认值；None 表示必填。"""
    minimum: float | None = None
    """数值属性的闭区间下界。"""
    maximum: float | None = None
    """数值属性的闭区间上界。"""

    def __post_init__(self) -> None:
        """验证标量属性种类、有限闭区间关系及非空默认值，不做隐式跨类型解析。"""
        if self.kind not in ("float", "int", "bool", "str"):
            raise ValueError("Unknown attribute kind")
        if self.kind in ("bool", "str") and (
            self.minimum is not None or self.maximum is not None
        ):
            raise ValueError("Only numeric attributes have bounds")
        if any(
            limit is not None and not isfinite(limit)
            for limit in (self.minimum, self.maximum)
        ):
            raise ValueError("Attribute bounds must be finite")
        if (
            self.minimum is not None
            and self.maximum is not None
            and self.minimum > self.maximum
        ):
            raise ValueError("Attribute minimum exceeds maximum")
        if self.default is not None:
            self._validate(self.default, "default")

    def _validate(self, value: object, name: str) -> StaticValue:
        """检查内建标量类型与数值边界；float 属性允许整数输入并规范为浮点。"""
        allowed = {"float": (int, float), "int": (int,), "bool": (bool,), "str": (str,)}
        if type(value) not in allowed[self.kind]:
            raise TypeError(f"Static attribute {name!r} requires {self.kind}")
        result = cast(StaticValue, value)
        if self.kind in ("float", "int"):
            number = float(result)
            if (
                not isfinite(number)
                or (self.minimum is not None and number < self.minimum)
                or (self.maximum is not None and number > self.maximum)
            ):
                raise ValueError(
                    f"Static attribute {name!r} violates its numeric bounds"
                )
            return number if self.kind == "float" else result
        return result

    def _schema(self) -> dict[str, object]:
        """投影属性种类、默认值和闭区间；None 默认值继续表示调用者必填。"""
        return {
            "kind": self.kind,
            "default": self.default,
            "minimum": self.minimum,
            "maximum": self.maximum,
        }


@dataclass(frozen=True)
class OperatorDefinition:
    """与后端实现分开的用户数学定义。

    Args:
        id: 应用命名空间内的稳定算子标识。
        version: 数学语义版本；改变契约时使用新版本。
        inputs: 有序的输入 TensorSpec。
        output: 唯一输出的 TensorSpec。
        contract: 数学含义、定义域及分支/导数约定。
        attributes: 静态属性名到 schema 的映射；不参与求导。
    """

    id: str
    """稳定的算子 ID。"""
    version: str
    """数学语义版本。"""
    inputs: tuple[TensorSpec, ...]
    """有序输入规格。"""
    output: TensorSpec
    """唯一输出规格。"""
    contract: str
    """数学与定义域说明。"""
    attributes: Mapping[str, AttributeSpec] = field(default_factory=dict)
    """静态属性 schema；不包含运行期数组。"""

    def __post_init__(self) -> None:
        """验证数学身份与说明，快照有序输入及只读属性声明，不查询提供者注册。"""
        if not self.id.strip() or not self.version.strip() or not self.contract.strip():
            raise ValueError(
                "Operator ID, semantic version and mathematical contract are required"
            )
        if any(not key.isidentifier() for key in self.attributes):
            raise ValueError("Static attribute names must be identifiers")
        object.__setattr__(self, "inputs", tuple(self.inputs))
        object.__setattr__(self, "attributes", MappingProxyType(dict(self.attributes)))

    def _schema(self) -> dict[str, object]:
        """完整投影数学定义与端口属性，不包含实现工厂、修订或运行资源。"""
        return {
            "id": self.id,
            "version": self.version,
            "inputs": [spec._schema() for spec in self.inputs],
            "output": self.output._schema(),
            "attributes": {
                name: spec._schema() for name, spec in self.attributes.items()
            },
            "contract": self.contract,
        }

    def _attributes(self, values: Mapping[str, object]) -> Mapping[str, StaticValue]:
        """拒绝未知或缺失属性，应用默认值并交付只读的规范标量映射。"""
        unknown = values.keys() - self.attributes.keys()
        if unknown:
            raise ValueError(f"Unknown attributes for {self.id}: {sorted(unknown)}")
        result: dict[str, StaticValue] = {}
        for name, spec in self.attributes.items():
            value = values.get(name, spec.default)
            if value is None:
                raise ValueError(f"Missing attribute {name!r} for {self.id}")
            result[name] = spec._validate(value, name)
        return MappingProxyType(result)


class OperatorError(ValueError):
    """用户调用缺少定义、版本、实现或能力的可定位错误。

    Args:
        operator_id: 涉及的算子 ID。
        path: 模型节点路径。
        backend: 请求的后端。
        capability: 缺失或不匹配的能力。
        reason: 失败原因。
    """

    operator_id: str
    """涉及的用户算子 ID。"""
    path: str
    """具体模型节点路径或声明位置。"""
    backend: str
    """请求的目标后端。"""
    capability: str
    """缺失或不匹配的定义、能力或修订。"""

    code = "flyruler.operator.contract"
    """稳定错误码。"""

    def __init__(
        self, operator_id: str, path: str, backend: str, capability: str, reason: str
    ) -> None:
        """构造包含算子身份、节点位置与目标能力的错误。

        Args:
            operator_id: 涉及的算子 ID。
            path: 模型节点路径。
            backend: 请求的后端。
            capability: 缺失或不匹配的能力。
            reason: 失败原因。
        """
        self.operator_id = operator_id
        self.path = path
        self.backend = backend
        self.capability = capability
        super().__init__(
            f"[{self.code}] operator={operator_id} path={path} "
            f"backend={backend} capability={capability}: {reason}"
        )


def _definition(schema: Mapping[str, object]) -> OperatorDefinition:
    """由保存 schema 重建数学定义，重新维护 shape、属性及定义自身的不变量。"""

    attributes = cast(dict[str, dict[str, object]], schema["attributes"])
    return OperatorDefinition(
        id=cast(str, schema["id"]),
        version=cast(str, schema["version"]),
        inputs=tuple(_tensor_spec(raw) for raw in cast(list[object], schema["inputs"])),
        output=_tensor_spec(schema["output"]),
        contract=cast(str, schema["contract"]),
        attributes={
            name: AttributeSpec(
                cast(Literal["float", "int", "bool", "str"], spec["kind"]),
                cast(StaticValue | None, spec["default"]),
                cast(float | None, spec["minimum"]),
                cast(float | None, spec["maximum"]),
            )
            for name, spec in attributes.items()
        },
    )


def _call_schema(
    definition: OperatorDefinition, attributes: Mapping[str, object]
) -> dict[str, object]:
    """校验并快照一次调用的数学定义与静态属性，不要求提供者已注册。"""
    return {
        "definition": definition._schema(),
        "attributes": dict(definition._attributes(attributes)),
    }


def _call_key(specification: Mapping[str, object]) -> str:
    """按稳定键顺序编码调用描述，供同一目标内的工厂绑定消重。"""
    return json.dumps(
        specification, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )
