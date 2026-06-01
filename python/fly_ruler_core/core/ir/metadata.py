"""FlyRuler block metadata and configuration types."""

from __future__ import annotations

import json
from typing import Any, Literal, cast

import numpy as np
from pydantic import BaseModel, ConfigDict, model_validator
from pydantic import Field as PydanticField

from ...basic import Dimension, DType, ManifoldType

# ---------------------------------------------------------------------------
# 端口元数据 Spec 类
# ---------------------------------------------------------------------------


class PortSpecBase(BaseModel):
    """描述一个端口的公共元数据"""

    name: str
    dim: Dimension
    dtype: DType = "Float"
    description: str = ""
    unit: str = ""


class InputSpec(PortSpecBase):
    """描述一个输入端口的元数据"""

    ...


class OutputSpec(PortSpecBase):
    """
    描述一个输出端口的元数据。

    Attributes
    ----------
    source : Literal["state", "input"]
        ``"state"`` — 输出可直接从状态恢复（不依赖输入，可并行计算）。
        ``"input"`` — 输出依赖当前输入，需按拓扑序计算。
    """

    source: Literal["state", "input"] = "input"


class StateSpec(PortSpecBase):
    """描述一个连续状态变量的元数据"""

    manifold: ManifoldType = "Euclidean"

    @model_validator(mode="after")
    def _validate_manifold_storage(self) -> "StateSpec":
        if self.manifold == "SO3" and self.dim != (4,):
            raise ValueError("SO3 states must use dim=(4,) unit-quaternion storage.")
        return self


class DiscreteStateSpec(PortSpecBase):
    """描述一个离散状态变量的元数据"""

    ...


class ParamSpec(PortSpecBase):
    """描述一个静态参数的元数据"""

    default: Any | None = None


class SystemInputSpec(PortSpecBase):
    """描述一个系统输入端口的元数据"""

    ...


class SystemOutputSpec(PortSpecBase):
    """描述一个系统输出端口的元数据"""

    ...


# ---------------------------------------------------------------------------
# Block 接口元数据
# ---------------------------------------------------------------------------


class BlockInterface(BaseModel):
    """Pure metadata describing a block interface."""

    inputs: dict[str, InputSpec] = PydanticField(default_factory=dict)
    outputs: dict[str, OutputSpec] = PydanticField(default_factory=dict)
    states: dict[str, StateSpec] = PydanticField(default_factory=dict)
    discrete_states: dict[str, DiscreteStateSpec] = PydanticField(default_factory=dict)
    params: dict[str, ParamSpec] = PydanticField(default_factory=dict)

    model_config = ConfigDict(arbitrary_types_allowed=True)

    # ---- 文档化 ----

    @property
    def doc(self) -> str:
        doc_str = "Block Interface:\n"
        for label, group in [
            ("Inputs", self.inputs),
            ("Outputs", self.outputs),
            ("States", self.states),
            ("Discrete States", self.discrete_states),
            ("Parameters", self.params),
        ]:
            if group:
                doc_str += f"{label}:\n"
                for spec in group.values():
                    extra = ""
                    if isinstance(spec, StateSpec) and spec.manifold != "Euclidean":
                        extra = f", manifold={spec.manifold}"
                    doc_str += (
                        f"  - {spec.name} (dim={spec.dim}, dtype={spec.dtype}{extra}): "
                        f"{spec.description}\n"
                    )
        return doc_str


# ---------------------------------------------------------------------------
# BaseConfig — 用户配置基类
# ---------------------------------------------------------------------------


class BaseConfig(BaseModel):
    """FlyRuler 配置基类——所有组件配置的 Pydantic 基类。"""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    def model_dump(self, *args: Any, **kwargs: Any) -> dict[str, Any]:
        """Dump config with numpy values converted to JSON-friendly objects."""
        include_non_dump = kwargs.pop("include_non_dump", False)
        if not include_non_dump:
            kwargs["exclude"] = _merge_exclude(
                kwargs.get("exclude"), _dump_exclude_for_model(self)
            )
        return cast(dict[str, Any], _to_jsonable(super().model_dump(*args, **kwargs)))

    def model_dump_json(self, **kwargs: Any) -> str:
        """Dump config JSON while supporting numpy arrays and scalars."""
        json_kwargs = {
            key: kwargs.pop(key) for key in ("indent", "ensure_ascii") if key in kwargs
        }
        return json.dumps(self.model_dump(**kwargs), **json_kwargs)


# ---------------------------------------------------------------------------
# Field — pydantic 字段工厂，支持 fly_ruler_dump 可见性标记
# ---------------------------------------------------------------------------


def Field(*args: Any, dump: bool = True, **kwargs: Any) -> Any:
    """Create a Pydantic field with optional FlyRuler dump visibility."""
    extra = dict(kwargs.pop("json_schema_extra", {}) or {})
    extra["fly_ruler_dump"] = dump
    return PydanticField(*args, json_schema_extra=extra, **kwargs)


# ---------------------------------------------------------------------------
# 内部辅助函数
# ---------------------------------------------------------------------------


def _field_allows_dump(field: Any) -> bool:
    extra = field.json_schema_extra or {}
    if not isinstance(extra, dict):
        return True
    return bool(extra.get("fly_ruler_dump", True))


def _dump_exclude_for_model(model: "BaseConfig") -> dict[str, Any]:
    exclude: dict[str, Any] = {}
    for name, field in type(model).model_fields.items():
        if not _field_allows_dump(field):
            exclude[name] = True
            continue
        value = getattr(model, name, None)
        if isinstance(value, BaseConfig):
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
