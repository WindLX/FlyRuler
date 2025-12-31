from typing import Any, Optional, Type

from . import _core, PortProxy
from .base import FlyRulerObject
from .block import Block, TConfig


class System(FlyRulerObject):
    """
    层级容器基类。
    """

    def __init__(
        self,
        topology: Optional[_core.PyTopology] = None,
        parent: Optional["System"] = None,
        name: str = "root",
    ):
        if parent is None:
            if topology is None:
                topology = _core.PyTopology()
            sys_id = topology.get_root_id()
        else:
            topology = parent.topology
            sys_id = topology.add_subsystem(parent.id, name)

        self.sys_id = sys_id
        super().__init__(topology, sys_id)

        # 缓存 Python 对象引用，防止 GC，并加速查找
        self._subsystems: dict[str, "System"] = {}
        self._blocks: dict[str, Block] = {}
        self._ports: dict[str, PortProxy] = {}

    # --- Hierarchy Building ---

    def add_subsystem(self, name: str) -> "System":
        sub = System(parent=self, name=name)
        self._subsystems[name] = sub
        return sub

    def add_block(
        self,
        block_cls: Type[Block[TConfig]],
        name: str,
        config: TConfig,
        is_direct_feedthrough: bool = True,
    ) -> Block[TConfig]:
        blk = block_cls(
            parent=self,
            name=name,
            is_direct_feedthrough=is_direct_feedthrough,
            config=config,
        )
        self._blocks[name] = blk
        return blk

    # --- Connection ---

    def connect(self, src: PortProxy, dst: PortProxy):
        # 所有的校验都在 Rust 侧完成
        self.topology.connect(src.id, dst.id)

    # --- Port Exposure (Proxy) ---

    def expose_input(self, name: str, target: PortProxy):
        """将内部端口 target 暴露为 System 的 Input"""
        pid = self.topology.expose_input(self.id, name, target.id)
        self._ports[name] = PortProxy(self.topology, pid)

    def expose_output(self, name: str, target: PortProxy):
        """将内部端口 target 暴露为 System 的 Output"""
        pid = self.topology.expose_output(self.id, name, target.id)
        self._ports[name] = PortProxy(self.topology, pid)

    # --- Property Access (Recursive Lookup) ---

    def __getattr__(self, name: str) -> Any:
        """
        支持 sys.sub_sys, sys.block, sys.exposed_port
        返回类型: System | Block | PortProxy
        """
        # 1. 查子系统
        if name in self._subsystems:
            return self._subsystems[name]

        # 2. 查子 Block
        if name in self._blocks:
            return self._blocks[name]

        # 3. 查暴露的端口 (Proxy)
        if name in self._ports:
            return self._ports[name]

        raise AttributeError(f"System '{self.id}' has no child or port '{name}'")
