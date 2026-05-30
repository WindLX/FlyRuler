"""
System 序列化器

将 System 对象序列化为 JSON 文件，供 fly_ruler_graph 可视化。

用法:
    from fly_ruler_core.serializers import dump_system
    dump_system(system, "output.json")

路径分隔符规则：
- System/Subsystem/Block 之间用 `.` 连接
- Port 和其父级用 `::` 连接
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ..core import Block, System
from .schema import BlockSchema, ConnectionSchema, InterfaceAliasSchema, SystemSchema


def _make_relative_port_path(system: System[Any], port_path: str) -> str:
    """将端口的绝对路径转换为相对于 system 的路径"""
    system_path = system.path
    if port_path.startswith(system_path + "."):
        return port_path[len(system_path) + 1 :]
    if port_path.startswith(system_path + "::"):
        return port_path[len(system_path) + 2 :]
    return port_path


def _dump_block(block: Block[Any, Any]) -> BlockSchema:
    """序列化单个 Block"""
    definition = block.define(block.config)
    return BlockSchema(
        name=block.name,
        type_id=block.__class__.__name__,
        config=block.config.model_dump(),
        definition=definition.model_dump(),
    )


def _proxy_spec_dict(system: System[Any], name: str, proxy: Any) -> dict[str, Any]:
    """序列化 SystemProxySpec，使用暴露名称并转换 target_port_path 为相对路径"""
    d = proxy.spec.model_dump()
    d["name"] = name  # 使用暴露名称，而非内部目标端口名
    d["target_port_path"] = _make_relative_port_path(system, d["target_port_path"])
    return d


def dump_system(system: System[Any]) -> SystemSchema:
    """递归序列化 System，返回 SystemSchema 对象"""

    subsystems = [dump_system(sub) for sub in system.subsystems.values()]
    blocks = [_dump_block(b) for b in system.blocks.values()]

    connections = [
        ConnectionSchema(
            src=_make_relative_port_path(system, src.path),
            dst=_make_relative_port_path(system, dst.path),
        )
        for src, dst in system.connections
    ]

    exposed_inputs = [
        _proxy_spec_dict(system, name, proxy)
        for name, proxy in system.exposed_input_ports.items()
    ]

    exposed_outputs = [
        _proxy_spec_dict(system, name, proxy)
        for name, proxy in system.exposed_output_ports.items()
    ]

    interface_aliases = [
        InterfaceAliasSchema(
            name=name,
            port_paths=[_make_relative_port_path(system, p.path) for p in ports],
        )
        for name, ports in system.interface.aliases.items()
    ]

    return SystemSchema(
        name=system.name,
        subsystems=subsystems,
        blocks=blocks,
        connections=connections,
        exposed_inputs=exposed_inputs,
        exposed_outputs=exposed_outputs,
        interface_aliases=interface_aliases,
    )


def dump_system_to_file(system: System[Any], filepath: str | Path) -> Path:
    """
    将 System 序列化并写入 JSON 文件

    Args:
        system: 要序列化的 System 对象
        filepath: 输出文件路径

    Returns:
        写入的文件 Path

    Example:
        >>> dump_system_to_file(system, "quadcopter.json")
        PosixPath('quadcopter.json')
    """
    filepath = Path(filepath)
    data = dump_system(system)
    filepath.write_text(data.to_json(indent=2))
    return filepath
