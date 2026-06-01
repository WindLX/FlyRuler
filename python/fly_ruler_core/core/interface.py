from __future__ import annotations

import json
from typing import Any, Literal, cast

import numpy as np
from pydantic import BaseModel, ConfigDict
from pydantic import Field as PydanticField

from ..basic import Dimension, DType, ManifoldType


class PortSpecBase(BaseModel):
    """描述一个输入或输出端口的元数据"""

    name: str
    dim: Dimension
    dtype: DType = "Float"
    description: str = ""
    unit: str = ""


class InputSpec(PortSpecBase):
    """描述一个输入端口的元数据"""

    ...


class OutputSpec(PortSpecBase):
    """描述一个输出端口的元数据

    source: "state" 表示该输出可直接从状态恢复（不依赖当前输入）。
            "input" 表示该输出依赖当前输入，需要在前向传播阶段计算。
    """

    source: Literal["state", "input"] = "input"


class StateSpec(PortSpecBase):
    """描述一个状态变量 (State) 的元数据"""

    manifold: ManifoldType = "Euclidean"


class DiscreteStateSpec(PortSpecBase):
    """描述一个离散状态变量 (Discrete State) 的元数据"""

    ...


class ParamSpec(PortSpecBase):
    """描述一个静态参数 (Parameter) 的元数据"""

    default: Any | None = None


class SystemInputSpec(PortSpecBase):
    """描述一个系统输入端口的元数据"""

    ...


class SystemOutputSpec(PortSpecBase):
    """描述一个系统输出端口的元数据"""

    ...


class BlockConfig(BaseModel):
    """Block 配置基类"""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    def model_dump(self, *args: Any, **kwargs: Any) -> dict[str, Any]:
        """Dump config with numpy values converted to JSON-friendly objects."""
        include_non_dump = kwargs.pop("include_non_dump", False)
        if not include_non_dump:
            kwargs["exclude"] = _merge_exclude(
                kwargs.get("exclude"),
                _dump_exclude_for_model(self),
            )
        return cast(dict[str, Any], _to_jsonable(super().model_dump(*args, **kwargs)))

    def model_dump_json(self, **kwargs: Any) -> str:
        """Dump config JSON while supporting numpy arrays and scalars."""
        json_kwargs = {
            key: kwargs.pop(key) for key in ("indent", "ensure_ascii") if key in kwargs
        }
        return json.dumps(self.model_dump(**kwargs), **json_kwargs)


def Field(*args: Any, dump: bool = True, **kwargs: Any) -> Any:
    """Create a Pydantic field with optional FlyRuler dump visibility."""
    extra = dict(kwargs.pop("json_schema_extra", {}) or {})
    extra["fly_ruler_dump"] = dump
    return PydanticField(*args, json_schema_extra=extra, **kwargs)


def _field_allows_dump(field: Any) -> bool:
    extra = field.json_schema_extra or {}
    if not isinstance(extra, dict):
        return True
    return bool(extra.get("fly_ruler_dump", True))


def _dump_exclude_for_model(model: "BlockConfig") -> dict[str, Any]:
    exclude: dict[str, Any] = {}
    for name, field in type(model).model_fields.items():
        if not _field_allows_dump(field):
            exclude[name] = True
            continue
        value = getattr(model, name, None)
        if isinstance(value, BlockConfig):
            nested = _dump_exclude_for_model(value)
            if nested:
                exclude[name] = nested
    return exclude


def _merge_exclude(existing: Any, generated: dict[str, Any]) -> Any:
    if not generated:
        return existing
    if existing is None:
        return generated
    if isinstance(existing, set):
        merged: dict[str, Any] = {key: True for key in existing}
        merged.update(generated)
        return merged
    if isinstance(existing, dict):
        merged = dict(existing)
        for key, value in generated.items():
            if merged.get(key) is True:
                continue
            if isinstance(merged.get(key), dict) and isinstance(value, dict):
                merged[key] = _merge_exclude(merged[key], value)
            else:
                merged[key] = value
        return merged
    return existing


