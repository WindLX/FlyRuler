"""已生成目标的执行资源、变量视图与调用 ABI。

运行实例强引用目标闭包，绑定函数与数组操作按实例创建；计划、设置和布局仍由模型程序唯一拥有。
连续 SO3 状态的存储空间与导数切空间分别由规范描述决定，不按数组长度推断。
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Generic, Self, TypeVar, cast

from fly_ruler_core.artifacts import Artifact
from fly_ruler_core.codegen.options import CompileOptions
from fly_ruler_core.model._initial import _resolve_defaults
from fly_ruler_core.model.description import (
    ModelDescription,
    OptimizationReport,
    StatePairInfo,
    _optimization_report,
)
from fly_ruler_core.model.program import ModelProgram, TargetProgram
from fly_ruler_core.model.settings import ModelSettings
from fly_ruler_core.model.target import TargetKind
from fly_ruler_core.operation import CompilationReport

from .backend import (
    BuildValue,
    CasadiDMArray,
    CasadiMXArray,
    CasadiSXArray,
    NumpyArray,
    _CasADiMXRuntime,
    _CasADiSXRuntime,
)
from .bound import BoundProgram
from .functions import (
    CasadiFunctionSet,
    ConstrainFn,
    DiscreteFn,
    FlowFn,
    ObserveFn,
    RuntimeFunctions,
    StepFn,
)
from .protocols import BackendRuntime, RuntimeOps
from .variable import VariableView

if TYPE_CHECKING:
    pass


ArrayT = TypeVar("ArrayT")
"""任意后端数组类型。"""


@dataclass(frozen=True)
class RuntimeInstance(Generic[ArrayT]):
    """某个编译后端的可执行函数，以及覆盖全部扁平 ABI 向量的路径视图。

    初始化时参数 payload 引用被解析一次并作为 `p` 的默认值。`x/xd/u/p.build`
    把命名值转换为后端原生的扁平向量，`x/xd/y/effects.read` 执行反向映射；
    生成的数值函数本身只接受扁平向量。

    实例由 runtime.bind 创建；模型事实与产物从关联的 TargetProgram 派生。
    """

    @property
    def optimization(self) -> OptimizationReport:
        """返回只读依赖裁切报告；统计按表达式根计数。"""
        return _optimization_report(
            self.program.plan, enabled=self.options.prune_unused
        )

    _target_program: TargetProgram[object] = field(repr=False)
    """The immutable generated target retained for this instance's lifetime."""
    bound: BoundProgram[ArrayT] = field(repr=False)
    """本实例拥有的执行函数与资源。"""
    backend: BackendRuntime[ArrayT]
    """提供绑定和数组操作的运行期后端。"""

    @property
    def target_program(self) -> TargetProgram[Self]:
        """返回已关联的目标程序，不触发生成或文件写入。"""
        return cast("TargetProgram[Self]", self._target_program)

    @property
    def program(self) -> ModelProgram:
        """返回目标所引用的模型程序。"""
        return self._target_program.program

    @property
    def description(self) -> ModelDescription:
        """返回模型的规范变量空间描述。"""
        return self.program.description

    @property
    def settings(self) -> ModelSettings:
        """返回模型的数值设置。"""
        return self.program.settings

    @property
    def options(self) -> CompileOptions:
        """返回随目标保存的生成选项。"""
        return self._target_program.options

    @property
    def artifact(self) -> Artifact:
        """返回目标的生成文件闭包及其生命周期所有者。"""
        return self._target_program.artifact

    @property
    def compilation_report(self) -> CompilationReport | None:
        """返回生成诊断或从保存目标恢复的表示决策。"""
        return self._target_program.compilation_report

    @property
    def functions(self) -> RuntimeFunctions[ArrayT]:
        """返回本实例已绑定的执行函数集。"""
        return self.bound.functions

    x: VariableView[ArrayT] = field(init=False)
    """状态空间视图，按计划顺序暴露全部状态切片。"""

    xdot: VariableView[ArrayT] = field(init=False)
    """状态导数空间视图，坐标由动力学声明而非由 `x` 长度推断。"""

    xd: VariableView[ArrayT] = field(init=False)
    """离散状态空间视图，用于逐步更新的状态量。"""

    u: VariableView[ArrayT] = field(init=False)
    """输入空间视图，覆盖全部外部输入切片。"""

    p: VariableView[ArrayT] = field(init=False)
    """参数空间视图，缺失取值由 `param_defaults` 提供默认值。"""

    y: VariableView[ArrayT] = field(init=False)
    """输出空间视图，只读，不参与 `build` 打包。"""

    effects: VariableView[ArrayT] = field(init=False)
    """效应空间视图，只读，汇总非状态、非输出的副作用量。"""

    def __post_init__(self) -> None:
        """核对执行提供者并按保存的规范模型空间建立本实例的向量视图。"""
        if not isinstance(self.backend, BackendRuntime):
            raise TypeError(
                "RuntimeInstance.backend must be a BackendRuntime provider "
                "such as runtime.providers.numpy, casadi, or jax."
            )
        object.__setattr__(self, "xdot", self._view("xdot"))
        state_defaults = _resolve_defaults(
            self.program.plan.state_defaults, self.program.assets
        )
        discrete_state_defaults = _resolve_defaults(
            self.program.plan.discrete_state_defaults, self.program.assets
        )
        object.__setattr__(self, "x", self._view("x", defaults=state_defaults))
        object.__setattr__(
            self, "xd", self._view("xd", defaults=discrete_state_defaults)
        )
        object.__setattr__(self, "u", self._view("u"))
        default_p = (
            self.functions.default_p_fn()
            if self.functions.default_p_fn is not None
            else None
        )
        defaults = self.description.spaces["p"].infos if default_p is not None else ()
        default_map: dict[str, BuildValue[ArrayT]] = {}
        if default_p is not None:
            for info in defaults:
                default_map[info.path] = self.backend.runtime_factory().slice(
                    default_p, info.start, info.stop
                )
        object.__setattr__(self, "p", self._view("p", defaults=default_map))
        object.__setattr__(self, "y", self._view("y", buildable=False))
        object.__setattr__(self, "effects", self._view("effects", buildable=False))

    @property
    def observe_fn(self) -> ObserveFn[ArrayT]:
        """只求当前输出；不推进状态或求无关动力学和效应。

        输入沿用 t/x/xd/u/p，返回值沿用 y 的布局。旧产物缺少此入口时需重新编译。
        """
        if self.functions.observe_fn is None:
            raise RuntimeError("This artifact has no observe_fn; recompile the model")
        return self.functions.observe_fn

    @property
    def continuous_fn(self) -> StepFn[ArrayT]:
        """连续动力学与输出函数，签名为 `(t0, x0, xd0, u, p)`。

        Returns:
            生成模块暴露的连续函数。
        """
        return self.functions.continuous_fn

    @property
    def discrete_fn(self) -> DiscreteFn[ArrayT]:
        """内联积分器的一步更新函数。

        Returns:
            生成模块暴露的离散函数。

        Raises:
            RuntimeError: 当生成模块没有离散函数时抛出。
        """
        if self.functions.discrete_fn is None:
            raise RuntimeError("Generated module has no discrete_fn")
        return self.functions.discrete_fn

    @property
    def flow_fn(self) -> FlowFn[ArrayT]:
        """返回可变时长连续流函数。

        Raises:
            RuntimeError: 生成模块没有可变时长连续流函数时抛出。
        """
        if self.functions.flow_fn is None:
            raise RuntimeError("Generated module has no flow_fn")
        return self.functions.flow_fn

    @property
    def constrain_fn(self) -> ConstrainFn[ArrayT]:
        """状态约束函数，把状态投影回声明的约束集合。

        Returns:
            生成模块暴露的约束函数。

        Raises:
            RuntimeError: 当生成模块没有约束函数时抛出。
        """
        if self.functions.constrain_fn is None:
            raise RuntimeError("Generated module has no constrain_fn")
        return self.functions.constrain_fn

    @property
    def n_x(self) -> int:
        """状态向量的标量总数。

        Returns:
            状态维度。
        """
        return self.x.total_size

    @property
    def n_xdot(self) -> int:
        """状态导数向量的标量总数。

        Returns:
            状态导数维度。
        """
        return self.xdot.total_size

    @property
    def n_xd(self) -> int:
        """离散状态向量的标量总数。

        Returns:
            离散状态维度。
        """
        return self.xd.total_size

    @property
    def n_p(self) -> int:
        """参数向量的标量总数。

        Returns:
            参数维度。
        """
        return self.p.total_size

    @property
    def n_u(self) -> int:
        """输入向量的标量总数。

        Returns:
            输入维度。
        """
        return self.u.total_size

    @property
    def n_y(self) -> int:
        """输出向量的标量总数。

        Returns:
            输出维度。
        """
        return self.y.total_size

    @property
    def n_e(self) -> int:
        """效应向量的标量总数。

        Returns:
            效应维度。
        """
        return self.effects.total_size

    @property
    def state_pairs(self) -> tuple[StatePairInfo, ...]:
        """返回按完整路径配对的存储状态与切空间导数元数据。"""
        return self.description.state_pairs

    @property
    def param_defaults(self) -> dict[str, object]:
        """解析后的参数默认值。

        Returns:
            完整参数路径到默认值的字典，payload 引用已解析为具体对象。
        """
        values = self.p.read(self.p.default(), by="path")
        return cast(
            dict[str, object],
            {
                info.path: self.to_numpy(values[info.path], copy=True).tolist()
                for info in self.p.infos
                if info.has_default
            },
        )

    @property
    def dt(self) -> float:
        """返回离散化步长，单位为秒。"""
        return self.settings.dt

    def to_numpy(self, value: BuildValue[ArrayT], *, copy: bool = True) -> NumpyArray:
        """把后端值转换为可预期的宿主 NumPy 数组。

        Args:
            value: 待转换的后端值或宿主值。
            copy: 是否强制复制，默认为 `True`。

        Returns:
            类型为 `float64`、按 C 顺序存储的 NumPy 数组。

        Note:
            默认 `copy=True` 时结果总是可写；`copy=False` 可能返回只读或由后端
            持有的视图，只适合立即检查。含自由变量的符号 CasADi 值必须先求值
            才能跨越这条数值宿主边界。
        """
        return self.backend.to_numpy(value, copy=copy)

    def _view(
        self,
        name: str,
        *,
        defaults: Mapping[str, BuildValue[ArrayT]] | None = None,
        buildable: bool = True,
    ) -> VariableView[ArrayT]:
        """按给定变量空间名称构造一个变量视图。

        Args:
            name: 变量空间名，例如 `x`、`p` 或 `y`。
            defaults: 按完整路径给出的默认值，`None` 表示没有默认值。
            buildable: 是否允许 `build` 打包该空间，默认为 `True`。

        Returns:
            可读且按需可写的变量视图。

        Raises:
            RuntimeError: 编译模型没有该变量空间时抛出。
        """
        space = self.description.spaces.get(name)
        if space is None:
            raise RuntimeError(f"Compiled model missing {name!r} variable space")
        return VariableView(
            kind=space.kind,
            total_size=space.total_size,
            infos=space.infos,
            backend=self.backend.runtime_factory(),
            defaults=defaults,
            buildable=buildable,
            readable=True,
        )

    def dump(self) -> dict[str, object]:
        """返回模型的可序列化摘要。

        Returns:
            含后端名、步长、各空间维度、执行顺序与 artifact 键的字典。
        """
        return {
            "backend": self.backend.name,
            "backend_options": dict(self.backend.options),
            "target": self.target_program.description.kind.value,
            "dt": self.dt,
            "n_x": self.n_x,
            "n_u": self.n_u,
            "n_y": self.n_y,
            "n_e": self.n_e,
            "execution_order": list(self.description.execution_order),
            "artifact_key": self.artifact.key if self.artifact is not None else None,
        }


