"""Pydantic schema for serialized FlyRuler SystemIR."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

SCHEMA_NAME = "fly-ruler.system-ir"


class ConnectionSchema(BaseModel):
    """Connection between two absolute signal paths."""

    src: str
    dst: str


class BlockSchema(BaseModel):
    """Serialized block IR."""

    key: str
    type_id: str
    config: dict[str, Any] = Field(default_factory=dict)
    inputs: dict[str, "PortDeclSchema"] = Field(default_factory=dict)
    outputs: dict[str, "PortDeclSchema"] = Field(default_factory=dict)
    states: dict[str, "PortDeclSchema"] = Field(default_factory=dict)
    discrete_states: dict[str, "PortDeclSchema"] = Field(default_factory=dict)
    params: dict[str, "PortDeclSchema"] = Field(default_factory=dict)
    output_exprs: dict[str, Any] = Field(default_factory=dict)
    dynamics: dict[str, Any] = Field(default_factory=dict)
    next_step: dict[str, Any] = Field(default_factory=dict)
    constraints: dict[str, Any] = Field(default_factory=dict)
    effects: dict[str, Any] = Field(default_factory=dict)


class ResourceSchema(BaseModel):
    """Serialized resource declaration."""

    path: str
    name: str
    kind: str
    data: dict[str, Any] = Field(default_factory=dict)
    input_dims: list[tuple[int, ...]] = Field(default_factory=list)
    output_dim: tuple[int, ...] | None = None
    value_shape: tuple[int, ...] | None = None
    grid_shape: tuple[int, ...] | None = None
    method: str = "linear"


class PortSchema(BaseModel):
    """Serialized system port metadata."""

    name: str
    path: str
    dim: tuple[int, ...]
    dtype: Literal["Float", "Bool"]
    description: str = ""
    unit: str = ""
    expr: Any | None = None
    expr_id: str | None = None
    signal_kind: str | None = None
    default_value: Any | None = None
    manifold: str = "Euclidean"


class PortDeclSchema(BaseModel):
    """Serialized block-local physical signal declaration."""

    name: str
    path: str
    dim: tuple[int, ...]
    dtype: Literal["Float", "Bool"]
    kind: str
    description: str = ""
    unit: str = ""
    default_value: Any | None = None
    manifold: str = "Euclidean"


class SystemSchema(BaseModel):
    """Serialized FlyRuler SystemIR."""

    model_config = ConfigDict(populate_by_name=True)

    schema_: str = Field(default=SCHEMA_NAME, alias="schema")
    name: str
    blocks: dict[str, BlockSchema] = Field(default_factory=dict)
    connections: list[ConnectionSchema] = Field(default_factory=list)
    system_inputs: list[PortSchema] = Field(default_factory=list)
    system_outputs: list[PortSchema] = Field(default_factory=list)
    resources: dict[str, ResourceSchema] = Field(default_factory=dict)

    def to_json(self, **kwargs: Any) -> str:
        kwargs.setdefault("by_alias", True)
        return self.model_dump_json(**kwargs)
