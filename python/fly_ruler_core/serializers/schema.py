"""
序列化 Schema 定义

采用递归树形结构，自然映射 System 层级关系。

路径分隔符规则：
- System/Subsystem/Block 之间用 `.` 连接：`subsys.block`
- Port 和其父级用 `::` 连接：`block::output`、`subsys::exposed_port`
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class PortRef(BaseModel):
    """
    端口引用，使用相对路径

    路径格式：
    - Block 端口: "block_name::port_name"
    - 嵌套路径: "subsys.block::port_name"
    - 子系统暴露端口: "subsys::exposed_port"
    """

    path: str

    @classmethod
    def from_parts(cls, owner_path: str, port_name: str) -> "PortRef":
        """从所有者路径和端口名构建引用"""
        if owner_path:
            return cls(path=f"{owner_path}::{port_name}")
        return cls(path=f"::{port_name}")

    def split(self) -> tuple[str, str]:
        """
        分割为 (owner_path, port_name)

        例如:
        - "block::output" -> ("block", "output")
        - "subsys.block::input" -> ("subsys.block", "input")
        - "subsys::exposed" -> ("subsys", "exposed")
        """
        if "::" not in self.path:
            raise ValueError(f"Invalid port reference: '{self.path}', missing '::'")
        idx = self.path.rfind("::")
        owner_path = self.path[:idx]
        port_name = self.path[idx + 2 :]
        return owner_path, port_name

    def get_owner_parts(self) -> list[str]:
        """
        获取所有者路径的各部分

        例如:
        - "subsys.block::output" -> ["subsys", "block"]
        - "block::input" -> ["block"]
        """
        owner_path, _ = self.split()
        return owner_path.split(".") if owner_path else []


class ConnectionData(BaseModel):
    """连接数据"""

    src: PortRef  # 源端口路径
    dst: PortRef  # 目标端口路径


class ExposedPortData(BaseModel):
    """暴露端口数据"""

    name: str  # 暴露的端口名称
    target: PortRef  # 目标端口路径（相对于当前 System）


class BlockData(BaseModel):
    """Block 实例数据"""

    name: str  # Block 名称
    type_id: str  # Block 类名（用于从 registry 获取类）
    config: dict[str, Any] = Field(default_factory=dict)  # Block 配置
    is_direct_feedthrough: bool = True
    ui_data: dict[str, Any] = Field(default_factory=dict)  # UI 元数据（位置等）


class SystemData(BaseModel):
    """
    System 数据（递归结构）

    一个 System 包含：
    - 子系统列表（每个子系统也是 SystemData）
    - Block 列表
    - 内部连接列表（src 和 dst 都在当前 System 内部）
    - 暴露的输入/输出端口
    """

    name: str
    subsystems: list["SystemData"] = Field(default_factory=list)
    blocks: list[BlockData] = Field(default_factory=list)
    connections: list[ConnectionData] = Field(default_factory=list)
    exposed_inputs: list[ExposedPortData] = Field(default_factory=list)
    exposed_outputs: list[ExposedPortData] = Field(default_factory=list)
    ui_data: dict[str, Any] = Field(default_factory=dict)  # System 级别的 UI 元数据

    def to_json(self, **kwargs: Any) -> str:
        return self.model_dump_json(**kwargs)

    @classmethod
    def from_json(cls, json_str: str) -> "SystemData":
        return cls.model_validate_json(json_str)


# 支持递归模型
SystemData.model_rebuild()
