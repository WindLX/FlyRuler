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
    interface: dict[str, Any] = Field(default_factory=dict)
    outputs: dict[str, Any] = Field(default_factory=dict)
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


class PortSchema(BaseModel):
    """Serialized system port metadata."""

    name: str
    path: str
    dim: tuple[int, ...]
    dtype: Literal["Float", "Bool"]
    description: str = ""
    unit: str = ""
    expr: Any | None = None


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
    implicit_connections: list[ConnectionSchema] = Field(default_factory=list)

    def to_json(self, **kwargs: Any) -> str:
        kwargs.setdefault("by_alias", True)
        return self.model_dump_json(**kwargs)