def _to_jsonable(value: Any) -> Any:
    """Recursively convert numpy containers/scalars into plain Python values."""
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, dict):
        return {key: _to_jsonable(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_to_jsonable(item) for item in value]
    if isinstance(value, tuple):
        return [_to_jsonable(item) for item in value]
    return value


class BlockDefinition(BaseModel):
    inputs: dict[str, InputSpec] = {}
    outputs: dict[str, OutputSpec] = {}
    states: dict[str, StateSpec] = {}
    discrete_states: dict[str, DiscreteStateSpec] = {}
    params: dict[str, ParamSpec] = {}

    model_config = ConfigDict(arbitrary_types_allowed=True)

    def declare_input(
        self,
        name: str,
        dim: Dimension,
        dtype: DType = "Float",
        unit: str = "",
        desc: str = "",
    ) -> "BlockDefinition":
        self.inputs[name] = InputSpec(
            name=name, dim=dim, dtype=dtype, unit=unit, description=desc
        )

        return self

    def declare_output(
        self,
        name: str,
        dim: Dimension,
        dtype: DType = "Float",
        unit: str = "",
        desc: str = "",
        source: Literal["state", "input"] = "input",
    ) -> "BlockDefinition":
        self.outputs[name] = OutputSpec(
            name=name, dim=dim, dtype=dtype, unit=unit, description=desc, source=source
        )

        return self

    def declare_state(
        self,
        name: str,
        dim: Dimension,
        dtype: DType = "Float",
        unit: str = "",
        desc: str = "",
        manifold: ManifoldType = "Euclidean",
    ) -> "BlockDefinition":
        if manifold == "SO3" and dim != (4,):
            raise ValueError(
                "SO3 states must use dim=(4,) unit-quaternion storage in v1."
            )
        self.states[name] = StateSpec(
            name=name,
            dim=dim,
            dtype=dtype,
            unit=unit,
            description=desc,
            manifold=manifold,
        )

        return self

    def declare_discrete_state(
        self,
        name: str,
        dim: Dimension,
        dtype: DType = "Float",
        unit: str = "",
        desc: str = "",
    ) -> "BlockDefinition":
        self.discrete_states[name] = DiscreteStateSpec(
            name=name, dim=dim, dtype=dtype, unit=unit, description=desc
        )

        return self

    def declare_param(
        self,
        name: str,
        dim: Dimension,
        dtype: DType = "Float",
        unit: str = "",
        desc: str = "",
        default: Any | None = None,
    ) -> "BlockDefinition":
        self.params[name] = ParamSpec(
            name=name,
            dim=dim,
            dtype=dtype,
            unit=unit,
            description=desc,
            default=default,
        )

        return self

    @property
    def doc(self) -> str:
        doc_str = "Block Definition:\n"

        if self.inputs:
            doc_str += "Inputs:\n"
            for input_spec in self.inputs.values():
                doc_str += (
                    f"  - {input_spec.name} "
                    f"(dim={input_spec.dim}, dtype={input_spec.dtype}): "
                    f"{input_spec.description}\n"
                )

        if self.outputs:
            doc_str += "Outputs:\n"
            for output_spec in self.outputs.values():
                doc_str += (
                    f"  - {output_spec.name} "
                    f"(dim={output_spec.dim}, dtype={output_spec.dtype}): "
                    f"{output_spec.description}\n"
                )

        if self.states:
            doc_str += "States:\n"
            for state_spec in self.states.values():
                doc_str += (
                    f"  - {state_spec.name} "
                    f"(dim={state_spec.dim}, dtype={state_spec.dtype}, "
                    f"manifold={state_spec.manifold}): "
                    f"{state_spec.description}\n"
                )

        if self.discrete_states:
            doc_str += "Discrete States:\n"
            for dspec in self.discrete_states.values():
                doc_str += (
                    f"  - {dspec.name} "
                    f"(dim={dspec.dim}, dtype={dspec.dtype}): "
                    f"{dspec.description}\n"
                )

        if self.params:
            doc_str += "Parameters:\n"
            for param_spec in self.params.values():
                doc_str += (
                    f"  - {param_spec.name} "
                    f"(dim={param_spec.dim}, dtype={param_spec.dtype}): "
                    f"{param_spec.description}\n"
                )

        return doc_str