@dataclass(frozen=True)
class NativeModel(RuntimeInstance[NumpyArray]):
    """由本机 native 扩展执行的 NumPy ABI 模型。

    Note:
        新编译产物每次编译/加载模型均拥有独立执行上下文，代码和只读资源共享。
        不同实例可在线程中并行计算，同一实例的全部 native 入口内部串行。
        计算期间释放 GIL；调用者不得同时修改输入数组。仿真状态仍显式传入。
        旧产物维持原有模块级工作区行为；重新编译后获得实例并发能力。
        自定义原生算子及其依赖需自行保证跨实例可重入。
    """

    def __post_init__(self) -> None:
        """在通用初始化后核对本机标量目标与 NumPy 执行提供者。"""
        super().__post_init__()
        if (
            self.target_program.description.kind is not TargetKind.NATIVE
            or self.backend.name != "numpy"
        ):
            raise ValueError(
                "NativeModel requires native target provenance and NumPy backend"
            )


@dataclass(frozen=True)
class CasadiFunctionView[ArrayT]:
    """用指定符号类型和变量布局包装一组 CasADi 运行函数。"""

    functions: RuntimeFunctions[ArrayT]
    """该符号类型上的运行函数集合。"""
    description: ModelDescription
    """函数使用的模型布局与完整路径。"""
    runtime: type[RuntimeOps[ArrayT]]
    """构造和切分相应 CasADi 数组的运行时操作。"""
    _state_defaults: Mapping[str, NumpyArray]
    """连续状态路径到宿主初值的内部映射。"""
    _discrete_state_defaults: Mapping[str, NumpyArray]
    """离散状态路径到宿主初值的内部映射。"""
    x: VariableView[ArrayT] = field(init=False)
    """连续状态空间的路径与切片视图。"""
    xdot: VariableView[ArrayT] = field(init=False)
    """状态导数空间的路径与切片视图。"""
    xd: VariableView[ArrayT] = field(init=False)
    """离散状态空间的路径与切片视图。"""
    u: VariableView[ArrayT] = field(init=False)
    """输入空间的路径与切片视图。"""
    p: VariableView[ArrayT] = field(init=False)
    """参数空间的路径与切片视图，包含编译得到的默认值。"""
    y: VariableView[ArrayT] = field(init=False)
    """只读输出空间的路径与切片视图。"""
    effects: VariableView[ArrayT] = field(init=False)
    """只读效应空间的路径与切片视图。"""

    def __post_init__(self) -> None:
        """按所选 SX/MX/DM 数组操作构造参数默认视图，保留对应符号类型。"""
        parameter_defaults: dict[str, BuildValue[ArrayT]] = {}
        default_fn = self.functions.default_p_fn
        if default_fn is not None:
            default_p = self.runtime.array(
                default_fn(), (self.description.spaces["p"].total_size,)
            )
            for info in self.description.spaces["p"].infos:
                parameter_defaults[info.path] = self.runtime.slice(
                    default_p, info.start, info.stop
                )
        for name in ("x", "xdot", "xd", "u", "p", "y", "effects"):
            space = self.description.spaces[name]
            if name == "x":
                source_defaults = self._state_defaults
            elif name == "xd":
                source_defaults = self._discrete_state_defaults
            else:
                source_defaults = {}
            view_defaults: dict[str, BuildValue[ArrayT]] | None = None
            if name == "p":
                view_defaults = parameter_defaults
            elif source_defaults:
                view_defaults = {
                    info.path: self.runtime.array(source_defaults[info.path], info.dim)
                    for info in space.infos
                    if info.path in source_defaults
                }
            object.__setattr__(
                self,
                name,
                VariableView(
                    kind=space.kind,
                    total_size=space.total_size,
                    infos=space.infos,
                    backend=self.runtime,
                    defaults=view_defaults,
                    buildable=name not in ("y", "effects"),
                ),
            )

    @property
    def observe_fn(self) -> ObserveFn[ArrayT]:
        """只求当前输出；不推进状态或求无关动力学和效应。

        输入沿用 t/x/xd/u/p，返回值沿用 y 的布局。旧产物缺少此入口时需重新编译。
        """
        if self.functions.observe_fn is None:
            raise RuntimeError("This artifact has no observe_fn; recompile the model")
        return self.functions.observe_fn

    @property
    def continuous_fn(self) -> StepFn[ArrayT]:
        """返回当前符号类型的连续函数。"""
        return self.functions.continuous_fn

    @property
    def discrete_fn(self) -> DiscreteFn[ArrayT] | None:
        """返回一步离散函数；模型未生成时为 `None`。"""
        return self.functions.discrete_fn

    @property
    def flow_fn(self) -> FlowFn[ArrayT]:
        """返回当前符号类型的可变时长连续流函数。

        Raises:
            RuntimeError: 函数集合没有可变时长连续流函数时抛出。
        """
        if self.functions.flow_fn is None:
            raise RuntimeError("CasADi function set has no flow_fn")
        return self.functions.flow_fn

    @property
    def constrain_fn(self) -> ConstrainFn[ArrayT] | None:
        """返回状态约束函数；模型未声明约束时为 `None`。"""
        return self.functions.constrain_fn

    @property
    def state_pairs(self) -> tuple[StatePairInfo, ...]:
        """返回按完整路径配对的存储状态与切空间导数元数据。"""
        return self.description.state_pairs


