from __future__ import annotations

from abc import ABC
from typing import TYPE_CHECKING, Any, Generic, Type, TypeVar

from .._core import BlockId, PortId
from .backend import MathBackend
from .base import FlyRulerObject
from .interface import (
    BlockConfig,
    BlockDefinition,
    DiscreteStateSpec,
    InputSpec,
    OutputSpec,
    ParamSpec,
    StateSpec,
)
from .port import DiscreteStatePort, InputPort, OutputPort, ParamPort, StatePort
from .types import Symbol, SymbolGroup

if TYPE_CHECKING:
    from .system import System

TConfig = TypeVar("TConfig", bound=BlockConfig)


class Block(FlyRulerObject[BlockId], ABC, Generic[TConfig, Symbol]):
    """
    所有仿真模型的基类。
    """

    Config: Type[BlockConfig] = BlockConfig

    def __init__(
        self,
        backend: Type[MathBackend[Symbol]],
        name: str,
        parent: System[Symbol],
        config: TConfig | None = None,
    ):
        config_val: TConfig = config if config is not None else self.Config()  # type: ignore[assignment]

        block_id = parent.topology.add_block(parent.id, name)
        super().__init__(parent.topology, block_id)

        # Rust Metadata
        self._name = name

        # Python Metadata
        self._backend = backend
        self._config: TConfig = config_val

        # Ports
        self._inputs: dict[str, InputPort] = {}
        self._outputs: dict[str, OutputPort] = {}
        self._states: dict[str, StatePort] = {}
        self._discrete_states: dict[str, DiscreteStatePort] = {}
        self._params: dict[str, ParamPort] = {}
        # Probes
        self._probes: dict[str, Symbol] = {}

        self._definition = self.define(config_val)
        self._apply_definition()

    # --- 属性访问器 ---
    @property
    def doc(self) -> str:
        doc_str = f"Block: {self.name}\n"
        doc_str += self.definition.doc
        return doc_str

    @property
    def name(self) -> str:
        return self._name

    @property
    def backend(self) -> Type[MathBackend[Symbol]]:
        return self._backend

    @property
    def config(self) -> TConfig:
        return self._config

    @property
    def definition(self) -> BlockDefinition:
        return self._definition

    @property
    def inputs(self) -> dict[str, InputPort]:
        """只读访问输入端口字典"""
        return self._inputs

    @property
    def outputs(self) -> dict[str, OutputPort]:
        """只读访问输出端口字典"""
        return self._outputs

    @property
    def states(self) -> dict[str, StatePort]:
        """只读访问连续状态端口字典"""
        return self._states

    @property
    def discrete_states(self) -> dict[str, DiscreteStatePort]:
        """只读访问离散状态端口字典"""
        return self._discrete_states

    @property
    def params(self) -> dict[str, ParamPort]:
        """只读访问参数端口字典"""
        return self._params

    @property
    def probes(self) -> dict[str, Symbol]:
        """只读访问探针字典"""
        return self._probes

    # --- Definition ---

    def _add_input(self, port_name: str, port_id: PortId, spec: InputSpec) -> InputPort:
        port_proxy = InputPort(self.topology, port_id, spec)
        self._inputs[port_name] = port_proxy
        return port_proxy

    def _add_output(
        self, port_name: str, port_id: PortId, spec: OutputSpec
    ) -> OutputPort:
        port_proxy = OutputPort(self.topology, port_id, spec)
        self._outputs[port_name] = port_proxy
        return port_proxy

    def _add_state(self, port_name: str, port_id: PortId, spec: StateSpec) -> StatePort:
        port_proxy = StatePort(self.topology, port_id, spec)
        self._states[port_name] = port_proxy
        return port_proxy

    def _add_discrete_state(
        self, port_name: str, port_id: PortId, spec: DiscreteStateSpec
    ) -> DiscreteStatePort:
        port_proxy = DiscreteStatePort(self.topology, port_id, spec)
        self._discrete_states[port_name] = port_proxy
        return port_proxy

    def _add_param(self, port_name: str, port_id: PortId, spec: ParamSpec) -> ParamPort:
        port_proxy = ParamPort(self.topology, port_id, spec)
        self._params[port_name] = port_proxy
        return port_proxy

    def _apply_definition(self) -> None:
        for input_spec in self.definition.inputs.values():
            pid = self.topology.add_input(
                self.id,
                input_spec.name,
                [*input_spec.dim],
                input_spec.dtype,
                input_spec.description,
                input_spec.unit,
            )
            self._add_input(input_spec.name, pid, input_spec)

        for output_spec in self.definition.outputs.values():
            is_input_dep = output_spec.source == "input"
            pid = self.topology.add_output(
                self.id,
                output_spec.name,
                [*output_spec.dim],
                output_spec.dtype,
                output_spec.description,
                output_spec.unit,
                is_input_dep,
            )
            self._add_output(output_spec.name, pid, output_spec)

        for state_spec in self.definition.states.values():
            pid = self.topology.add_state(
                self.id,
                state_spec.name,
                [*state_spec.dim],
                state_spec.manifold,
                state_spec.dtype,
                state_spec.description,
                state_spec.unit,
            )
            self._add_state(state_spec.name, pid, state_spec)

        for discrete_state_spec in self.definition.discrete_states.values():
            pid = self.topology.add_discrete_state(
                self.id,
                discrete_state_spec.name,
                [*discrete_state_spec.dim],
                discrete_state_spec.dtype,
                discrete_state_spec.description,
                discrete_state_spec.unit,
            )
            self._add_discrete_state(discrete_state_spec.name, pid, discrete_state_spec)

        for param_spec in self.definition.params.values():
            pid = self.topology.add_param(
                self.id,
                param_spec.name,
                [*param_spec.dim],
                param_spec.dtype,
                param_spec.description,
                param_spec.unit,
            )
            self._add_param(param_spec.name, pid, param_spec)

    def __getattr__(
        self, name: str
    ) -> InputPort | OutputPort | StatePort | DiscreteStatePort | ParamPort | Any:
        if name in self._inputs:
            return self._inputs[name]
        if name in self._outputs:
            return self._outputs[name]
        if name in self._states:
            return self._states[name]
        if name in self._discrete_states:
            return self._discrete_states[name]
        if name in self._params:
            return self._params[name]
        # 回退到标准 Python 属性查找行为
        return object.__getattribute__(self, name)

    # --- 探针 ---
    def probe(self, name: str, value: Symbol) -> Symbol:
        """
        记录探针。
        注意：在 JAX/CasADi 编译模式下，此函数必须在每一帧都被无条件调用。
        不要将其放在 Python 的 if 语句中（除非该 if 是编译期常量）。
        """
        self._probes[name] = value
        return value

    def reset_probes(self) -> None:
        """清空探针，通常在每次执行阶段由编译器生成的代码调用"""
        self._probes.clear()

    # --- 用户需实现的方法 ---

    @classmethod
    def define(cls, config: TConfig) -> BlockDefinition:
        return BlockDefinition()

    def compute_state_dep_outputs(
        self,
        t: Symbol,
        x: SymbolGroup[Symbol],
        xd: SymbolGroup[Symbol],
        p: SymbolGroup[Symbol],
    ) -> SymbolGroup[Symbol]:
        """
        计算 state-dependent 输出: y_state = h_state(t, x, xd, p)

        用于输出 `source="state"` 且非自动透传的情况。
        以 `_out` 结尾且对应 state 同名的输出会自动恢复，无需在此实现。

        Args:
            t: 当前时间
            x: 状态字典
            xd: 离散状态字典
            p: 参数字典

        Returns:
            state-dependent 输出字典
        """
        return SymbolGroup()

    def compute_input_dep_outputs(
        self,
        t: Symbol,
        x: SymbolGroup[Symbol],
        xd: SymbolGroup[Symbol],
        u: SymbolGroup[Symbol],
        p: SymbolGroup[Symbol],
    ) -> SymbolGroup[Symbol]:
        """
        计算 input-dependent 输出: y_input = h_input(t, x, xd, u, p)

        用于输出 `source="input"` 的情况。这些输出依赖当前输入，
        必须在 signal_bus 初始化后、按拓扑顺序计算。

        Args:
            t: 当前时间
            x: 状态字典
            xd: 离散状态字典
            u: 输入字典
            p: 参数字典

        Returns:
            input-dependent 输出字典
        """
        return SymbolGroup()

    def compute_derivatives(
        self,
        t: Symbol,
        x: SymbolGroup[Symbol],
        xd: SymbolGroup[Symbol],
        u: SymbolGroup[Symbol],
        p: SymbolGroup[Symbol],
    ) -> SymbolGroup[Symbol]:
        """
        计算状态微分方程: x_dot = f(t, x, xd, u, p)

        Returns:
            状态导数字典 (key 对应 declare_state 的 name, 值必须是 x 的导数)
        """
        return SymbolGroup()

    def compute_next_step(
        self,
        t: Symbol,
        x: SymbolGroup[Symbol],
        xd: SymbolGroup[Symbol],
        u: SymbolGroup[Symbol],
        p: SymbolGroup[Symbol],
    ) -> SymbolGroup[Symbol]:
        """
        计算离散状态的下一步值: xd[k+1] = g(t, x, xd, u, p)

        Returns:
            离散状态的下一个值字典 (key 对应 declare_discrete_state 的 name)
        """
        return SymbolGroup()

    def constrain_continuous_states(
        self,
        t: Symbol,
        x: SymbolGroup[Symbol],
        xd: SymbolGroup[Symbol],
        u: SymbolGroup[Symbol],
        p: SymbolGroup[Symbol],
    ) -> SymbolGroup[Symbol]:
        """
        积分后状态约束钩子。

        在积分器完成积分后调用，用于对连续状态施加边界约束，
        例如积分器饱和 (anti-windup)。

        返回约束后的状态 SymbolGroup，key 对应 declare_state 的 name。
        未被约束的状态将保持原值。

        默认实现透传原始状态（无约束）。
        """
        return x


class ConfiglessBlock(Block[BlockConfig, Symbol], ABC, Generic[Symbol]):
    """
    无配置参数的基类。
    """

    Config = BlockConfig

    def __init__(
        self,
        backend: Type[MathBackend[Symbol]],
        parent: System[Symbol],
        name: str,
        config: BlockConfig | None = None,
    ):
        super().__init__(
            backend=backend,
            name=name,
            parent=parent,
            config=config if config is not None else self.Config(),
        )
