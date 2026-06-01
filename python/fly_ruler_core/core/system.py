from typing import Any, Callable, Generic, Type, TypeVar, cast

from .._core import PyTopology, SystemId
from ..basic import DType
from .backend import MathBackend
from .base import FlyRulerObject
from .block import Block, ConfiglessBlock
from .interface import (
    BlockConfig,
    BlockDefinition,
    InputSpec,
    OutputSpec,
    SystemInputSpec,
    SystemOutputSpec,
)
from .port import (
    OutputPort,
    Port,
    PortConnection,
    SystemInputPort,
    SystemOutputPort,
)
from .types import Symbol, SymbolGroup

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
        self._input_ports: dict[str, SystemInputPort] = {}
        self._output_ports: dict[str, SystemOutputPort] = {}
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
    def input_ports(self) -> dict[str, SystemInputPort]:
        """只读访问系统输入端口字典"""
        return self._input_ports

    @property
    def output_ports(self) -> dict[str, SystemOutputPort]:
        """只读访问系统输出端口字典"""
        return self._output_ports

    @property
    def interface(self) -> SystemInterface:
        return self._interface

    # --- Hierarchy Building ---

    def _bind_child_attr(
        self,
        name: str,
        child: (
            "System[Symbol] | Block[Any, Symbol] | SystemInputPort | SystemOutputPort"
        ),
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

    def _next_anon_name(self) -> str:
        """Generate a unique anonymous block name."""
        idx = 0
        while f"_anon_{idx}" in self._blocks:
            idx += 1
        return f"_anon_{idx}"

    def add_anonymous_block(
        self,
        inputs: dict[str, OutputPort | SystemInputPort | SystemOutputPort],
        outputs: dict[str, dict[str, Any] | OutputSpec],
        compute: Callable[
            [Symbol, SymbolGroup[Symbol], type[MathBackend[Symbol]]], dict[str, Symbol]
        ],
        name: str | None = None,
    ) -> tuple[tuple[OutputPort, ...], Block[Any, Symbol]]:
        """Add a lightweight anonymous block for common transformations.

        Anonymous blocks are useful for slicing, concatenation, arithmetic,
        and other ad-hoc signal operations without defining a full Block class.

        Args:
            inputs: Mapping of input port names to connected Port objects.
            outputs: Mapping of output port names to either OutputSpec or dicts
                with keys 'dim', 'dtype', 'unit', 'description'.
            compute: A function that takes (t, u, backend) and returns
                a dict mapping output names to their computed Symbol expressions.
            name: Optional name for the block. If None, a unique name will be generated.

        Returns:
            The OutputPort objects for the block's outputs, and the block instance.

        Example:
            >>> anon_outputs, anon = system.add_anonymous_block(
            ...     inputs={"in1": some_block.outputs.out1, "in2": some_input_port},
            ...     outputs={
            ...         "sum": {
            ...             "dim": (1,),
            ...             "dtype": "Float",
            ...             "unit": "m/s",
            ...             "description": "Sum of inputs"
            ...         }
            ...     },
            ...     compute=lambda t, u, bk: {"sum": u.in1 + u.in2},
            ...     name="sum_block",
            ... )
        """
        block_name = name or self._next_anon_name()
        if block_name in self._blocks:
            raise ValueError(
                f"Block name '{block_name}' already exists in system '{self.name}'"
            )

        # Build InputSpec from dimensions or inferred from Port objects
        inputs_def: dict[str, InputSpec] = {}
        for port_name, port in inputs.items():
            inputs_def[port_name] = InputSpec(
                name=port_name,
                dim=port.dim,
                dtype=port.dtype,
                unit=port.unit,
                description=port.description,
            )

        # Build OutputSpec
        outputs_def: dict[str, OutputSpec] = {}
        for port_name, spec in outputs.items():
            if isinstance(spec, OutputSpec):
                outputs_def[port_name] = spec
            else:
                outputs_def[port_name] = OutputSpec(
                    name=port_name,
                    dim=spec.get("dim", ()),
                    dtype=spec.get("dtype", "Float"),
                    unit=spec.get("unit", ""),
                    description=spec.get("description", ""),
                    source="input",
                )

        class _AnonymousBlock(ConfiglessBlock[Symbol]):
            @classmethod
            def define(cls, config: Any) -> BlockDefinition:
                bd = BlockDefinition()
                bd.inputs = inputs_def
                bd.outputs = outputs_def
                return bd

            def compute_input_dep_outputs(
                self,
                t: Symbol,
                x: SymbolGroup[Symbol],
                xd: SymbolGroup[Symbol],
                u: SymbolGroup[Symbol],
                p: SymbolGroup[Symbol],
            ) -> SymbolGroup[Symbol]:
                result = compute(t, u, self._backend)
                return SymbolGroup(result)

        blk = _AnonymousBlock(
            backend=self._backend,
            parent=self,
            name=block_name,
        )
        self._blocks[block_name] = blk
        self._bind_child_attr(block_name, blk)

        self.wire(
            *(port >> blk.inputs[port_name] for port_name, port in inputs.items())
        )
        return tuple(blk.outputs.values()), blk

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

    # --- System Port Creation ---

    def add_input(
        self,
        name: str,
        dim: tuple[int, ...],
        dtype: DType = "Float",
        description: str = "",
        unit: str = "",
    ) -> SystemInputPort:
        """为 System 添加一个输入端口。

        返回的 SystemInputPort 可以作为 connect 的源，
        从而将一个系统输入 fan-out 到多个 Block.Input。
        """
        pid = self.topology.add_input_to_system(
            self.id, name, list(dim), dtype, description, unit
        )
        port = SystemInputPort(
            self.topology,
            pid,
            spec=SystemInputSpec(
                name=name,
                dim=dim,
                dtype=dtype,
                description=description,
                unit=unit,
            ),
        )
        self._input_ports[name] = port
        self._bind_child_attr(name, port)
        return port

    def add_output(
        self,
        name: str,
        dim: tuple[int, ...],
        dtype: DType = "Float",
        description: str = "",
        unit: str = "",
    ) -> SystemOutputPort:
        """为 System 添加一个输出端口。

        使用 system.connect(block_output, system_output) 将块输出连接到此端口。
        """
        pid = self.topology.add_output_to_system(
            self.id, name, list(dim), dtype, description, unit
        )
        port = SystemOutputPort(
            self.topology,
            pid,
            spec=SystemOutputSpec(
                name=name,
                dim=dim,
                dtype=dtype,
                description=description,
                unit=unit,
            ),
        )
        self._output_ports[name] = port
        self._bind_child_attr(name, port)
        return port
