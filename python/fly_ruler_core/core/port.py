from dataclasses import dataclass
from typing import Any, Generic, TypeVar

from .._core import PortId, PyTopology
from .base import FlyRulerObject
from .interface import (
    DiscreteStateSpec,
    InputSpec,
    OutputSpec,
    ParamSpec,
    PortSpecBase,
    StateSpec,
    SystemProxySpec,
)

TSpec = TypeVar("TSpec", bound=PortSpecBase)


@dataclass(frozen=True)
class PortConnection:
    """A declarative connection created by ``src >> dst``."""

    src: "Port[Any]"
    dst: "Port[Any]"


class Port(FlyRulerObject[PortId], Generic[TSpec]):
    """端口代理，用于在连接时传递端口引用。

    这是一个轻量级包装器，包含对拓扑的引用和端口ID。
    用于简化 `system.connect(block1.output, block2.input)` 语法。
    """

    def __init__(self, topology: PyTopology, id: PortId, spec: TSpec):
        super().__init__(topology, id)
        self._spec = spec

    @property
    def spec(self) -> TSpec:
        return self._spec

    @property
    def name(self) -> str:
        return self._spec.name

    @property
    def dim(self) -> tuple[int, ...]:
        return self._spec.dim

    @property
    def dtype(self) -> str:
        return self._spec.dtype

    @property
    def description(self) -> str:
        return self._spec.description

    @property
    def unit(self) -> str:
        return self._spec.unit

    def __rshift__(self, dst: "Port[Any]") -> PortConnection:
        return PortConnection(src=self, dst=dst)


class InputPort(Port[InputSpec]):
    """输入端口代理"""

    ...


class OutputPort(Port[OutputSpec]):
    """输出端口代理"""

    ...


class StatePort(Port[StateSpec]):
    """状态端口代理"""

    @property
    def manifold(self) -> str:
        return self._spec.manifold


class DiscreteStatePort(Port[DiscreteStateSpec]):
    """离散状态端口代理"""

    ...


class ParamPort(Port[ParamSpec]):
    """参数端口代理"""

    ...


class SystemProxyPort(Port[SystemProxySpec]):
    """系统代理端口代理"""

    def __init__(
        self,
        topology: PyTopology,
        id: PortId,
        spec: SystemProxySpec,
        target_port_id: PortId,
    ):
        super().__init__(topology, id, spec)
        self._target_port_id = target_port_id

    @property
    def target_port_path(self) -> str:
        return self._spec.target_port_path

    @property
    def target_port_id(self) -> PortId:
        return self._target_port_id
