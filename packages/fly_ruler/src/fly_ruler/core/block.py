from abc import ABC
from typing import Generic, TypeVar, Type, Any

from .types import Mou
from .backend import MathBackend
from .interface import (
    BlockConfig,
    BlockDefinition,
    PortSpec,
    StateSpec,
    ParamSpec,
)


ConfigType = TypeVar("ConfigType", bound=BlockConfig)


class Block(ABC, Generic[Mou, ConfigType]):
    """
    所有仿真模型的基类。
    """

    Config = BlockConfig

    def __init__(
        self,
        backend: Type[MathBackend[Mou]],
        name: str = "block",
        is_direct_feedthrough: bool = True,
        config: ConfigType = BlockConfig(),
    ):
        super().__init__()
        self._backend = backend
        self._name = name
        self._is_direct_feedthrough = is_direct_feedthrough
        self._config = config
        self._definition = self.define(config)

        # 探针
        self._probes: dict[str, Mou] = {}

    # --- 属性访问器 ---

    @property
    def backend(self) -> Type[MathBackend[Mou]]:
        return self._backend

    @property
    def name(self) -> str:
        return self._name

    @property
    def is_direct_feedthrough(self) -> bool:
        return self._is_direct_feedthrough

    @property
    def config(self) -> ConfigType:
        return self._config

    @property
    def definition(self) -> BlockDefinition:
        return self._definition

    @property
    def inputs(self) -> dict[str, PortSpec]:
        return self._definition.inputs

    @property
    def outputs(self) -> dict[str, PortSpec]:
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

    # --- 探针 ---

    def probe(self, name: str, value: Mou) -> Mou:
        """
        记录探针。
        注意：在 JAX/CasADi 编译模式下，此函数必须在每一帧都被无条件调用。
        不要将其放在 Python 的 if 语句中（除非该 if 是编译期常量）。
        """
        self._probes[name] = value
        return value

    def reset_probes(self):
        """清空探针，通常在每次 compute_outputs 调用前由编译器生成的代码调用"""
        self._probes.clear()

    def get_probes(self) -> dict[str, Mou]:
        return self._probes

    # --- 用户需实现的方法 ---

    @classmethod
    def define(cls, config: ConfigType) -> BlockDefinition:
        return BlockDefinition()

    def initialize(
        self,
        p: dict[str, Mou],
    ) -> dict[str, dict[str, Mou]]:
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
        return {"x": {}, "xd": {}}

    def compute_outputs(
        self,
        t: Mou,
        x: dict[str, Mou],
        xd: dict[str, Mou],
        u: dict[str, Mou],
        p: dict[str, Mou],
    ) -> dict[str, Mou]:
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
        return {}

    def compute_derivatives(
        self,
        t: Mou,
        x: dict[str, Mou],
        xd: dict[str, Mou],
        u: dict[str, Mou],
        p: dict[str, Mou],
    ) -> dict[str, Mou]:
        """
        计算状态微分方程: x_dot = f(t, x, xd, u, p)

        Returns:
            状态导数字典 (key 对应 declare_state 的 name, 值必须是 x 的导数)
        """
        return {}

    def compute_next_step(
        self,
        t: Mou,
        x: dict[str, Mou],
        xd: dict[str, Mou],
        u: dict[str, Mou],
        p: dict[str, Mou],
    ) -> dict[str, Mou]:
        """
        计算离散状态的下一步值: xd[k+1] = g(t, x, xd, u, p)

        Returns:
            离散状态的下一个值字典 (key 对应 declare_discrete_state 的 name)
        """
        return {}


class ConfiglessBlock(Generic[Mou], Block[Mou, BlockConfig]):
    """
    无配置参数的基类。
    """

    Config = BlockConfig

    def __init__(
        self,
        backend: Type[MathBackend[Mou]],
        name: str = "block",
        is_direct_feedthrough: bool = True,
    ):
        super().__init__(
            backend,
            name,
            is_direct_feedthrough=is_direct_feedthrough,
            config=self.Config(),
        )
