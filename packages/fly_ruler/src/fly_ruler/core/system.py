from __future__ import annotations

from typing import Any, Generic, Type

from pydantic import BaseModel

from .types import Mou
from .backend import MathBackend
from .block import Block
from .interface import PortSpec
from .exceptions import DefinitionError, PortError, ConnectionError


class Connection(BaseModel):
    """描述从源端口到目标端口的连接"""

    src_block: str
    src_port: str
    tgt_block: str
    tgt_port: str


class System(Generic[Mou]):
    """
    系统容器，管理子 Block 及其连接关系
    """

    def __init__(self, backend: Type[MathBackend[Mou]], name: str = "system"):
        self.backend = backend
        self.name = name
        self._subsystems: dict[str, Block[Mou, Any]] = {}
        self._connections: list[Connection] = []

        self._inputs: dict[str, PortSpec] = {}
        self._outputs: dict[str, PortSpec] = {}
        # 记录暴露给外部的端口映射: self_port_name -> (internal_block_name, internal_port_name)
        self._input_map: dict[str, tuple[str, str]] = {}
        self._output_map: dict[str, tuple[str, str]] = {}

    @property
    def subsystems(self) -> dict[str, Block[Mou, Any]]:
        return self._subsystems

    @property
    def connections(self) -> list[Connection]:
        return self._connections

    @property
    def inputs(self) -> dict[str, PortSpec]:
        return self._inputs

    @property
    def outputs(self) -> dict[str, PortSpec]:
        return self._outputs

    @property
    def input_map(self) -> dict[str, tuple[str, str]]:
        return self._input_map

    @property
    def output_map(self) -> dict[str, tuple[str, str]]:
        return self._output_map

    def _parse_port_path(self, path: str) -> tuple[str, str]:
        parts = path.split(".")
        if len(parts) != 2:
            raise ConnectionError(
                f"Invalid port path '{path}'. Expected 'block.port'.",
                f"System: '{self.name}'",
            )
        return parts[0], parts[1]

    def add_block(self, block: Block[Mou, Any]) -> "System":
        """添加一个子模块"""
        if isinstance(block, System):
            raise DefinitionError(
                f"Nesting Systems is not allowed in FlyRuler's Flat Architecture.\n"
                f"Tried to add System '{block.name}' into System '{self.name}'.\n"
                f"Please flatten your design or use Python composition inside a single Block.",
                f"System: '{self.name}'",
            )

        if block.name in self._subsystems:
            raise DefinitionError(
                f"Block with name '{block.name}' already exists in system '{self.name}'.",
                f"System: '{self.name}'",
            )
        self._subsystems[block.name] = block
        return self

    def connect(self, src: str, tgt: str) -> "System":
        """
        连接两个端口。
        格式支持: "block_name.port_name"
        """
        src_blk, src_port = self._parse_port_path(src)
        tgt_blk, tgt_port = self._parse_port_path(tgt)

        # 校验块是否存在
        if src_blk not in self._subsystems:
            raise DefinitionError(
                f"Source block '{src_blk}' not found.", f"System: '{self.name}'"
            )
        if tgt_blk not in self._subsystems:
            raise DefinitionError(
                f"Target block '{tgt_blk}' not found.", f"System: '{self.name}'"
            )

        # 校验端口是否存在
        # 注意: 这里的校验是基于定义的，实际形状校验可能推迟到编译期
        if src_port not in self._subsystems[src_blk].outputs:
            raise PortError(
                f"Output port '{src_port}' not found in block '{src_blk}'.",
                f"System: '{self.name}'",
            )
        if tgt_port not in self._subsystems[tgt_blk].inputs:
            raise PortError(
                f"Input port '{tgt_port}' not found in block '{tgt_blk}'.",
                f"System: '{self.name}'",
            )
        self._connections.append(
            Connection(
                src_block=src_blk,
                src_port=src_port,
                tgt_block=tgt_blk,
                tgt_port=tgt_port,
            )
        )

        return self

    def expose_input(
        self,
        internal_block_name: str,
        internal_port_name: str,
        alias: str | None = None,
    ) -> "System":
        """
        将子模块的输入端口暴露为 System 的输入端口。
        """
        if internal_block_name not in self._subsystems:
            raise DefinitionError(
                f"Block '{internal_block_name}' not found.", f"System: '{self.name}'"
            )

        target_blk = self._subsystems[internal_block_name]
        if internal_port_name not in target_blk.inputs:
            raise PortError(
                f"Input '{internal_port_name}' not found in '{internal_block_name}'.",
                f"System: '{self.name}'",
            )

        spec = target_blk.inputs[internal_port_name]
        sys_port_name = (
            alias if alias else f"{internal_block_name}_{internal_port_name}"
        )

        # 在 System 层面注册端口
        self._inputs[sys_port_name] = spec
        self._input_map[sys_port_name] = (internal_block_name, internal_port_name)

        return self

    def expose_output(
        self,
        internal_block_name: str,
        internal_port_name: str,
        alias: str | None = None,
    ) -> "System":
        """
        将子模块的输出端口暴露为 System 的输出端口。
        """
        if internal_block_name not in self._subsystems:
            raise DefinitionError(
                f"Block '{internal_block_name}' not found.", f"System: '{self.name}'"
            )

        target_blk = self._subsystems[internal_block_name]
        if internal_port_name not in target_blk.outputs:
            raise PortError(
                f"Output '{internal_port_name}' not found in '{internal_block_name}'.",
                f"System: '{self.name}'",
            )

        spec = target_blk.outputs[internal_port_name]
        sys_port_name = (
            alias if alias else f"{internal_block_name}_{internal_port_name}"
        )

        # 在 System 层面注册端口
        self._outputs[sys_port_name] = spec
        self._output_map[sys_port_name] = (internal_block_name, internal_port_name)

        return self
