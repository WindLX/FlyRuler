"""用户纯函数算子的定义、显式注册和后端绑定。

应用用 ``register`` 绑定数学定义与后端实现，再用 ``fr.math.call`` 连接有序输入。
提供者负责原始值和导数；IR 保存数据契约，程序和产物记录后端实现修订。
使用流程见[用户章节](/guide/components/core/08-operators)，
IR 与缓存机制见[开发者章节](/dev/components/core/14-operators)。

## 定义、工厂与调用契约

``OperatorDefinition`` 用 ID 和语义版本标识数学契约，有序 ``inputs`` 和单个
``output`` 均为静态零至二维 ``TensorSpec``。逻辑 dtype 为 ``Float`` 或 ``Bool``，
浮点精度遵循 backend/target；``(1,)`` 归一化为标量 ``()``。

``AttributeSpec`` 声明 Python 内建标量属性。``float`` 接受有限浮点或整数并规范化
为浮点，``int`` 持久化为有符号 64 位整数，``bool`` 与 ``str`` 只接受对应标量。
``default=None`` 表示必填；数值范围是闭区间。属性不求导，可求导参数必须作为输入。

``BackendImplementation.factory`` 接收只读的规范化属性映射，返回按输入顺序接收
Tensor、返回单 Tensor 的纯函数。JAX/Torch 可带后端原生自定义导数；CasADi 返回符号
展开。adapter 恢复输入 shape 和逻辑 dtype；Bool 从扁平浮点 ABI 恢复为布尔数组，
整数字面量按目标转成浮点 Tensor。每种调用描述在一次模块绑定中创建一个函数，
执行时使用已绑定实现快照。

## 能力与导数阶数

| 能力 | 需要此能力的入口 |
| --- | --- |
| value | 所有后端的原始求值，注册时必须声明 |
| jit | JAX 生成模型的可 JIT 函数 |
| jvp | JAX 系统 Jacobian 的前向微分 |
| vjp | Torch 系统 Jacobian 的反向微分；JAX 也可声明反向支持 |
| vmap | 提供者支持的样本或方向批处理，需要分别验证 |
| symbolic_ad | CasADi 系统 Jacobian 的符号求导 |
| codegen | CasADi 实现可生成 native/C++/PX4 所需的 C |

最高导数阶数默认 1；0 仅求值，None 不限制。FlyRuler 在自身的导数查询中检查能力
和阶数，应用直接调用 JAX/Torch 变换时由后端执行。JVP 必须对输入方向线性；
只支持 custom_vjp 的提供者不能声明 jvp。能力声明不会补写缺失的导数规则。

## 生命周期、持久化与错误

注册键是 ``(id, version)``。相同定义和相同实现对象可重复注册，不同定义、工厂或
修订不能覆盖同身份记录。加载前由应用显式注册提供者；artifact 不自动导入模块。

数学契约变化更新语义版本；同契约下求值或导数实现变化更新对应后端 revision，
使 program/native/项目缓存失效。加载核对定义、后端能力与实现修订，不匹配时报
``OperatorError``；无 call 的模型不增加注册要求。

``OperatorError`` 的稳定错误码是 ``flyruler.operator.contract``，携带
``operator_id``、``path``、``backend`` 和 ``capability``。声明的数量、shape/dtype
及属性非法时报 ValueError/TypeError；实际输出违反约定在构图、追踪或求值时失败。
NumPy/JAX/Torch 检查输出 shape/dtype；CasADi 检查符号形状，布尔语义由提供者遵守。
"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from math import isfinite
from types import MappingProxyType
from typing import Literal, TypeVar, cast

from .basic import DType
from .runtime.backend import CasadiArray, JaxArray, NumpyArray, TorchArray

type StaticValue = bool | int | float | str
"""可持久化的静态标量属性值。"""
type OperatorBackend = Literal["numpy", "jax", "torch", "casadi"]
"""首版用户算子支持的后端名称。"""
type OperatorCapability = Literal[
    "value", "jvp", "vjp", "jit", "vmap", "symbolic_ad", "codegen"
]
"""提供者明确声明的求值、变换与生成能力。"""
ArrayT = TypeVar("ArrayT")


type OperatorFunction[ArrayT] = Callable[..., ArrayT]
"""接收定义中有序 Tensor 输入、返回单个 Tensor 的后端纯函数。"""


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
        if not self.id.strip() or not self.version.strip() or not self.contract.strip():
            raise ValueError(
                "Operator ID, semantic version and mathematical contract are required"
            )
        if any(not key.isidentifier() for key in self.attributes):
            raise ValueError("Static attribute names must be identifiers")
        object.__setattr__(self, "inputs", tuple(self.inputs))
        object.__setattr__(self, "attributes", MappingProxyType(dict(self.attributes)))

    def _schema(self) -> dict[str, object]:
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


@dataclass(frozen=True)
class BackendImplementation[ArrayT]:
    """注册到单个后端的实现；工厂接收本次调用的静态属性。

    Args:
        factory: 返回纯函数的工厂；JAX/Torch 函数可带后端原生自定义导数。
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
    BackendImplementation[NumpyArray]
    | BackendImplementation[JaxArray]
    | BackendImplementation[TorchArray]
    | BackendImplementation[CasadiArray]
)


