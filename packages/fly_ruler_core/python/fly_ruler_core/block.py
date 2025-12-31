from __future__ import annotations

from abc import ABC
from typing import TYPE_CHECKING, Generic, Type, TypeVar

import numpy as np

from . import _core, PortProxy, SignalGroup, PySymbol
from .base import FlyRulerObject
from .interface import (
    BlockConfig,
    BlockDefinition,
    InputSpec,
    OutputSpec,
    ParamSpec,
    StateSpec,
)

if TYPE_CHECKING:
    from .system import System

TConfig = TypeVar("TConfig", bound=BlockConfig)


class Block(FlyRulerObject, ABC, Generic[TConfig]):
    """
    所有仿真模型的基类。
    """

    Config: Type[BlockConfig] = BlockConfig

    def __init__(
        self,
        name: str,
        parent: System,
        is_direct_feedthrough: bool = True,
        config: TConfig | None = None,
    ):
        config_val: TConfig = config if config is not None else self.Config()  # type: ignore

        type_name = type(self).__name__
        self._block_id = parent.topology.add_block(
            parent.id, type_name, name, is_direct_feedthrough=is_direct_feedthrough
        )
        super().__init__(parent.topology, self.block_id)

        self._name = name
        self._is_direct_feedthrough = is_direct_feedthrough
        self._config: TConfig = config_val

        self._ports: dict[str, PortProxy] = {}

        self._definition = self.define(config_val)
        self._apply_definition()

    # --- 属性访问器 ---

    @property
    def name(self) -> str:
        return self._name

    @property
    def block_id(self) -> _core.BlockId:
        return self._block_id

    @property
    def is_direct_feedthrough(self) -> bool:
        return self._is_direct_feedthrough

    @property
    def config(self) -> TConfig:
        return self._config

    @property
    def definition(self) -> BlockDefinition:
        return self._definition

    @property
    def inputs(self) -> dict[str, InputSpec]:
        return self._definition.inputs

    @property
    def outputs(self) -> dict[str, OutputSpec]:
        return self._definition.outputs

    @property
    def states(self) -> dict[str, StateSpec]:
        return self._definition.states

    @property
    def discrete_states(self) -> dict[str, StateSpec]:
        return self._definition.discrete_states

    @property
    def params(self) -> dict[str, ParamSpec]:
        return self._definition.params

    def _add_port_proxy(self, port_name: str, port_id: _core.PortId) -> PortProxy:
        port_proxy = PortProxy(self.topology, port_id)
        self._ports[port_name] = port_proxy
        return port_proxy

    def _apply_definition(self):
        for input_spec in self.inputs.values():
            pid = self.topology.add_input_port(
                self.block_id,
                input_spec.name,
                [*input_spec.dim],
                input_spec.optional,
                input_spec.dtype,
                input_spec.description,
                input_spec.unit,
            )
            self._add_port_proxy(input_spec.name, pid)

        for output_spec in self.outputs.values():
            pid = self.topology.add_output_port(
                self.block_id,
                output_spec.name,
                [*output_spec.dim],
                output_spec.dtype,
                output_spec.description,
                output_spec.unit,
            )
            self._add_port_proxy(output_spec.name, pid)

        for state_spec in self.states.values():
            pid = self.topology.add_state_port(
                self.block_id,
                state_spec.name,
                [*state_spec.dim],
                state_spec.manifold,
                state_spec.dtype,
                state_spec.description,
                state_spec.unit,
            )
            self._add_port_proxy(state_spec.name, pid)

        for discrete_state_spec in self.discrete_states.values():
            pid = self.topology.add_discrete_state_port(
                self.block_id,
                discrete_state_spec.name,
                [*discrete_state_spec.dim],
                discrete_state_spec.manifold,
                discrete_state_spec.dtype,
                discrete_state_spec.description,
                discrete_state_spec.unit,
            )
            self._add_port_proxy(discrete_state_spec.name, pid)

        for param_spec in self.params.values():
            default = param_spec.default
            if isinstance(default, float):
                default = [default]
            elif isinstance(default, np.ndarray):
                default = default.flatten().tolist()
            else:
                raise ValueError(
                    f"Parameter '{param_spec.name}' has invalid default value "
                    f"type: {type(default)}"
                )
            pid = self.topology.add_param_port(
                self.block_id,
                param_spec.name,
                [*param_spec.dim],
                default,
                param_spec.dtype,
                param_spec.description,
                param_spec.unit,
            )
            self._add_port_proxy(param_spec.name, pid)

    def __getattr__(self, name: str) -> PortProxy:
        if name in self._ports:
            return self._ports[name]
        raise AttributeError(f"Block '{self.id}' has no port '{name}'")

    # --- 探针 ---

    # --- 用户需实现的方法 ---

    @classmethod
    def define(cls, config: TConfig) -> BlockDefinition:
        return BlockDefinition()

    def initialize(
        self,
        p: SignalGroup,
    ) -> dict[str, SignalGroup]:
        """
        初始化状态和离散状态的初始值。

        Args:
            p: 参数字典 (key 对应 declare_param 的 name)

        Returns:
            包含初始状态和离散状态的字典:
            {
                "x": {state_name: initial_value, ...},
                "xd": {discrete_state_name: initial_value, ...}
            }
        """
        return {"x": SignalGroup({}), "xd": SignalGroup({})}

    def compute_outputs(
        self,
        t: PySymbol,
        x: SignalGroup,
        xd: SignalGroup,
        u: SignalGroup,
        p: SignalGroup,
    ) -> SignalGroup:
        """
        计算代数输出方程: y = h(t, x, xd, u, p)

        Args:
            backend: 数学后端类 (CasadiBackend 或 JaxBackend)
            t: 当前时间
            x: 状态字典 (key 对应 declare_state 的 name)
            xd: 离散状态字典 (key 对应 declare_discrete_state 的 name)
            u: 输入字典 (key 对应 declare_input 的 name)
            p: 参数字典 (key 对应 declare_param 的 name)

        Returns:
            输出字典 (key 对应 declare_output 的 name)
        """
        return SignalGroup({})

    def compute_derivatives(
        self,
        t: PySymbol,
        x: SignalGroup,
        xd: SignalGroup,
        u: SignalGroup,
        p: SignalGroup,
    ) -> SignalGroup:
        """
        计算状态微分方程: x_dot = f(t, x, xd, u, p)

        Returns:
            状态导数字典 (key 对应 declare_state 的 name, 值必须是 x 的导数)
        """
        return SignalGroup({})

    def compute_next_step(
        self,
        t: PySymbol,
        x: SignalGroup,
        xd: SignalGroup,
        u: SignalGroup,
        p: SignalGroup,
    ) -> SignalGroup:
        """
        计算离散状态的下一步值: xd[k+1] = g(t, x, xd, u, p)

        Returns:
            离散状态的下一个值字典 (key 对应 declare_discrete_state 的 name)
        """
        return SignalGroup({})


class ConfiglessBlock(Block[BlockConfig]):
    """
    无配置参数的基类。
    """

    Config = BlockConfig

    def __init__(
        self,
        parent: System,
        name: str,
        is_direct_feedthrough: bool = True,
    ):
        super().__init__(
            name,
            parent=parent,
            is_direct_feedthrough=is_direct_feedthrough,
            config=self.Config(),
        )
