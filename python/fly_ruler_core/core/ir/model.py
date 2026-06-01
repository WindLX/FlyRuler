"""
系统与组件 IR 数据结构
======================

定义了编译期中间表示（Intermediate Representation）的全部纯数据对象。

这些类型**不包含计算逻辑**——它们只是数据容器，
描述系统的拓扑、组件、信号和连接关系。

编译流程
--------
1. 用户通过 ``@fr.block`` + ``@fr.system`` 构建 ``SystemIR``
2. ``Compiler.compile(system_ir)`` 使用 ``TopologyMaterializer`` 将 IR
   转换为 ``PyTopology``（Rust 侧拓扑结构）
3. Rust 分析管线（routing/schedule/layout）处理 PyTopology
4. 生成的执行闭包直接求值 ``BlockIR`` 的表达式语义

类型层次
--------
``SystemIR`` 是顶层容器，包含：
- ``inputs`` / ``outputs`` — 系统级的根输入/输出端口
- ``blocks`` — 以路径为键的 ``BlockIR`` 字典
- ``connections`` — 信号间的 ``ConnectionIR`` 列表
- ``resources`` — 外部资源（插值器等）的 ``ResourceIR`` 字典

每个 ``BlockIR`` 包含：
- 端口：inputs / outputs / states / discrete_states / params
- 语义：dynamics / next_step / constraints / effects
- 元数据：type_id / key / path / config
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping, Type

from ..runtime.backend import MathBackend
from .expr import ResourceIR, Signal
from .metadata import BaseConfig

# ---------------------------------------------------------------------------
# IOIR — 组件函数的返回值
# ---------------------------------------------------------------------------


@dataclass
class IOIR:
    """
    组件函数的返回值容器。

    用户在 ``@fr.block`` 函数体内调用 ``return fr.io(...)``，
    其中 ``fr.io`` 将不同类型的关键字参数分发到对应字段。

    Attributes
    ----------
    outputs : dict[str, Signal]
        命名的输出 Signal（如 ``y=fr.output(x, dim=(1,))``）。
    dynamics : dict[Signal, Signal]
        连续动力学映射 ``{state: rhs_expr}``，由 ``fr.dynamics(...)`` 填充。
    next_step : dict[Signal, Signal]
        离散状态更新映射 ``{dstate: rhs_expr}``，由 ``fr.next_step(...)`` 填充。
    constraints : dict[Signal, Signal]
        状态约束映射 ``{state: rhs_expr}``，由 ``fr.constrain(...)`` 填充。
    effects : dict[str, Signal]
        监控探针（probes），由 ``fr.effects(...)`` 填充。
    """

    outputs: dict[str, Signal] = field(default_factory=dict)
    dynamics: dict[Signal, Signal] = field(default_factory=dict)
    next_step: dict[Signal, Signal] = field(default_factory=dict)
    constraints: dict[Signal, Signal] = field(default_factory=dict)
    effects: dict[str, Signal] = field(default_factory=dict)


# ---------------------------------------------------------------------------
# BlockIR — 单个组件的 IR
# ---------------------------------------------------------------------------


@dataclass
class BlockIR:
    """
    编译期组件表示。

    在 ``BlockDefinition.__call__`` 执行期间被填充。
    每个字段对应组件函数体中的一类声明。

    Attributes
    ----------
    type_id : str
        组件类型标识（装饰函数的 ``__name__``）。
    key : str
        组件实例的唯一键（用户指定的 ``key="..."`` 参数）。
    path : str
        全局路径（如 ``"Root.plant.inner"``）。
    config : BaseConfig | None
        用户配置对象（若 ``@fr.block`` 函数签名包含 BaseConfig 参数则提取）。
    inputs : dict[str, Signal]
        输入端口。
    outputs : dict[str, Signal]
        输出端口（由 ``fr.io(...)`` 的 ``outputs`` 部分填充）。
    states : dict[str, Signal]
        连续状态端口。
    discrete_states : dict[str, Signal]
        离散状态端口。
    params : dict[str, Signal]
        参数端口（default 值存储在 ``Signal.default`` 上）。
    dynamics : dict[Signal, Signal]
        连续动力学。
    next_step : dict[Signal, Signal]
        离散状态下一步。
    constraints : dict[Signal, Signal]
        状态约束。
    effects : dict[str, Signal]
        监控探针。
    resources : dict[str, ResourceIR]
        组件级声明的资源。
    """

    type_id: str
    key: str
    path: str
    config: BaseConfig | None = None
    inputs: dict[str, Signal] = field(default_factory=dict)
    outputs: dict[str, Signal] = field(default_factory=dict)
    states: dict[str, Signal] = field(default_factory=dict)
    discrete_states: dict[str, Signal] = field(default_factory=dict)
    params: dict[str, Signal] = field(default_factory=dict)
    dynamics: dict[Signal, Signal] = field(default_factory=dict)
    next_step: dict[Signal, Signal] = field(default_factory=dict)
    constraints: dict[Signal, Signal] = field(default_factory=dict)
    effects: dict[str, Signal] = field(default_factory=dict)
    resources: dict[str, ResourceIR] = field(default_factory=dict)

    def handle(self) -> "BlockHandle":
        """
        返回组件的轻量访问句柄。

        句柄聚合了组件所有端口 Signal（inputs/outputs/states/
        discrete_states/params），用户可通过 ``handle.signal_name``
        或 ``handle["signal_name"]`` 按名访问。

        例如:

            motor = Motor(key="m1")
            fr.connect(u, motor.voltage)  # motor.voltage 等价于 motor["voltage"]
        """
        signals: dict[str, Signal] = {}
        signals.update(self.inputs)
        signals.update(self.outputs)
        signals.update(self.states)
        signals.update(self.discrete_states)
        signals.update(self.params)
        return BlockHandle(self, signals)


# ---------------------------------------------------------------------------
# ConnectionIR — 信号连接
# ---------------------------------------------------------------------------


@dataclass
class ConnectionIR:
    """
    表示信号之间的定向连接。

    在 ``fr.connect(src, dst)`` 时被创建并加入 ``SystemIR.connections``。

    Attributes
    ----------
    src : Signal
        源端口 Signal（其源必须来自系统输入或其他组件的输出端口）。
    dst : Signal
        目标端口 Signal（必须是组件输入端口，kind="input"）。
    """

    src: Signal
    dst: Signal


# ---------------------------------------------------------------------------
# SystemIR — 完整系统的 IR
# ---------------------------------------------------------------------------


@dataclass
class SystemIR:
    """
    完整系统的编译期 IR。

    由 ``SystemDefinition.__call__`` 创建。
    作为编译器 ``Compiler.compile()`` 的**唯一**入口类型。

    Attributes
    ----------
    name : str
        系统名称（来自 ``@fr.system`` 的 ``name=`` 参数或函数名）。
    backend : Type[MathBackend[Any]]
        数学后端类（如 ``NumpyBackend``），编译时由此后端生成具体计算。
    inputs : dict[str, Signal]
        根输入端口（在 ``@fr.system`` 函数体内通过 ``fr.input(...)`` 声明）。
    outputs : dict[str, Signal]
        根输出端口（由 ``fr.outputs(...)`` 返回填充）。
    blocks : dict[str, BlockIR]
        以路径为键的组件字典（路径如 ``"Root.plant"``）。
    connections : list[ConnectionIR]
        组件间连接列表（dst 必须是组件输入端口）。
    resources : dict[str, ResourceIR]
        系统级的资源声明（如插值器）。
    """

    name: str
    backend: Type[MathBackend[Any]]
    inputs: dict[str, Signal] = field(default_factory=dict)
    outputs: dict[str, Signal] = field(default_factory=dict)
    blocks: dict[str, BlockIR] = field(default_factory=dict)
    connections: list[ConnectionIR] = field(default_factory=list)
    resources: dict[str, ResourceIR] = field(default_factory=dict)


# ---------------------------------------------------------------------------
# BlockHandle — 组件句柄
# ---------------------------------------------------------------------------


class BlockHandle:
    """
    组件的轻量访问句柄。

    聚合了组件所有端口 Signal，提供属性式访问（``handle.signal_name``）
    和下标式访问（``handle["signal_name"]``）。

    由 ``BlockIR.handle()`` 创建，由 ``BlockDefinition.__call__`` 返回。
    用户在 ``@fr.system`` 函数体内使用此句柄来引用组件端口。

    Attributes
    ----------
    ir : BlockIR
        句柄关联的 BlockIR 对象。
    """

    def __init__(self, ir: BlockIR, signals: Mapping[str, Signal]):
        self._ir = ir
        self._signals = dict(signals)

    @property
    def ir(self) -> BlockIR:
        """返回关联的 BlockIR。"""
        return self._ir

    def __getitem__(self, name: str) -> Signal:
        """下标访问：``handle["signal_name"]``。"""
        return self._signals[name]

    def __getattr__(self, name: str) -> Signal:
        """
        属性访问：``handle.signal_name``。

        此方法仅在常规属性查找失败后被调用，
        因此不会遮蔽 ``ir`` 等真实属性。
        """
        try:
            return self._signals[name]
        except KeyError as exc:
            raise AttributeError(name) from exc
