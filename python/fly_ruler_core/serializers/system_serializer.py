"""
System 序列化器

将 System 对象转换为 JSON，以及从 JSON 重建 System。

路径分隔符规则：
- System/Subsystem/Block 之间用 `.` 连接
- Port 和其父级用 `::` 连接
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Generic, Type

from .schema import (
    BlockData,
    ConnectionData,
    ExposedPortData,
    PortRef,
    SystemData,
)

if TYPE_CHECKING:
    from ..core.backend import MathBackend
    from ..block import Block
    from ..port import Port
    from ..system import System
    from ..types import Symbol


class SystemSerializer(Generic[Symbol]):
    """
    System 序列化器

    使用递归树形结构序列化/反序列化 System。
    """

    def __init__(
        self,
        backend: "MathBackend[Symbol]",
        block_registry: dict[str, Type["Block"]],
    ):
        """
        Args:
            backend: 数学后端
            block_registry: Block 类注册表，{type_id: BlockClass}
        """
        self.backend = backend
        self.block_registry = block_registry

    # =========================================================
    # 序列化 (System -> JSON)
    # =========================================================

    def dump(
        self,
        system: "System[Symbol]",
        ui_metadata: dict[str, Any] | None = None,
    ) -> SystemData:
        """
        将 System 序列化为 SystemData

        Args:
            system: 要序列化的 System
            ui_metadata: UI 元数据字典，key 为完整路径
        """
        ui_metadata = ui_metadata or {}
        return self._dump_system(system, ui_metadata)

    def _dump_system(
        self,
        system: "System[Symbol]",
        ui_metadata: dict[str, Any],
    ) -> SystemData:
        """递归序列化 System"""

        # 1. 序列化子系统（递归）
        subsystems_data = [
            self._dump_system(subsys, ui_metadata)
            for subsys in system.subsystems.values()
        ]

        # 2. 序列化 Blocks
        blocks_data = [
            self._dump_block(block, ui_metadata) for block in system.blocks.values()
        ]

        # 3. 序列化连接（使用相对路径）
        connections_data = [
            self._dump_connection(system, src_port, dst_port)
            for src_port, dst_port in system.connections
        ]

        # 4. 序列化暴露的端口
        exposed_inputs = [
            ExposedPortData(
                name=name,
                target=self._get_relative_port_ref_from_path(
                    system, proxy_port.target_port_path
                ),
            )
            for name, proxy_port in system.exposed_input_ports.items()
        ]

        exposed_outputs = [
            ExposedPortData(
                name=name,
                target=self._get_relative_port_ref_from_path(
                    system, proxy_port.target_port_path
                ),
            )
            for name, proxy_port in system.exposed_output_ports.items()
        ]

        return SystemData(
            name=system.name,
            subsystems=subsystems_data,
            blocks=blocks_data,
            connections=connections_data,
            exposed_inputs=exposed_inputs,
            exposed_outputs=exposed_outputs,
            ui_data=ui_metadata.get(system.path, {}),
        )

    def _dump_block(
        self,
        block: "Block",
        ui_metadata: dict[str, Any],
    ) -> BlockData:
        """序列化单个 Block"""
        return BlockData(
            name=block.name,
            type_id=block.__class__.__name__,
            config=(
                block.config.model_dump() if hasattr(block.config, "model_dump") else {}
            ),
            is_direct_feedthrough=block.is_direct_feedthrough,
            ui_data=ui_metadata.get(block.path, {}),
        )

    def _dump_connection(
        self,
        system: "System[Symbol]",
        src_port: "Port",
        dst_port: "Port",
    ) -> ConnectionData:
        """序列化连接，使用相对于 system 的路径"""
        return ConnectionData(
            src=self._get_relative_port_ref(system, src_port),
            dst=self._get_relative_port_ref(system, dst_port),
        )

    def _get_relative_port_ref(
        self,
        system: "System[Symbol]",
        port: "Port",
    ) -> PortRef:
        """
        获取端口相对于 system 的路径引用

        完整路径格式: "root.subsys.block::output"
        相对路径格式: "block::output" (相对于 root.subsys)

        分隔符:
        - System/Block 之间用 "."
        - Port 和其父级用 "::"
        """
        port_path = port.path  # e.g., "root.subsys.block::output"
        system_path = system.path  # e.g., "root.subsys"

        # 移除 system 路径前缀 + "."
        if port_path.startswith(system_path + "."):
            relative_path = port_path[len(system_path) + 1 :]
        elif port_path.startswith(system_path + "::"):
            # 端口直接属于当前系统（暴露的端口）- 这里不应该出现
            # 因为我们序列化的是 target port，不是 proxy port 本身
            relative_path = port_path[len(system_path) + 2 :]
            return PortRef.from_parts("", relative_path)
        else:
            relative_path = port_path

        return PortRef(path=relative_path)

    def _get_relative_port_ref_from_path(
        self,
        system: "System[Symbol]",
        port_path: str,
    ) -> PortRef:
        """
        从端口路径字符串获取相对于 system 的 PortRef

        用于暴露端口的 target_port_path 转换
        """
        system_path = system.path

        # 移除 system 路径前缀 + "."
        if port_path.startswith(system_path + "."):
            relative_path = port_path[len(system_path) + 1 :]
        elif port_path.startswith(system_path + "::"):
            # 端口直接属于当前系统
            relative_path = port_path[len(system_path) + 2 :]
            return PortRef.from_parts("", relative_path)
        else:
            relative_path = port_path

        return PortRef(path=relative_path)

    # =========================================================
    # 反序列化 (JSON -> System)
    # =========================================================

    def load(
        self, data: SystemData, parent: "System[Symbol] | None" = None
    ) -> "System[Symbol]":
        """
        从 SystemData 重建 System

        Args:
            data: SystemData 对象
            parent: 父 System（如果是根系统则为 None）
        """
        from ..system import System

        # 1. 创建 System
        if parent is None:
            system = System(
                backend=self.backend,
                name=data.name,
                parent=None,
            )
        else:
            system = parent.add_subsystem(data.name)

        # 2. 递归创建子系统
        for subsys_data in data.subsystems:
            self.load(subsys_data, parent=system)

        # 3. 创建 Blocks
        for block_data in data.blocks:
            self._load_block(system, block_data)

        # 4. 建立连接
        for conn_data in data.connections:
            self._load_connection(system, conn_data)

        # 5. 暴露端口
        for exposed_input in data.exposed_inputs:
            target_port = self._resolve_port_ref(system, exposed_input.target)
            system.expose_input(exposed_input.name, target_port)

        for exposed_output in data.exposed_outputs:
            target_port = self._resolve_port_ref(system, exposed_output.target)
            system.expose_output(exposed_output.name, target_port)

        return system

    def _load_block(
        self,
        system: "System[Symbol]",
        block_data: BlockData,
    ) -> "Block":
        """重建单个 Block"""
        block_cls = self.block_registry.get(block_data.type_id)
        if block_cls is None:
            raise ValueError(
                f"Unknown block type '{block_data.type_id}'. "
                f"Available types: {list(self.block_registry.keys())}"
            )

        # 从 BlockDefinition 重建配置
        if hasattr(block_cls, "Config") and block_data.config:
            config = block_cls.Config(**block_data.config)
        else:
            config = None

        return system.add_block(
            block_cls=block_cls,
            name=block_data.name,
            config=config,
            is_direct_feedthrough=block_data.is_direct_feedthrough,
        )

    def _load_connection(
        self,
        system: "System[Symbol]",
        conn_data: ConnectionData,
    ):
        """重建连接"""
        src_port = self._resolve_port_ref(system, conn_data.src)
        dst_port = self._resolve_port_ref(system, conn_data.dst)
        system.connect(src_port, dst_port)

    def _resolve_port_ref(
        self,
        system: "System[Symbol]",
        port_ref: PortRef,
    ) -> "Port":
        """
        解析端口引用，返回 Port 对象

        路径格式:
        - "block::port" -> system.block.port
        - "subsys.block::port" -> system.subsys.block.port
        - "subsys::exposed_port" -> system.subsys.exposed_port
        """
        owner_path, port_name = port_ref.split()
        owner_parts = owner_path.split(".") if owner_path else []

        # 遍历路径找到端口所有者 (Block 或 Subsystem)
        current: Any = system
        for part in owner_parts:
            current = getattr(current, part)

        # 获取端口
        return getattr(current, port_name)


# =========================================================
# 便捷函数
# =========================================================


def dump_system(
    system: "System",
    ui_metadata: dict[str, Any] | None = None,
) -> str:
    """将 System 序列化为 JSON 字符串"""
    # 简单的 registry：从 system 中收集所有 block 类型
    block_registry = _collect_block_types(system)

    serializer = SystemSerializer(
        backend=system.backend,
        block_registry=block_registry,
    )
    data = serializer.dump(system, ui_metadata)
    return data.to_json(indent=2)


def load_system(
    json_str: str,
    backend: "MathBackend",
    block_registry: dict[str, Type["Block"]],
) -> "System":
    """从 JSON 字符串重建 System"""
    data = SystemData.from_json(json_str)
    serializer = SystemSerializer(
        backend=backend,
        block_registry=block_registry,
    )
    return serializer.load(data)


def _collect_block_types(system: "System") -> dict[str, Type["Block"]]:
    """从 System 递归收集所有 Block 类型"""
    types: dict[str, Type["Block"]] = {}

    for block in system.blocks.values():
        types[block.__class__.__name__] = block.__class__

    for subsys in system.subsystems.values():
        types.update(_collect_block_types(subsys))

    return types