@dataclass(frozen=True)
class _Registration:
    definition: OperatorDefinition
    implementations: Mapping[OperatorBackend, _Implementation]


_REGISTRY: dict[tuple[str, str], _Registration] = {}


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
        "torch",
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


def _definition(schema: Mapping[str, object]) -> OperatorDefinition:
    def tensor(raw: object) -> TensorSpec:
        item = cast(dict[str, object], raw)
        return TensorSpec(
            tuple(cast(list[int], item["shape"])), cast(DType, item["dtype"])
        )

    attributes = cast(dict[str, dict[str, object]], schema["attributes"])
    return OperatorDefinition(
        id=cast(str, schema["id"]),
        version=cast(str, schema["version"]),
        inputs=tuple(tensor(raw) for raw in cast(list[object], schema["inputs"])),
        output=tensor(schema["output"]),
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


def _resolve(
    definition: OperatorDefinition,
    backend: str,
    path: str,
    required: frozenset[str],
    order: int = 0,
) -> _Implementation:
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


def _call_schema(
    definition: OperatorDefinition, attributes: Mapping[str, object]
) -> dict[str, object]:
    registration = _REGISTRY.get((definition.id, definition.version))
    if registration is None or registration.definition != definition:
        raise OperatorError(
            definition.id,
            "<declaration>",
            "all",
            "definition",
            "explicitly register this definition before calling it",
        )
    return {
        "definition": definition._schema(),
        "attributes": dict(definition._attributes(attributes)),
    }


def _call_key(specification: Mapping[str, object]) -> str:
    return json.dumps(
        specification, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )


@dataclass(frozen=True)
class _CallRequirement:
    """一次编译绑定的数学调用、能力和实现修订；编码只发生在持久化 seam。"""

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
        return {
            "definition": self.definition._schema(),
            "attributes": dict(self.attributes),
        }

    def metadata(self) -> dict[str, object]:
        return {
            "path": self.path,
            "specification": self.specification,
            "derivative_order": self.derivative_order,
            "backend": self.backend,
            "revision": self.revision,
            "required": sorted(self.required),
        }


def _fingerprint(requirements: tuple[_CallRequirement, ...]) -> list[dict[str, object]]:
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
                "torch": "vjp",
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


def _validate_requirements(
    requirements: tuple[_CallRequirement, ...], *, codegen: bool = False
) -> None:
    for item in requirements:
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


def _bind_calls(
    requirements: tuple[_CallRequirement, ...],
) -> dict[str, OperatorFunction[object]]:
    _validate_requirements(requirements)
    result: dict[str, OperatorFunction[object]] = {}
    for item in requirements:
        key = _call_key(item.specification)
        if key in result:
            continue
        implementation = cast(
            BackendImplementation[object],
            _resolve(
                item.definition,
                item.backend,
                item.path,
                item.required,
                item.derivative_order,
            ),
        )
        function = implementation.factory(item.attributes)
        result[key] = _checked_function(function, item.definition, item.backend)
    return result


def _checked_function(
    function: OperatorFunction[object],
    definition: OperatorDefinition,
    backend: OperatorBackend,
) -> OperatorFunction[object]:
    # Each branch uses a typed backend boundary. Shape/dtype checks are static
    # under JAX/Torch transforms; no host conversion of traced arrays.
    if backend == "casadi":
        import casadi as ca

        def symbolic(*inputs: object) -> object:
            args = [
                ca.reshape(
                    cast(CasadiArray, value),
                    *(
                        spec.shape
                        if len(spec.shape) == 2
                        else ((spec.shape[0], 1) if spec.shape else (1, 1))
                    ),
                )
                for value, spec in zip(inputs, definition.inputs, strict=True)
            ]
            output = cast(CasadiArray, function(*args))
            shape = definition.output.shape
            expected = (
                shape if len(shape) == 2 else ((shape[0], 1) if shape else (1, 1))
            )
            if output.shape != expected:
                raise ValueError(
                    f"Operator {definition.id} returned {output.shape}, "
                    f"expected {expected}"
                )
            return output

        return symbolic
    if backend == "jax":
        import jax.numpy as jnp

        def jax_function(*inputs: object) -> object:
            args = []
            for value, spec in zip(inputs, definition.inputs, strict=True):
                array = jnp.asarray(cast(JaxArray, value))
                if spec.dtype == "Bool":
                    array = array.astype(jnp.bool_)
                elif not jnp.issubdtype(array.dtype, jnp.floating):
                    array = array.astype(jnp.asarray(0.0).dtype)
                args.append(array.reshape(spec.shape))
            output = jnp.asarray(cast(JaxArray, function(*args)))
            if output.shape != definition.output.shape or (
                not jnp.issubdtype(output.dtype, jnp.floating)
                if definition.output.dtype == "Float"
                else output.dtype != jnp.bool_
            ):
                raise ValueError(
                    f"Operator {definition.id} returned incorrect shape/dtype"
                )
            return output

        return jax_function
    if backend == "torch":
        import torch

        def torch_function(*inputs: object) -> object:
            args = [
                (
                    cast(TorchArray, value).to(dtype=torch.bool)
                    if spec.dtype == "Bool"
                    else cast(TorchArray, value)
                ).reshape(spec.shape)
                for value, spec in zip(inputs, definition.inputs, strict=True)
            ]
            output = cast(TorchArray, function(*args))
            if tuple(output.shape) != definition.output.shape or (
                not output.is_floating_point()
                if definition.output.dtype == "Float"
                else output.dtype != torch.bool
            ):
                raise ValueError(
                    f"Operator {definition.id} returned incorrect shape/dtype"
                )
            return output

        return torch_function
    import numpy as np

    def numpy_function(*inputs: object) -> object:
        args = [
            np.asarray(
                value, dtype=np.bool_ if spec.dtype == "Bool" else float
            ).reshape(spec.shape)
            for value, spec in zip(inputs, definition.inputs, strict=True)
        ]
        output = np.asarray(function(*args))
        if output.shape != definition.output.shape or (
            not np.issubdtype(output.dtype, np.floating)
            if definition.output.dtype == "Float"
            else output.dtype != np.bool_
        ):
            raise ValueError(f"Operator {definition.id} returned incorrect shape/dtype")
        return output

    return numpy_function


__all__ = [
    "TensorSpec",
    "AttributeSpec",
    "OperatorDefinition",
    "BackendImplementation",
    "OperatorFunction",
    "OperatorError",
    "StaticValue",
    "OperatorBackend",
    "OperatorCapability",
    "register",
]
