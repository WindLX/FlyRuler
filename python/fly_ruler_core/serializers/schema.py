"""
序列化 Schema 定义

采用递归树形结构，自然映射 System 层级关系。

Block 端口信息直接来自 BlockDefinition.model_dump()，
不需要自定义 PortData —— BlockDefinition 本身就是 Pydantic BaseModel。

路径分隔符规则：
- System/Subsystem/Block 之间用 `.` 连接
- Port 和其父级用 `::` 连接
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class BlockSchema(BaseModel):
    """Block 实例数据"""

    name: str  # Block 名称
    type_id: str  # Block 类名
    config: dict[str, Any] = Field(default_factory=dict)  # Block.Config.model_dump()
    definition: dict[str, Any] = Field(
        default_factory=dict
    )  # BlockDefinition.model_dump()


class ConnectionSchema(BaseModel):
    """连接数据，使用相对路径字符串"""

    src: str  # "owner::port_name"
    dst: str  # "owner::port_name"


class InterfaceAliasSchema(BaseModel):
    """SystemInterface alias — semantic name for a group of compiled model variables."""

    name: str
    port_paths: list[str] = Field(default_factory=list)


class SystemSchema(BaseModel):
    """
    System 描述（递归结构）

    纯结构信息，用于 graph 可视化：
    - blocks: 含 BlockDefinition 完整端口信息
    - subsystems: 递归嵌套
    - connections: 内部连线
    - exposed_inputs/outputs: SystemInputSpec/SystemOutputSpec.model_dump() 字典列表
    - interface_aliases: SystemInterface 别名映射
    """

    name: str
    blocks: list[BlockSchema] = Field(default_factory=list)
    subsystems: list["SystemSchema"] = Field(default_factory=list)
    connections: list[ConnectionSchema] = Field(default_factory=list)
    exposed_inputs: list[dict[str, Any]] = Field(default_factory=list)
    exposed_outputs: list[dict[str, Any]] = Field(default_factory=list)
    interface_aliases: list[InterfaceAliasSchema] = Field(default_factory=list)

    def to_json(self, **kwargs: Any) -> str:
        return self.model_dump_json(**kwargs)


# 支持递归模型
SystemSchema.model_rebuild()
