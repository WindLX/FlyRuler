"""目标调用要求的持久化投影与显式提供者核对。

解码只恢复事实；解析和核对才查询注册表，由生成或绑定阶段显式调用。
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import cast

from fly_ruler_core.model.operators import (
    OperatorDefinition,
    OperatorError,
    StaticValue,
    _definition,
)

from ._registry import OperatorBackend, OperatorCapability, _Implementation, _resolve


@dataclass(frozen=True)
class _CallRequirement:
    """一个目标活调用的数学契约、能力与实现修订，不持有执行函数。

    capabilities/max_derivative_order 只在生成时投影提供者身份，不从保存要求重建。
    """

    definition: OperatorDefinition
    attributes: Mapping[str, StaticValue]
    path: str
    derivative_order: int
    backend: OperatorBackend
    revision: str
    required: frozenset[OperatorCapability]
    capabilities: frozenset[OperatorCapability] = field(
        default=frozenset(), compare=False
    )
    max_derivative_order: int | None = field(default=None, compare=False)

    @property
    def specification(self) -> dict[str, object]:
        """返回只含数学定义和规范静态属性的独立调用描述。"""
        return {
            "definition": self.definition._schema(),
            "attributes": dict(self.attributes),
        }

    def metadata(self) -> dict[str, object]:
        """投影路径、调用、导数阶数、目标方言、修订与所需能力，不保存函数对象。"""
        return {
            "path": self.path,
            "specification": self.specification,
            "derivative_order": self.derivative_order,
            "backend": self.backend,
            "revision": self.revision,
            "required": sorted(self.required),
        }


def _fingerprint(requirements: tuple[_CallRequirement, ...]) -> list[dict[str, object]]:
    """按数学身份归并并排序活提供者修订及能力，作为目标缓存的实现输入。"""
    identities: dict[tuple[str, str], dict[str, object]] = {
        (item.definition.id, item.definition.version): {
            "id": item.definition.id,
            "version": item.definition.version,
            "revision": item.revision,
            "capabilities": sorted(item.capabilities),
            "max_derivative_order": item.max_derivative_order,
        }
        for item in requirements
    }
    return [identities[key] for key in sorted(identities)]


def _requirements(calls_json: str, backend: str) -> tuple[_CallRequirement, ...]:
    """为计划的活调用解析目标提供者，不创建工厂函数。

    Args:
        calls_json: Rust 执行切片收集的数学调用声明。
        backend: 本次生成的 NumPy、JAX 或 CasADi 方言。

    Returns:
        含修订、能力与求导阶数的不可变目标要求。

    Raises:
        OperatorError: 活调用缺少匹配定义、实现或所需能力。
    """
    calls = cast(list[dict[str, object]], json.loads(calls_json))
    result = []
    for site in calls:
        specification = cast(dict[str, object], site["specification"])
        definition = _definition(cast(dict[str, object], specification["definition"]))
        order = cast(int, site["derivative_order"])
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
                    definition.id,
                    cast(str, site["path"]),
                    backend,
                    "jvp",
                    "backend cannot evaluate a system Jacobian",
                )
            required.add(capability)
        implementation = _resolve(
            definition, backend, cast(str, site["path"]), frozenset(required), order
        )
        result.append(
            _CallRequirement(
                definition,
                definition._attributes(
                    cast(dict[str, object], specification["attributes"])
                ),
                cast(str, site["path"]),
                order,
                cast(OperatorBackend, backend),
                implementation.revision,
                frozenset(required),
                implementation.capabilities,
                implementation.max_derivative_order,
            )
        )
    return tuple(result)


def _restore_requirements(raw: object) -> tuple[_CallRequirement, ...]:
    """解码既有源码/manifest 字段，不从产物导入提供者。"""
    result = []
    for item in cast(list[dict[str, object]], raw):
        specification = cast(dict[str, object], item["specification"])
        definition = _definition(cast(dict[str, object], specification["definition"]))
        result.append(
            _CallRequirement(
                definition,
                definition._attributes(
                    cast(dict[str, object], specification["attributes"])
                ),
                cast(str, item["path"]),
                cast(int, item["derivative_order"]),
                cast(OperatorBackend, item["backend"]),
                cast(str, item["revision"]),
                frozenset(cast(list[OperatorCapability], item["required"])),
            )
        )
    return tuple(result)


def _resolve_requirement(
    item: _CallRequirement, *, codegen: bool = False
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
    requirements: tuple[_CallRequirement, ...], *, codegen: bool = False
) -> None:
    """在需要重新 lowering 或绑定时核对全部实现要求。"""
    for item in requirements:
        _resolve_requirement(item, codegen=codegen)
