from typing import Any, Generic, Type, TypeVar

from .._core import PyTopology, SystemId
from .backend import MathBackend
from .base import FlyRulerObject
from .block import Block, ConfiglessBlock
from .interface import BlockConfig, SystemProxySpec
from .port import Port, SystemProxyPort
from .types import Symbol

TBlock = TypeVar("TBlock", bound=Block[Any, Any])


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

    # --- Hierarchy Building ---

    def add_subsystem(self, name: str) -> "System[Symbol]":
        sub = System(backend=self._backend, parent=self, name=name)
        self._subsystems[name] = sub
        return sub

    def add_block(
        self,
        block_cls: Type[TBlock],
        name: str,
        config: BlockConfig | None = None,
    ) -> TBlock:
        if issubclass(block_cls, ConfiglessBlock):
            blk = block_cls(
                backend=self._backend,
                parent=self,
                name=name,
            )
        else:
            blk = block_cls(
                backend=self._backend,
                parent=self,
                name=name,
                config=config,
            )
        self._blocks[name] = blk
        return blk

    # --- Connection ---

    def connect(self, src: Port[Any], dst: Port[Any]) -> None:
        """连接两个端口: src -> dst"""
        # 所有的校验都在 Rust 侧完成
        self.topology.connect(src.id, dst.id)
        self._connections.append((src, dst))

    # --- Port Exposure (Proxy) ---

    def expose_input(self, name: str, target: Port[Any]) -> None:
        """将内部端口 target 暴露为 System 的 Input"""
        pid = self.topology.expose_input(self.id, name, target.id)
        self._exposed_input_ports[name] = SystemProxyPort(
            self.topology,
            pid,
            spec=SystemProxySpec.from_target_port(target.spec, target.path),
            target_port_id=target.id,
        )

    def expose_output(self, name: str, target: Port[Any]) -> None:
        """将内部端口 target 暴露为 System 的 Output"""
        pid = self.topology.expose_output(self.id, name, target.id)
        self._exposed_output_ports[name] = SystemProxyPort(
            self.topology,
            pid,
            spec=SystemProxySpec.from_target_port(target.spec, target.path),
            target_port_id=target.id,
        )

    # --- Property Access (Recursive Lookup) ---

    def __getattr__(
        self, name: str
    ) -> "System[Symbol] | Block[Any, Symbol] | SystemProxyPort | Any":
        """
        支持 sys.sub_sys, sys.block, sys.exposed_port
        返回类型: System | Block | Port
        """

        # 1. 查子系统
        if name in self._subsystems:
            return self._subsystems[name]

        # 2. 查子 Block
        if name in self._blocks:
            return self._blocks[name]

        # 3. 查暴露的端口 (Proxy)
        if name in self._exposed_input_ports:
            return self._exposed_input_ports[name]

        if name in self._exposed_output_ports:
            return self._exposed_output_ports[name]

        # 回退到标准 Python 属性查找行为
        return object.__getattribute__(self, name)