@dataclass(frozen=True)
class CasadiModel(RuntimeInstance[CasadiDMArray]):
    """数值执行使用 CasADi DM，另提供 SX 与 MX 符号函数视图。"""

    @property
    def function_set(self) -> CasadiFunctionSet:
        """返回保存图对应的数值、SX 和 MX 函数适配。"""
        if self.bound.casadi is None:
            raise ValueError("CasADi runtime has no bound graph")
        return self.bound.casadi

    def __post_init__(self) -> None:
        """核对 CasADi 目标及数值函数所有权，再建立共享保存图的独立数值和符号视图。"""
        super().__post_init__()
        if (
            self.backend.name != "casadi"
            or self.target_program.description.kind is not TargetKind.PYTHON
            or self.functions is not self.function_set.numeric
        ):
            raise ValueError(
                "CasadiModel requires its canonical numeric functions "
                "and CasADi backend"
            )

    @property
    def sx(self) -> CasadiFunctionView[CasadiSXArray]:
        """返回基于 CasADi SX 表达式的函数与变量视图。"""
        return CasadiFunctionView(
            functions=self.function_set.sx,
            description=self.description,
            runtime=_CasADiSXRuntime,
            _state_defaults=_resolve_defaults(
                self.program.plan.state_defaults, self.program.assets
            ),
            _discrete_state_defaults=_resolve_defaults(
                self.program.plan.discrete_state_defaults, self.program.assets
            ),
        )

    @property
    def mx(self) -> CasadiFunctionView[CasadiMXArray]:
        """返回基于 CasADi MX 图的函数与变量视图。"""
        return CasadiFunctionView(
            functions=self.function_set.mx,
            description=self.description,
            runtime=_CasADiMXRuntime,
            _state_defaults=_resolve_defaults(
                self.program.plan.state_defaults, self.program.assets
            ),
            _discrete_state_defaults=_resolve_defaults(
                self.program.plan.discrete_state_defaults, self.program.assets
            ),
        )
