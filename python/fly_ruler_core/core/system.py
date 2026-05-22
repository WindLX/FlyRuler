from typing import Any, Generic, Type, TypeVar, cast

from .._core import PyTopology, SystemId
from .backend import MathBackend
from .base import FlyRulerObject
from .block import Block, ConfiglessBlock
from .interface import BlockConfig, SystemProxySpec
from .port import Port, PortConnection, SystemProxyPort
from .types import Symbol

TBlock = TypeVar("TBlock", bound=Block[Any, Any])


class SystemInterface:
    """User-facing semantic aliases for compiled model variables."""

    def __init__(self) -> None:
        self._aliases: dict[str, list[Port[Any]]] = {}

    def alias(self, name: str, port: Port[Any], *ports: Port[Any]) -> None:
        if not name:
            raise ValueError("Interface alias name cannot be empty.")
        self._aliases.setdefault(name, []).extend((port, *ports))

    @property
    def aliases(self) -> dict[str, list[Port[Any]]]:
        return self._aliases


class System(FlyRulerObject[SystemId], Generic[Symbol]):
    """
    层级容器基类。
    """

    def __init__(
        self,
        backend: Type[MathBackend[Symbol]],
        name: str,
        parent: "System[Symbol] | None" = None,
    ):
        if parent is None:
            topology = PyTopology()
            sys_id = topology.root
        else:
            topology = parent.topology
            sys_id = topology.add_subsystem(parent.id, name)

        super().__init__(topology, sys_id)

        # Rust Metadata
        self._name = name

        # Python Metadata
        self._backend = backend

        # Hierarchy
        self._subsystems: dict[str, "System[Symbol]"] = {}
        self._blocks: dict[str, Block[Any, Symbol]] = {}
        self._connections: list[tuple[Port[Any], Port[Any]]] = []
        self._exposed_input_ports: dict[str, SystemProxyPort] = {}
        self._exposed_output_ports: dict[str, SystemProxyPort] = {}
        self._interface = SystemInterface() if parent is None else parent.interface

    # --- Properties ---
    @property
    def name(self) -> str:
        return self._name

    @property
    def backend(self) -> Type[MathBackend[Symbol]]:
        return self._backend

    @property
    def blocks(self) -> dict[str, Block[Any, Symbol]]:
        """只读访问 Block 字典"""
        return self._blocks

    @property
    def subsystems(self) -> dict[str, "System[Symbol]"]:
        """只读访问子系统字典"""
        return self._subsystems

    @property
    def connections(self) -> list[tuple[Port[Any], Port[Any]]]:
        """只读访问连接列表"""
        return self._connections

    @property
    def exposed_input_ports(self) -> dict[str, SystemProxyPort]:
        """只读访问暴露的输入端口字典"""
        return self._exposed_input_ports

    @property
    def exposed_output_ports(self) -> dict[str, SystemProxyPort]:
        """只读访问暴露的输出端口字典"""
        return self._exposed_output_ports

    @property
    def interface(self) -> SystemInterface:
        return self._interface

    # --- Hierarchy Building ---

    def _bind_child_attr(
        self,
        name: str,
        child: "System[Symbol] | Block[Any, Symbol] | SystemProxyPort",
    ) -> None:
        if not hasattr(self, name):
            setattr(self, name, child)

    def add_subsystem(self, name: str) -> "System[Symbol]":
        sub = System(backend=self._backend, parent=self, name=name)
        self._subsystems[name] = sub
        self._bind_child_attr(name, sub)
        return sub

    def add_block(
        self,
        block_cls: Type[TBlock],
        name: str,
        config: BlockConfig | None = None,
    ) -> TBlock:
        if issubclass(block_cls, ConfiglessBlock):
            blk = cast(
                TBlock,
                block_cls(
                    backend=self._backend,
                    parent=self,
                    name=name,
                ),
            )
        else:
            blk = block_cls(
                backend=self._backend,
                parent=self,
                name=name,
                config=config,
            )
        self._blocks[name] = blk
        self._bind_child_attr(name, blk)
        return blk

    # --- Connection ---

    def connect(self, src: Port[Any], dst: Port[Any]) -> None:
        """连接两个端口: src -> dst"""
        # 所有的校验都在 Rust 侧完成
        self.topology.connect(src.id, dst.id)
        self._connections.append((src, dst))

    def wire(self, *connections: PortConnection) -> None:
        """Connect multiple ``src >> dst`` declarations."""
        for connection in connections:
            self.connect(connection.src, connection.dst)

    # --- Port Exposure (Proxy) ---

    def expose_input(self, name: str, target: Port[Any]) -> None:
        """将内部端口 target 暴露为 System 的 Input"""
        pid = self.topology.expose_input(self.id, name, target.id)
        port = SystemProxyPort(
            self.topology,
            pid,
            spec=SystemProxySpec.from_target_port(target.spec, target.path),
            target_port_id=target.id,
        )
        self._exposed_input_ports[name] = port
        self._bind_child_attr(name, port)

    def expose_output(self, name: str, target: Port[Any]) -> None:
        """将内部端口 target 暴露为 System 的 Output"""
        pid = self.topology.expose_output(self.id, name, target.id)
        port = SystemProxyPort(
            self.topology,
            pid,
            spec=SystemProxySpec.from_target_port(target.spec, target.path),
            target_port_id=target.id,
        )
        self._exposed_output_ports[name] = port
        self._bind_child_attr(name, port)
