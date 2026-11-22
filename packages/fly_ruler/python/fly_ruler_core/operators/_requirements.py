"""目标调用要求的持久化投影与显式提供者核对。

解码只恢复事实；解析和核对才查询注册表，由生成或绑定阶段显式调用。
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Annotated, cast

from pydantic import BaseModel, ConfigDict, PlainSerializer

from fly_ruler_core._document import _Fields
from fly_ruler_core.model.operators import (
    OperatorDefinition,
    OperatorError,
    StaticValue,
    _definition,
)

from ._registry import OperatorBackend, OperatorCapability, _Implementation, _resolve


@dataclass(frozen=True)
class OperatorRequirement:
    """一个已生成目标实际使用的算子，不持有执行函数或生成机的注册状态。"""

    definition: OperatorDefinition
    """算子的数学定义与端口。"""
    attributes: Mapping[str, StaticValue]
    """该调用已确定的静态属性。"""
    path: str
    """模型中的调用位置。"""
    derivative_order: int
    """该位置要求的最高导数阶数。"""
    backend: OperatorBackend
    """执行或生成调用使用的方言。"""
    revision: str
    """生成目标时使用的实现修订。"""
    required: frozenset[OperatorCapability]
    """此调用所需的最小能力集。"""

    def __post_init__(self) -> None:
        """固定完整实参及所需能力，防止生成后的调用受外部映射或注册变更影响。"""
        if not self.revision.strip():
            raise ValueError("Target operator requires an implementation revision")
        if self.attributes.keys() != self.definition.attributes.keys():
            raise ValueError("Target operator requires its complete static attributes")
        object.__setattr__(
            self, "attributes", self.definition._attributes(self.attributes)
        )
        object.__setattr__(self, "required", frozenset(self.required))

    @property
    def specification(self) -> dict[str, object]:
        """返回只含数学定义和规范静态属性的独立调用描述。"""
        return {
            "definition": self.definition._schema(),
            "attributes": dict(self.attributes),
        }

    def _metadata(self) -> dict[str, object]:
        """投影路径、调用、导数阶数、目标方言、修订与所需能力，不保存函数对象。"""
        return {
            "path": self.path,
            "specification": self.specification,
            "derivative_order": self.derivative_order,
            "backend": self.backend,
            "revision": self.revision,
            "required": sorted(self.required),
        }


def _required_capabilities(
    backend: str, order: int, operator_id: str, path: str
) -> frozenset[OperatorCapability]:
    """从方言及活调用的求导阶数确定最低能力，不查询提供者。"""
    required: set[OperatorCapability] = {"value"}
    if backend == "jax":
        required.add("jit")
    if order:
        derivatives: dict[str, OperatorCapability] = {
            "jax": "jvp",
            "casadi": "symbolic_ad",
        }
        capability = derivatives.get(backend)
        if capability is None:
            raise OperatorError(
                operator_id,
                path,
                backend,
                "jvp",
                "backend cannot evaluate a system Jacobian",
            )
        required.add(capability)
    return frozenset(required)


def _operator_inputs(
    calls_json: str, backend: str
) -> tuple[tuple[OperatorRequirement, ...], list[dict[str, object]]]:
    """为计划的活调用解析目标提供者，不创建工厂函数。

    Args:
        calls_json: Rust 执行切片收集的数学调用声明。
        backend: 本次生成的 NumPy、JAX 或 CasADi 方言。

    Returns:
        有序调用契约和只用于生成缓存身份的提供者指纹。

    Raises:
        OperatorError: 活调用缺少匹配定义、实现或所需能力。
    """
    calls = cast(list[dict[str, object]], json.loads(calls_json))
    identities: dict[tuple[str, str], dict[str, object]] = {}
    result = []
    for site in calls:
        specification = cast(dict[str, object], site["specification"])
        definition = _definition(cast(dict[str, object], specification["definition"]))
        order = cast(int, site["derivative_order"])
        required = _required_capabilities(
            backend, order, definition.id, cast(str, site["path"])
        )
        implementation = _resolve(
            definition, backend, cast(str, site["path"]), required, order
        )
        result.append(
            OperatorRequirement(
                definition,
                cast(Mapping[str, StaticValue], specification["attributes"]),
                cast(str, site["path"]),
                order,
                cast(OperatorBackend, backend),
                implementation.revision,
                required,
            )
        )
        identities[definition.id, definition.version] = {
            "id": definition.id,
            "version": definition.version,
            "revision": implementation.revision,
            "capabilities": sorted(implementation.capabilities),
            "max_derivative_order": implementation.max_derivative_order,
        }
    return tuple(result), [identities[key] for key in sorted(identities)]


class _SavedSpecification(BaseModel):
    """持久化的数学定义与该调用的静态实参，不含实现。"""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    definition: Annotated[
        OperatorDefinition, PlainSerializer(OperatorDefinition._schema)
    ]
    attributes: _Fields[StaticValue]


class _SavedCall(BaseModel):
    """磁盘中的调用要求；数学声明按计划的规范投影逐项核对。"""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    path: str
    specification: _SavedSpecification
    derivative_order: int
    backend: OperatorBackend
    revision: str
    required: tuple[OperatorCapability, ...]

    def restore(self) -> OperatorRequirement:
        """构造与生成器相同的数学契约；恢复不查找或创建实际实现。"""
        definition = self.specification.definition
        if len(self.required) != len(set(self.required)):
            raise ValueError("Duplicate target operator capabilities")
        return OperatorRequirement(
            definition,
            self.specification.attributes,
            self.path,
            self.derivative_order,
            self.backend,
            self.revision,
            frozenset(self.required),
        )


def _validate_declarations(
    requirements: tuple[OperatorRequirement, ...], calls_json: str, backend: str
) -> None:
    """对生成或恢复的调用核对计划顺序、数学语义和方言能力，不验证本机实现。"""
    declarations = [
        {
            "path": item.path,
            "specification": item.specification,
            "derivative_order": item.derivative_order,
        }
        for item in requirements
    ]
    if declarations != json.loads(calls_json) or any(
        item.backend != backend
        or item.required
        != _required_capabilities(
            backend, item.derivative_order, item.definition.id, item.path
        )
        for item in requirements
    ):
        raise ValueError("Target operator declarations do not match its compiled plan")


def _resolve_requirement(
    item: OperatorRequirement, *, codegen: bool = False
) -> _Implementation:
    """核对一个保存要求，返回本次阶段使用的不可变提供者记录。"""
    required = item.required | ({"codegen"} if codegen else set())
    implementation = _resolve(
        item.definition, item.backend, item.path, required, item.derivative_order
    )
    if implementation.revision != item.revision:
        raise OperatorError(
            item.definition.id,
            item.path,
            item.backend,
            "revision",
            "artifact implementation revision differs; compile a new artifact",
        )
    return implementation


def _validate_requirements(
    requirements: tuple[OperatorRequirement, ...], *, codegen: bool = False
) -> None:
    """在需要重新 lowering 或绑定时核对全部实现要求。"""
    for item in requirements:
        _resolve_requirement(item, codegen=codegen)
