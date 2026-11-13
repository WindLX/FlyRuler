"""显式提供者注册：后端实现、修订与能力，不参与模型声明。"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import TYPE_CHECKING, Literal, cast

from fly_ruler_core.model.operators import (
    OperatorDefinition,
    OperatorError,
    StaticValue,
)

if TYPE_CHECKING:
    import casadi as ca
    import jax
    import numpy as np
    from numpy.typing import NDArray


type OperatorBackend = Literal["numpy", "jax", "casadi"]
"""提供者支持的目标方言。"""
type OperatorCapability = Literal[
    "value", "jvp", "vjp", "jit", "vmap", "symbolic_ad", "codegen"
]
"""提供者明确声明的求值、变换与生成能力。"""
type OperatorFunction[ArrayT] = Callable[..., ArrayT]
"""接收有序 Tensor、返回单个 Tensor 的纯函数。"""


@dataclass(frozen=True)
class BackendImplementation[ArrayT]:
    """注册到单个后端的实现；工厂接收本次调用的静态属性。

    Args:
        factory: 返回纯函数的工厂；JAX 函数可带后端原生自定义导数。
        revision: 实现修订；修改求值或导数实现时必须更新。
        capabilities: 已验证的能力集合，默认仅 value。
        max_derivative_order: 支持的最高求导阶数，默认 1；None 表示不限阶数。
    """

    factory: Callable[[Mapping[str, StaticValue]], OperatorFunction[ArrayT]]
    """创建并绑定该调用的后端函数。"""
    revision: str
    """求值及导数实现的修订号。"""
    capabilities: frozenset[OperatorCapability] = frozenset({"value"})
    """明确声明且由提供者验证的后端能力。"""
    max_derivative_order: int | None = 1
    """最高导数阶数；None 表示不限。"""

    def __post_init__(self) -> None:
        """要求非空实现修订及 value 能力，并验证最高求导阶数后固定能力集合。"""
        if not self.revision.strip():
            raise ValueError("Implementation revision is required")
        capabilities = frozenset(self.capabilities)
        if "value" not in capabilities or not capabilities <= {
            "value",
            "jvp",
            "vjp",
            "jit",
            "vmap",
            "symbolic_ad",
            "codegen",
        }:
            raise ValueError("Invalid operator capabilities; value is required")
        if self.max_derivative_order is not None and self.max_derivative_order < 0:
            raise ValueError("Derivative order must be nonnegative")
        object.__setattr__(self, "capabilities", capabilities)


type _Implementation = (
    BackendImplementation[NDArray[np.float64]]
    | BackendImplementation[jax.Array]
    | BackendImplementation[ca.SX | ca.MX | ca.DM]
)


@dataclass(frozen=True)
class _Registration:
    """同一数学身份的只读定义及后端实现表；只由显式注册操作建立。"""

    definition: OperatorDefinition
    implementations: Mapping[OperatorBackend, _Implementation]


_REGISTRY: dict[tuple[str, str], _Registration] = {}


def register(
    definition: OperatorDefinition,
    implementations: Mapping[OperatorBackend, _Implementation],
) -> None:
    """显式注册提供者；同身份的不同定义或实现报冲突。

    Args:
        definition: 算子的数学定义。
        implementations: 后端名称到实现的映射。

    Raises:
        ValueError: 定义/实现冲突、后端名非法或实现为空。
    """
    if not implementations or not implementations.keys() <= {
        "numpy",
        "jax",
        "casadi",
    }:
        raise ValueError("Register one or more supported operator backends")
    entry = _Registration(definition, MappingProxyType(dict(implementations)))
    key = (definition.id, definition.version)
    previous = _REGISTRY.get(key)
    if previous is not None and previous != entry:
        raise ValueError(
            f"Conflicting registration for operator "
            f"{definition.id}@{definition.version}"
        )
    _REGISTRY[key] = entry


def _resolve(
    definition: OperatorDefinition,
    backend: str,
    path: str,
    required: frozenset[str],
    order: int = 0,
) -> _Implementation:
    """核对数学定义、目标实现、所需能力与导数阶数；不创建工厂函数或切换后端。"""
    registration = _REGISTRY.get((definition.id, definition.version))
    if registration is None:
        raise OperatorError(
            definition.id,
            path,
            backend,
            "definition",
            f"register semantic version {definition.version!r} "
            "before compiling or loading",
        )
    if registration.definition != definition:
        raise OperatorError(
            definition.id,
            path,
            backend,
            "definition",
            "registered contract differs from persisted definition",
        )
    implementation = registration.implementations.get(cast(OperatorBackend, backend))
    if implementation is None:
        raise OperatorError(
            definition.id,
            path,
            backend,
            "value",
            "no implementation registered for this backend",
        )
    missing = required - implementation.capabilities
    if missing:
        raise OperatorError(
            definition.id,
            path,
            backend,
            sorted(missing)[0],
            "required capability is not declared",
        )
    if (
        implementation.max_derivative_order is not None
        and order > implementation.max_derivative_order
    ):
        raise OperatorError(
            definition.id,
            path,
            backend,
            "derivative_order",
            f"order {order} exceeds supported {implementation.max_derivative_order}",
        )
    return implementation
