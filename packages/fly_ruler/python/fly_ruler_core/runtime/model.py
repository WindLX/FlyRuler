"""一次编译产物的运行时所有权与公开向量空间。

`CompiledModel` 把三份不可变描述组合在一起：Rust 计划定义路径与切片，生成
模块持有可执行函数，后端负责数组构造。持久化的 `Artifact` 只是来源信息；
当 `cache_policy='off'` 时没有 artifact 也能正常执行。

连续 SO3 状态说明了这些视图为何由计划驱动：`x` 保存四元数或九个矩阵元素，
而 `xdot` 保存动力学声明的三个切空间坐标。消费方不得按数组长度从一方推断
另一方布局，`VariableView` 分别暴露每个编译空间。
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from enum import StrEnum
from pathlib import Path
from tempfile import TemporaryDirectory
from types import MappingProxyType
from typing import TYPE_CHECKING, Any, Generic, TypeVar, cast

import numpy as np
from numpy.typing import NDArray

from .._core import PyCompiledPlan, PyVariableSpacePlan
from ..artifacts import Artifact, ArtifactFile
from ..backend_spec import Backend, RuntimeOps
from ..basic import SO3Integrator
from ..casadi_options import CasadiOptions
from ..progress import CompilationReport
from .backend import (
    BuildValue,
    CasadiDMArray,
    CasadiMXArray,
    CasADiMXRuntime,
    CasadiSXArray,
    CasADiSXRuntime,
    NumpyArray,
    TorchArray,
)
from .functions import (
    CasadiFunctionSet,
    ConstrainFn,
    DiscreteFn,
    FlowFn,
    RuntimeFunctions,
    StepFn,
)
from .optimization import OptimizationReport, optimization_report
from .variable import VariableInfo, VariableView, variable_infos

if TYPE_CHECKING:
    from .batch import BatchModel

ArrayT = TypeVar("ArrayT")
"""任意后端数组类型。"""


def _resolve_state_defaults(
    defaults: Mapping[str, object],
    assets: Mapping[str, NDArray[np.generic]],
) -> dict[str, NumpyArray]:
    """把计划中的状态默认值和载荷引用恢复为宿主 NumPy 数组。"""
    resolved: dict[str, NumpyArray] = {}
    for path, value in defaults.items():
        if (
            isinstance(value, Mapping)
            and value.get("__flyruler_payload__") == "external_array"
        ):
            asset_key = value.get("asset_key")
            if not isinstance(asset_key, str):
                raise ValueError(f"state default payload for {path!r} has no asset key")
            if asset_key not in assets:
                raise KeyError(
                    f"state default payload {asset_key!r} for {path!r} is missing"
                )
            value = assets[asset_key]
        resolved[path] = np.asarray(value, dtype=np.float64)
    return resolved


@dataclass(frozen=True)
class VariableSpaceDescription:
    """编译计划中一个扁平变量空间的布局摘要。"""

    kind: str
    """空间名称，例如 `x`、`u` 或 `p`。"""
    total_size: int
    """该空间的扁平标量总数。"""
    infos: tuple[VariableInfo, ...]
    """按存储顺序排列的变量元数据。"""


@dataclass(frozen=True)
class StatePairInfo:
    """同一状态路径的存储坐标与切空间导数元数据。"""

    storage: VariableInfo
    """保存在 `x` 空间中的状态表示。"""
    tangent: VariableInfo
    """保存在 `xdot` 空间中的导数表示。"""


@dataclass(frozen=True)
class ModelDescription:
    """从编译计划提取的路径、执行顺序、向量空间与状态配对信息。"""

    name: str
    """系统根名称。"""
    execution_order: tuple[str, ...]
    """运行时 Block 的拓扑执行顺序。"""
    spaces: Mapping[str, VariableSpaceDescription]
    """以空间名索引的变量布局描述。"""
    state_pairs: tuple[StatePairInfo, ...]
    """按完整路径匹配的状态存储与切空间配对。"""

    def __post_init__(self) -> None:
        object.__setattr__(self, "spaces", MappingProxyType(dict(self.spaces)))

    @classmethod
    def from_plan(cls, plan: PyCompiledPlan, *, name: str) -> ModelDescription:
        """从 Rust 编译计划构造公开模型描述。

        Args:
            plan: Rust 编译器生成的计划。
            name: 系统根名称。

        Returns:
            包含各向量空间布局和执行顺序的描述。
        """
        plans: dict[str, PyVariableSpacePlan | None] = {
            "x": plan.x_plan,
            "xdot": plan.xdot_plan,
            "xd": plan.xd_plan,
            "u": plan.u_plan,
            "p": plan.p_plan,
            "y": plan.y_plan,
            "effects": plan.effect_plan,
        }
        default_paths = {
            "x": set(plan.state_defaults),
            "xd": set(plan.discrete_state_defaults),
        }
        spaces: dict[str, VariableSpaceDescription] = {}
        for key, space_plan in plans.items():
            if space_plan is not None:
                infos = variable_infos(space_plan.refs)
                if key in default_paths:
                    paths = default_paths[key]
                    infos = tuple(
                        replace(info, has_default=info.path in paths) for info in infos
                    )
                spaces[key] = VariableSpaceDescription(
                    kind=space_plan.kind,
                    total_size=space_plan.total_size,
                    infos=infos,
                )
        xd_infos = {info.path: info for info in spaces["xdot"].infos}
        state_pairs = tuple(
            StatePairInfo(storage=info, tangent=xd_infos[info.path])
            for info in spaces["x"].infos
            if info.path in xd_infos
        )
        return cls(
            name=name,
            execution_order=tuple(plan.execution_order),
            spaces=spaces,
            state_pairs=state_pairs,
        )


class TargetKind(StrEnum):
    """模型产物使用的运行目标类别。"""

    PYTHON_BATCH = "python_batch"
    """共享 Python 编译模型的固定批量视图。"""
    PYTHON = "python"
    """由 Python 后端运行。"""
    NATIVE = "native"
    """由标量 native 扩展运行。"""
    NATIVE_BATCH = "native_batch"
    """由固定批量大小的 native 扩展运行。"""


@dataclass(frozen=True)
class TargetProvenance:
    """记录编译模型的目标、后端和可选缓存身份。"""

    kind: TargetKind
    """运行目标类别。"""
    backend: str
    """生成函数所用的数组 backend 名称。"""
    key: str | None = None
    """来源 artifact 的内容键；无持久化 artifact 时为 `None`。"""
    batch_size: int | None = None
    """批量目标的固定大小；非批量目标为 `None`。"""

    def __post_init__(self) -> None:
        if self.kind in (TargetKind.NATIVE_BATCH, TargetKind.PYTHON_BATCH):
            if self.batch_size is None or self.batch_size < 1:
                raise ValueError("native batch provenance requires batch_size >= 1")
        elif self.batch_size is not None:
            raise ValueError("batch_size is only valid for batch provenance")


@dataclass(frozen=True)
class NumericalSettings:
    """运行模型所使用的积分器和时间步长。"""

    dt: float
    """离散化步长，单位为秒。"""
    integrator: str
    """连续状态的积分方法名称。"""
    so3_integrator: SO3Integrator
    """SO(3) 状态的积分方法。"""
    prune_unused: bool = True
    """生成执行代码时采用的 FlyRuler 依赖裁切策略。"""
    backend_options: dict[str, str] = field(default_factory=dict)
    """模型级后端配置，保存加载时保持设备和精度。"""
    casadi: CasadiOptions = field(default_factory=CasadiOptions)
    """生成 Block 函数采用的 CasADi 表示策略。"""


@dataclass(frozen=True)
class ModelInspection:
    """编译模型可检查的 IR、生成源码、资源和运行时文件视图。"""

    raw_plan: PyCompiledPlan
    """Rust 编译计划对象。"""
    system_ir: Mapping[str, object]
    """可读的系统 IR 数据。"""
    sources: Mapping[str, str]
    """按 backend 名称索引的生成源码。"""
    assets: Mapping[str, NDArray[np.generic]]
    """已解析的资源载荷数组。"""
    runtime_files: Mapping[ArtifactFile, Path] = field(default_factory=dict)
    """运行模块及布局文件；没有落盘文件时为空映射。"""

    _operator_requirements: tuple[dict[str, object], ...] = ()
    _casadi_block_plan: tuple[dict[str, str | int | float | bool], ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "system_ir", MappingProxyType(dict(self.system_ir)))
        object.__setattr__(self, "sources", MappingProxyType(dict(self.sources)))
        object.__setattr__(self, "assets", MappingProxyType(dict(self.assets)))
        object.__setattr__(
            self, "runtime_files", MappingProxyType(dict(self.runtime_files))
        )

    @property
    def program_sources(self) -> Mapping[str, str]:
        """返回生成源码映射，与 `sources` 相同。"""
        return self.sources


@dataclass(frozen=True)
class CompiledModel(Generic[ArrayT]):
    """某个编译后端的可执行函数，以及覆盖全部扁平 ABI 向量的路径视图。

    初始化时参数 payload 引用被解析一次并作为 `p` 的默认值。`x/xd/u/p.build`
    把命名值转换为后端原生的扁平向量，`x/xd/y/effects.read` 执行反向映射；
    生成的数值函数本身只接受扁平向量。

    Args:
        functions: 后端运行函数集合。
        description: Rust 编译计划提取的变量空间与执行顺序。
        inspect: 编译计划、系统 IR、源码、资源与运行文件检查视图。
        provenance: 编译目标、后端和 artifact 内容键。
        settings: 积分方法与时间设置。
        backend: 负责数组构造与宿主转换的后端实现。
        artifact: 编译产物的来源信息，没有持久化产物时为 `None`。
        compilation_report: 编译过程报告，未收集时为 `None`。
    """

    @property
    def optimization(self) -> OptimizationReport:
        """返回只读依赖裁切报告；统计按表达式根计数。"""
        return optimization_report(
            self.inspect.raw_plan, enabled=self.settings.prune_unused
        )

    functions: RuntimeFunctions[ArrayT]
    """当前 backend 上的连续、离散、约束与默认参数函数。"""

    description: ModelDescription
    """模型路径、执行顺序与向量布局描述。"""

    inspect: ModelInspection
    """IR、生成源码、资源与运行文件的检查视图。"""

    provenance: TargetProvenance
    """目标类别、backend 与缓存身份。"""

    settings: NumericalSettings
    """积分器、步长与 SO(3) 积分设置。"""

    backend: Backend[ArrayT]
    """负责数组构造、扁平化与宿主转换的后端实现。"""

    artifact: Artifact | None = None
    """编译产物的来源信息，没有持久化产物时为 `None`。"""

    compilation_report: CompilationReport | None = None
    """编译过程报告，未收集时为 `None`。"""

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
        if not isinstance(self.backend, Backend):
            raise TypeError(
                "CompiledModel.backend must be a Backend instance "
                "such as fr.backends.numpy, fr.backends.casadi, or fr.backends.jax."
            )
        object.__setattr__(self, "xdot", self._view("xdot"))
        state_defaults = _resolve_state_defaults(
            self.inspect.raw_plan.state_defaults, self.inspect.assets
        )
        discrete_state_defaults = _resolve_state_defaults(
            self.inspect.raw_plan.discrete_state_defaults, self.inspect.assets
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
            "target": self.provenance.kind.value,
            "dt": self.dt,
            "n_x": self.n_x,
            "n_u": self.n_u,
            "n_y": self.n_y,
            "n_e": self.n_e,
            "execution_order": list(self.description.execution_order),
            "artifact_key": self.artifact.key if self.artifact is not None else None,
        }


@dataclass(frozen=True)
class TorchModel(CompiledModel[TorchArray]):
    """使用模型级设备与精度执行的可微 PyTorch 模型。"""

    _flow_nonzero_fn: FlowFn[TorchArray] | None = None

    def batched(self, *, batch_size: int) -> BatchModel[TorchArray]:
        """创建固定批大小的轻量视图，复用已有编译函数。

        Args:
            batch_size: 每次调用的样本数，必须大于零。

        Returns:
            保持自动微分依赖的批量模型视图。
        """
        from .torch_batch import build_torch_batch_model

        return build_torch_batch_model(self, batch_size)


@dataclass(frozen=True)
class NativeModel(CompiledModel[NumpyArray]):
    """由本机 native 扩展执行的 NumPy ABI 模型。"""

    _runtime_owner: TemporaryDirectory[str] | None = None

    def __post_init__(self) -> None:
        super().__post_init__()
        if (
            self.provenance.kind is not TargetKind.NATIVE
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
class CasadiModel(CompiledModel[CasadiDMArray]):
    """数值执行使用 CasADi DM，另提供 SX 与 MX 符号函数视图。"""

    function_set: CasadiFunctionSet = field(kw_only=True)
    """同一 CasADi 编译生成的 DM、SX、MX 函数组集合。"""

    def __post_init__(self) -> None:
        super().__post_init__()
        if (
            self.backend.name != "casadi"
            or self.provenance.kind is not TargetKind.PYTHON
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
            runtime=CasADiSXRuntime,
            _state_defaults=_resolve_state_defaults(
                self.inspect.raw_plan.state_defaults, self.inspect.assets
            ),
            _discrete_state_defaults=_resolve_state_defaults(
                self.inspect.raw_plan.discrete_state_defaults, self.inspect.assets
            ),
        )

    @property
    def mx(self) -> CasadiFunctionView[CasadiMXArray]:
        """返回基于 CasADi MX 图的函数与变量视图。"""
        return CasadiFunctionView(
            functions=self.function_set.mx,
            description=self.description,
            runtime=CasADiMXRuntime,
            _state_defaults=_resolve_state_defaults(
                self.inspect.raw_plan.state_defaults, self.inspect.assets
            ),
            _discrete_state_defaults=_resolve_state_defaults(
                self.inspect.raw_plan.discrete_state_defaults, self.inspect.assets
            ),
        )


def render_layout_markdown(
    model: CompiledModel[Any], *, include_defaults: bool = False
) -> str:
    """渲染随后端产物保存的向量布局文档。

    Args:
        model: 待渲染的已编译模型。
        include_defaults: 是否把内联默认值展开写进表格，默认为 `False`。

    Returns:
        Markdown 文本，以换行结尾。
    """
    sections = [
        ("x", model.x),
        ("xdot", model.xdot),
        ("xd", model.xd),
        ("u", model.u),
        ("p", model.p),
        ("y", model.y),
        ("effects", model.effects),
    ]
    lines = [
        "# FlyRuler Vector Layout",
        "",
        f"- backend: `{model.backend.name}`",
        f"- dt: `{model.dt}`",
        "",
    ]
    lines.extend(_generated_code_interface_markdown(model))
    for name, view in sections:
        lines.extend(_layout_section_markdown(name, view, include_defaults))
    return "\n".join(lines).rstrip() + "\n"


def _generated_code_interface_markdown(model: CompiledModel[Any]) -> list[str]:
    """渲染生成模块的常量、函数与最小用法示例。"""
    return [
        "## Generated Code Interface",
        "",
        "The generated Python module is intentionally usable without importing "
        "`fly_ruler_core` at runtime. It exposes flat-vector functions and "
        "integer dimensions so users can integrate it into custom simulators.",
        "",
        "### Files",
        "",
        "- source: `Artifact.file(ArtifactFile.BACKEND_SOURCE)`",
        "- assets: referenced by the adjacent artifact `manifest.json` when "
        "external payloads are used",
        "- layout: `generated_<backend>_layout.md` in the same backend artifact",
        "",
        "When external payloads exist, preserve the backend manifest and its "
        "relative reference to the system-level `assets.npz` file.",
        "",
        "### Module constants",
        "",
        f"- `_N_X = {model.n_x}`",
        f"- `_N_XDOT = {model.n_xdot}`",
        f"- `_N_XD = {model.n_xd}`",
        f"- `_N_U = {model.n_u}`",
        f"- `_N_P = {model.n_p}`",
        f"- `_N_Y = {model.n_y}`",
        f"- `_N_E = {model.n_e}`",
        f"- `_DT = {model.dt!r}`",
        "",
        "### Functions",
        "",
        "- `default_p() -> p`: returns the default parameter vector with shape "
        "`(_N_P,)`.",
        "- `continuous_fn(t0, x0, xd0, u, p) -> (xdot, xd_next, y, effects)`: "
        "evaluates continuous dynamics and outputs.",
        "- `discrete_fn(t0, x0, xd0, u, p) -> "
        "(x_next, xd_next, y, effects)`: runs one inlined integrator step.",
        "- `constrain_fn(t0, x0, xd0, u, p) -> x_constrained`: applies declared "
        "state constraints when present.",
        "",
        "### Minimal manual usage",
        "",
        "```python",
        "import importlib.util",
        "import numpy as np",
        "",
        "spec = importlib.util.spec_from_file_location(",
        "    'generated_model', 'generated_numpy_flyruler.py'",
        ")",
        "mod = importlib.util.module_from_spec(spec)",
        "assert spec.loader is not None",
        "spec.loader.exec_module(mod)",
        "",
        "x = np.zeros(mod._N_X)",
        "xd = np.zeros(mod._N_XD)",
        "u = np.zeros(mod._N_U)",
        "p = mod.default_p()",
        "xdot, xd_next, y, effects = mod.continuous_fn(0.0, x, xd, u, p)",
        "x_next, xd_next, y, effects = mod.discrete_fn(0.0, x, xd, u, p)",
        "```",
        "",
        "Use the tables below to fill slices such as `x[start:stop]`, "
        "`u[start:stop]`, or `p[start:stop]` by complete path.",
        "",
        "SO3 `Quaternion` slices use scalar-first `[w, x, y, z]`; SO3 "
        "`RotationMatrix` slices use row-major 3x3 storage. Initialize them "
        "with `[1, 0, 0, 0]` or `np.eye(3).reshape(-1)`, not zeros.",
        "",
    ]


def _layout_section_markdown(
    name: str,
    view: VariableView[Any],
    include_defaults: bool,
) -> list[str]:
    """渲染一个变量空间的 Markdown 表格。"""
    lines = [
        f"## `{name}`",
        "",
        f"- total size: `{view.total_size}`",
        "",
        "| slice | path | name | dim | manifold | representation | "
        "unit | description | default |",
        "|---:|---|---|---|---|---|---|---|---|",
    ]
    rows = view.layout_rows()
    if not rows:
        lines.append("| - | - | - | - | - | - | - | - | - |")
        lines.append("")
        return lines
    for row in rows:
        default = "declared" if row.has_default else ""
        if row.has_default and include_defaults and name == "p":
            default = "included in p.default()"
        lines.append(
            "| "
            f"`{row.start}:{row.stop}` | "
            f"`{row.path}` | "
            f"`{row.name}` | "
            f"`{_format_dim(row.dim)}` | "
            f"{_escape_cell(row.manifold or '')} | "
            f"{_escape_cell(row.representation or '')} | "
            f"{_escape_cell(row.unit)} | "
            f"{_escape_cell(row.description)} | "
            f"{_escape_cell(default)} |"
        )
    lines.append("")
    return lines


def _format_dim(dim: object) -> str:
    """把维度渲染为逗号分隔的文本。"""
    if isinstance(dim, tuple):
        return ",".join(str(item) for item in dim) if dim else "1"
    return str(dim)


def _escape_cell(value: object) -> str:
    """转义 Markdown 表格单元格中的竖线与换行。"""
    return str(value).replace("|", "\\|").replace("\n", " ")
