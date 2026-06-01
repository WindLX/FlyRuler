"""
TopologyMaterializer — 从 SystemIR 直接构建 PyTopology
======================================================

将 ``SystemIR`` 转换为 ``PyTopology`` + ``BlockIR`` 映射。
直接调用 PyTopology 的 Rust FFI 方法创建拓扑实体。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ..._core import BlockId, PortId, PyTopology
from ..analysis import block_interface_from_ir, signal_refs
from ..ir.expr import Expr, Signal
from ..ir.metadata import BlockInterface
from ..ir.model import BlockIR, ConnectionIR, SystemIR
from .expr_blocks import auto_expr_block, block_local_name, needs_expr_block


@dataclass
class TopologyBundle:
    """TopologyMaterializer 的输出——编译所需的一切底层拓扑资源。"""

    topology: PyTopology
    block_map: dict[BlockId, BlockIR] = field(default_factory=dict)
    block_interfaces: dict[BlockId, BlockInterface] = field(default_factory=dict)
    signal_to_port: dict[int, PortId] = field(default_factory=dict)
    port_to_signal: dict[PortId, Signal] = field(default_factory=dict)
    port_metadata: dict[str, Signal] = field(default_factory=dict)
    param_defaults: dict[str, Any] = field(default_factory=dict)


class TopologyMaterializer:
    """将 SystemIR 直接编译为 PyTopology + BlockIR 映射。"""

    def __init__(self, system_ir: SystemIR):
        self._ir = system_ir

        self._topology = PyTopology()
        self._root_id = self._topology.root

        self._signal_to_port: dict[int, PortId] = {}
        self._port_to_signal: dict[PortId, Signal] = {}
        self._block_map: dict[BlockId, BlockIR] = {}
        self._block_interfaces: dict[BlockId, BlockInterface] = {}
        self._port_metadata: dict[str, Signal] = {}
        self._param_defaults: dict[str, Any] = {}

    def materialize(self) -> TopologyBundle:
        self._create_system_inputs()
        lowered_connections = self._lower_system_outputs()
        self._materialize_blocks()
        self._create_connections(lowered_connections)
        self._create_system_outputs()
        self._collect_param_defaults()
        return TopologyBundle(
            topology=self._topology,
            block_map=self._block_map,
            block_interfaces=self._block_interfaces,
            signal_to_port=self._signal_to_port,
            port_to_signal=self._port_to_signal,
            port_metadata=self._port_metadata,
            param_defaults=self._param_defaults,
        )

    # -- 1. 系统输入 -----------------

    def _create_system_inputs(self) -> None:
        for sig in self._ir.inputs.values():
            pid = self._topology.add_input_to_system(
                self._root_id,
                sig.name,
                list(sig.dim),
                sig.dtype,
                sig.description,
                sig.unit,
            )
            self._signal_to_port[id(sig)] = pid
            self._port_to_signal[pid] = sig
            self._port_metadata[sig.path] = sig

    # -- 2. 表达式 lowering -----------

    def _lower_system_outputs(self) -> list[ConnectionIR]:
        extra: list[ConnectionIR] = []
        for out_name, out_sig in list(self._ir.outputs.items()):
            if needs_expr_block(out_sig):
                comp = auto_expr_block(f"_expr_{out_name}", out_sig)
                self._ir.blocks[comp.path] = comp
                for idx, ref in enumerate(
                    sorted(signal_refs(out_sig), key=lambda s: s.path or s.name)
                ):
                    extra.append(ConnectionIR(src=ref, dst=comp.inputs[f"in{idx}"]))
                out_sig.expr = Expr("identity", (comp.outputs["out"],))
        return extra

    # -- 3. 组件 → PyTopology --------

    def _materialize_blocks(self) -> None:
        for comp in self._ir.blocks.values():
            block_id = self._topology.add_block(
                self._root_id, block_local_name(comp.path)
            )
            interface = block_interface_from_ir(comp)

            self._block_map[block_id] = comp
            self._block_interfaces[block_id] = interface
            self._register_ports(comp, interface, block_id)

    def _register_ports(
        self,
        comp: BlockIR,
        interface: BlockInterface,
        block_id: BlockId,
    ) -> None:
        for name, sig in comp.inputs.items():
            pid = self._topology.add_input(
                block_id, name, list(sig.dim), sig.dtype, sig.description, sig.unit
            )
            self._map_port(sig, pid)

        for name, sig in comp.outputs.items():
            src = interface.outputs[name].source
            is_input_dep = src == "input"
            pid = self._topology.add_output(
                block_id,
                name,
                list(sig.dim),
                sig.dtype,
                sig.description,
                sig.unit,
                is_input_dep,
            )
            self._map_port(sig, pid)

        for name, sig in comp.states.items():
            pid = self._topology.add_state(
                block_id,
                name,
                list(sig.dim),
                sig.manifold,
                sig.dtype,
                sig.description,
                sig.unit,
            )
            self._map_port(sig, pid)

        for name, sig in comp.discrete_states.items():
            pid = self._topology.add_discrete_state(
                block_id, name, list(sig.dim), sig.dtype, sig.description, sig.unit
            )
            self._map_port(sig, pid)

        for name, sig in comp.params.items():
            pid = self._topology.add_param(
                block_id, name, list(sig.dim), sig.dtype, sig.description, sig.unit
            )
            self._map_port(sig, pid)

    def _map_port(self, sig: Signal, pid: PortId) -> None:
        self._signal_to_port[id(sig)] = pid
        self._port_to_signal[pid] = sig
        self._port_metadata[sig.path] = sig

    # -- 4. 连接 ----------------------

    def _create_connections(self, extra: list[ConnectionIR]) -> None:
        for conn in list(self._ir.connections) + extra:
            self._topology.connect(
                self._signal_to_port[id(conn.src)], self._signal_to_port[id(conn.dst)]
            )

    # -- 5. 系统输出 ------------------

    def _create_system_outputs(self) -> None:
        for name, sig in self._ir.outputs.items():
            out_pid = self._topology.add_output_to_system(
                self._root_id, name, list(sig.dim), sig.dtype, sig.description, sig.unit
            )
            refs = list(signal_refs(sig))
            if len(refs) != 1:
                raise ValueError(
                    f"System output '{name}' must lower to one source signal."
                )
            self._topology.connect(self._signal_to_port[id(refs[0])], out_pid)

    # -- 6. 参数默认值 ----------------

    def _collect_param_defaults(self) -> None:
        for comp in self._ir.blocks.values():
            for sig in comp.params.values():
                if sig.default is not None:
                    self._param_defaults[sig.path] = sig.default
