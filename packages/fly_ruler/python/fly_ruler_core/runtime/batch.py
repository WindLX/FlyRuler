from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from tempfile import TemporaryDirectory

import numpy as np
from numpy.typing import ArrayLike

from ..artifacts import Artifact
from ..backend_spec import Backend
from ..progress import CompilationReport
from .backend import NumpyArray, RuntimeInput
from .functions import (
    ConstrainFn,
    ContinuousResult,
    DiscreteFn,
    DiscreteResult,
    FlowFn,
    RuntimeFunctions,
    StepFn,
)
from .model import (
    ModelDescription,
    ModelInspection,
    NumericalSettings,
    StatePairInfo,
    TargetKind,
    TargetProvenance,
    _resolve_state_defaults,
)
from .optimization import OptimizationReport, optimization_report
from .variable import VariableInfo

type BatchValue = ArrayLike
type BatchKey = str | VariableInfo


def _batch_default_vector(
    infos: tuple[VariableInfo, ...],
    total_size: int,
    defaults: Mapping[str, np.ndarray],
) -> NumpyArray | None:
    if not defaults:
        return None
    values = np.zeros((total_size,), dtype=np.float64)
    for info in infos:
        if info.path in defaults:
            value = np.asarray(defaults[info.path], dtype=np.float64)
            if value.size != info.size:
                raise ValueError(
                    f"default for {info.path!r} has {value.size} values; "
                    f"expected {info.size}"
                )
            values[info.start : info.stop] = value.reshape(-1)
    return values


@dataclass(frozen=True)
class BatchVariableView:
    """定长 batch 扁平向量空间的路径索引与打包视图。"""

    infos: tuple[VariableInfo, ...]
    """按向量存储顺序排列的变量元数据。"""
    total_size: int
    """单个模型实例的空间标量总数。"""
    batch_size: int
    """每批模型实例数。"""
    kind: str
    """空间名称，例如 `x`、`u` 或 `p`。"""
    _defaults: NumpyArray | None = None
    _by_path: dict[str, VariableInfo] = field(init=False)
    _by_name: dict[str, VariableInfo] = field(init=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "_by_path", {info.path: info for info in self.infos})
        object.__setattr__(self, "_by_name", {info.name: info for info in self.infos})

    @property
    def keys(self) -> tuple[str, ...]:
        """按存储顺序返回变量完整路径。"""
        return tuple(info.path for info in self.infos)

    @property
    def names(self) -> tuple[str, ...]:
        """按存储顺序返回变量短名称。"""
        return tuple(info.name for info in self.infos)

    def info(self, key_or_name: str) -> VariableInfo:
        """按完整路径或短名称查找变量。

        Args:
            key_or_name: 完整路径或短名称。

        Returns:
            匹配变量的元数据。

        Raises:
            KeyError: 未找到变量时抛出。
        """
        info = self._by_path.get(key_or_name)
        if info is None:
            info = self._by_name.get(key_or_name)
        if info is None:
            raise KeyError(f"unknown {self.kind} variable {key_or_name!r}")
        return info

    def resolve(self, key_or_name: str) -> list[str]:
        """把完整路径或短名称解析为规范完整路径。

        Args:
            key_or_name: 变量的完整路径或短名称。

        Returns:
            只含匹配变量完整路径的单元素列表。

        Raises:
            KeyError: 未找到变量时抛出。
        """
        return [self.info(key_or_name).path]

    def __getitem__(self, key_or_name: str) -> VariableInfo:
        """按路径或短名称查找变量元数据，等价于 `info()`。"""
        return self.info(key_or_name)

    def slice_for(self, key_or_name: str) -> slice:
        """返回变量在单模型扁平向量中的半开区间。

        Args:
            key_or_name: 完整路径或短名称。

        Returns:
            覆盖该变量元素的 `slice`。

        Raises:
            KeyError: 未找到变量时抛出。
        """
        return self.info(key_or_name).slice

    def build(self, values: Mapping[BatchKey, BatchValue] | None = None) -> NumpyArray:
        """把各变量值打包为形状 `(batch_size, total_size)` 的矩阵。

        Args:
            values: 以完整路径、短名称或 `VariableInfo` 为键的批量值映射；
                缺失值使用参数默认值或零。

        Returns:
            NumPy `float64` 矩阵，每行对应一个模型实例。

        Raises:
            KeyError: 出现未知变量时抛出。
            ValueError: 某变量值不符合 `(batch_size, *dim)` 形状时抛出。
        """
        path_values: dict[str, BatchValue] = {}
        for key, input_value in (values or {}).items():
            if isinstance(key, VariableInfo):
                info = self._by_path.get(key.path)
                if info is None:
                    raise KeyError(f"unknown {self.kind} variable path {key.path!r}")
            elif key in self._by_path:
                info = self._by_path[key]
            else:
                info = self._by_name.get(key)
                if info is None:
                    raise KeyError(f"unknown {self.kind} variable {key!r}")
            path_values[info.path] = input_value

        if not self.infos:
            return np.empty((self.batch_size, 0), dtype=np.float64)
        columns: list[NumpyArray] = []
        for info in self.infos:
            batch_value = path_values.get(info.path)
            if batch_value is None:
                if self._defaults is None:
                    array = np.zeros((self.batch_size, *info.dim), dtype=np.float64)
                else:
                    default = self._defaults[info.start : info.stop]
                    array = np.asarray(
                        np.broadcast_to(
                            default.reshape((1, *info.dim)),
                            (self.batch_size, *info.dim),
                        ),
                        dtype=np.float64,
                    )
            else:
                array = np.asarray(batch_value, dtype=np.float64)
                expected = (self.batch_size, *info.dim)
                if array.shape != expected:
                    raise ValueError(
                        f"expected {self.kind} variable {info.path!r} with shape "
                        f"{expected}, got {array.shape}"
                    )
            columns.append(array.reshape((self.batch_size, info.size)))
        return np.concatenate(columns, axis=1)

    def read(self, flat: BatchValue, *, by: str = "name") -> dict[str, NumpyArray]:
        """把批量扁平矩阵拆成按路径或短名称索引的变量数组。

        Args:
            flat: 形状为 `(batch_size, total_size)` 的矩阵。
            by: 返回键类型，`"name"` 或 `"path"`，默认为 `"name"`。

        Returns:
            键到形状 `(batch_size, *dim)` 的 NumPy `float64` 数组映射。

        Raises:
            ValueError: 键类型无效或输入矩阵形状不匹配时抛出。
        """
        if by not in ("name", "path"):
            raise ValueError("BatchVariableView.read(by=...) must be 'name' or 'path'.")
        array = np.asarray(flat)
        expected = (self.batch_size, self.total_size)
        if array.shape != expected:
            raise ValueError(
                f"expected flat {self.kind} batch with shape {expected}, "
                f"got {array.shape}"
            )
        result: dict[str, NumpyArray] = {}
        for info in self.infos:
            key = info.name if by == "name" else info.path
            result[key] = np.asarray(
                array[:, info.start : info.stop], dtype=np.float64
            ).reshape((self.batch_size, *info.dim))
        return result

    def default(self) -> NumpyArray:
        """返回参数空间默认值，按行复制到整个 batch。

        Returns:
            形状为 `(batch_size, total_size)` 的默认参数矩阵。

        Raises:
            TypeError: 该视图不是参数空间 `p` 时抛出。
        """
        if self.kind != "p":
            raise TypeError("Only parameter variables provide default().")
        values = (
            np.zeros((self.total_size,), dtype=np.float64)
            if self._defaults is None
            else np.array(self._defaults, dtype=np.float64, copy=True)
        )
        return np.repeat(values.reshape((1, self.total_size)), self.batch_size, axis=0)


@dataclass(frozen=True)
class _BatchStep:
    function: StepFn[NumpyArray]
    batch_size: int
    dimensions: tuple[int, int, int, int, int, int, int]

    def __call__(
        self,
        t0: float | RuntimeInput[NumpyArray],
        x0: RuntimeInput[NumpyArray],
        xd0: RuntimeInput[NumpyArray],
        u: RuntimeInput[NumpyArray],
        p: RuntimeInput[NumpyArray],
    ) -> ContinuousResult[NumpyArray]:
        nx, nxd, nu, np_, nx_dot, ny, ne = self.dimensions
        _require_shape(t0, (), "t0")
        _require_shape(x0, (self.batch_size, nx), "x0")
        _require_shape(xd0, (self.batch_size, nxd), "xd0")
        _require_shape(u, (self.batch_size, nu), "u")
        _require_shape(p, (self.batch_size, np_), "p")
        result = self.function(t0, x0, xd0, u, p)
        _require_shape(result.xdot, (self.batch_size, nx_dot), "xdot")
        _require_shape(result.xd_next, (self.batch_size, nxd), "xd_next")
        _require_shape(result.y, (self.batch_size, ny), "y")
        _require_shape(result.effects, (self.batch_size, ne), "effects")
        return result


@dataclass(frozen=True)
class _BatchDiscrete:
    function: DiscreteFn[NumpyArray]
    batch_size: int
    dimensions: tuple[int, int, int, int, int, int, int]

    def __call__(
        self,
        t0: float | RuntimeInput[NumpyArray],
        x0: RuntimeInput[NumpyArray],
        xd0: RuntimeInput[NumpyArray],
        u: RuntimeInput[NumpyArray],
        p: RuntimeInput[NumpyArray],
    ) -> DiscreteResult[NumpyArray]:
        nx, nxd, nu, np_, _nx_dot, ny, ne = self.dimensions
        _require_shape(t0, (), "t0")
        _require_shape(x0, (self.batch_size, nx), "x0")
        _require_shape(xd0, (self.batch_size, nxd), "xd0")
        _require_shape(u, (self.batch_size, nu), "u")
        _require_shape(p, (self.batch_size, np_), "p")
        result = self.function(t0, x0, xd0, u, p)
        _require_shape(result.x_next, (self.batch_size, nx), "x_next")
        _require_shape(result.xd_next, (self.batch_size, nxd), "xd_next")
        _require_shape(result.y, (self.batch_size, ny), "y")
        _require_shape(result.effects, (self.batch_size, ne), "effects")
        return result


@dataclass(frozen=True)
class _BatchConstrain:
    function: ConstrainFn[NumpyArray]
    batch_size: int
    dimensions: tuple[int, int, int, int, int, int, int]

    def __call__(
        self,
        t0: float | RuntimeInput[NumpyArray],
        x0: RuntimeInput[NumpyArray],
        xd0: RuntimeInput[NumpyArray],
        u: RuntimeInput[NumpyArray],
        p: RuntimeInput[NumpyArray],
    ) -> NumpyArray:
        nx, nxd, nu, np_, _nx_dot, _ny, _ne = self.dimensions
        _require_shape(t0, (), "t0")
        _require_shape(x0, (self.batch_size, nx), "x0")
        _require_shape(xd0, (self.batch_size, nxd), "xd0")
        _require_shape(u, (self.batch_size, nu), "u")
        _require_shape(p, (self.batch_size, np_), "p")
        result = self.function(t0, x0, xd0, u, p)
        _require_shape(result, (self.batch_size, nx), "constrain result")
        return result


@dataclass(frozen=True)
class _BatchFlow:
    """按行推进可变时长物理流，并校验批量形状。

    起点时间为共享标量或逐行 `(B, 1)`，时长为严格的 `(B, 1)`；两者的逐行
    取值由 native 包装在生成图调用前完成，本层只负责形状与前缀校验。
    """

    function: FlowFn[NumpyArray]
    batch_size: int
    dimensions: tuple[int, int, int, int, int, int, int]

    def __call__(
        self,
        t0: float | RuntimeInput[NumpyArray],
        x0: RuntimeInput[NumpyArray],
        xd0: RuntimeInput[NumpyArray],
        u: RuntimeInput[NumpyArray],
        p: RuntimeInput[NumpyArray],
        duration_s: float | RuntimeInput[NumpyArray],
    ) -> NumpyArray:
        nx, nxd, nu, np_, _nx_dot, _ny, _ne = self.dimensions
        flow_start_shape(t0, self.batch_size)
        _require_shape(x0, (self.batch_size, nx), "x0")
        _require_shape(xd0, (self.batch_size, nxd), "xd0")
        _require_shape(u, (self.batch_size, nu), "u")
        _require_shape(p, (self.batch_size, np_), "p")
        flow_duration_shape(duration_s, self.batch_size)
        result = self.function(t0, x0, xd0, u, p, duration_s)
        _require_shape(result, (self.batch_size, nx), "flow result")
        return result


def _require_shape(value: object, expected: tuple[int, ...], label: str) -> None:
    if label == "t0":
        shared_time_scalar(value)
        return
    array = np.asarray(value)
    if array.shape != expected:
        raise ValueError(f"expected {label} with shape {expected}, got {array.shape}")


def shared_time_scalar(value: object) -> None:
    if np.asarray(value).ndim != 0:
        raise ValueError("batch runtime time t0 must be a shared scalar")


def flow_start_shape(value: object, batch_size: int) -> None:
    """校验可变时长流的起点时间是共享标量或逐行 `(B, 1)`。

    Args:
        value: 起点时间。
        batch_size: 批量大小。

    Raises:
        ValueError: 既不是 0 维标量也不是 `(batch_size, 1)` 时抛出。
    """
    array = np.asarray(value)
    if array.ndim == 0:
        return
    if array.shape != (batch_size, 1):
        raise ValueError(
            f"batch flow t0 must be a shared scalar or ({batch_size}, 1), "
            f"got {array.shape}"
        )


def flow_duration_shape(value: object, batch_size: int) -> None:
    """校验可变时长流的时长严格为 `(B, 1)`。

    Args:
        value: 逐行时长。
        batch_size: 批量大小。

    Raises:
        ValueError: 形状不是 `(batch_size, 1)` 时抛出。
    """
    array = np.asarray(value)
    if array.shape != (batch_size, 1):
        raise ValueError(
            f"batch flow duration must have shape ({batch_size}, 1), got {array.shape}"
        )


@dataclass(frozen=True)
class BatchModel:
    """由固定批量大小的 native 扩展执行的模型。

    每次函数调用都接收 NumPy 二维数组，首维必须等于 `batch_size`；模型只支持
    NumPy 运行时，不接受可变批量大小。
    """

    @property
    def optimization(self) -> OptimizationReport:
        """返回与单样本布局相同的只读依赖裁切报告。"""
        return optimization_report(
            self.inspect.raw_plan, enabled=self.settings.prune_unused
        )

    functions: RuntimeFunctions[NumpyArray]
    """native batch 模块的运行函数。"""
    description: ModelDescription
    """模型路径、执行顺序与变量空间描述。"""
    inspect: ModelInspection
    """IR、生成源码、资源与运行文件的检查视图。"""
    provenance: TargetProvenance
    """native batch 目标和批量大小来源。"""
    settings: NumericalSettings
    """积分方法与时间步长。"""
    backend: Backend[NumpyArray]
    """固定使用 NumPy 的数组运行时。"""
    batch_size: int
    """每次函数调用中的模型实例数。"""
    artifact: Artifact | None = None
    """native batch artifact 来源；关闭缓存时为 `None`。"""
    compilation_report: CompilationReport | None = None
    """编译过程报告；未收集时为 `None`。"""
    _runtime_owner: TemporaryDirectory[str] | None = None
    x: BatchVariableView = field(init=False)
    """连续状态的批量变量视图。"""
    xdot: BatchVariableView = field(init=False)
    """状态导数的批量变量视图。"""
    xd: BatchVariableView = field(init=False)
    """离散状态的批量变量视图。"""
    u: BatchVariableView = field(init=False)
    """输入的批量变量视图。"""
    p: BatchVariableView = field(init=False)
    """参数的批量变量视图，缺失值由参数默认值填充。"""
    y: BatchVariableView = field(init=False)
    """输出的批量变量视图。"""
    effects: BatchVariableView = field(init=False)
    """效应量的批量变量视图。"""

    def __post_init__(self) -> None:
        if not isinstance(self.backend, Backend) or self.backend.name != "numpy":
            raise TypeError("BatchModel requires the NumPy runtime backend")
        if self.batch_size < 1:
            raise ValueError("BatchModel.batch_size must be at least 1")
        if (
            self.provenance.kind is not TargetKind.NATIVE_BATCH
            or self.provenance.batch_size != self.batch_size
        ):
            raise ValueError(
                "BatchModel requires native batch provenance with matching batch_size"
            )
        default_p = (
            np.asarray(self.functions.default_p_fn(), dtype=np.float64).reshape(-1)
            if self.functions.default_p_fn is not None
            else None
        )
        state_defaults = _resolve_state_defaults(
            self.inspect.raw_plan.state_defaults, self.inspect.assets
        )
        discrete_state_defaults = _resolve_state_defaults(
            self.inspect.raw_plan.discrete_state_defaults, self.inspect.assets
        )
        for name in ("x", "xdot", "xd", "u", "p", "y", "effects"):
            space = self.description.spaces.get(name)
            if space is None:
                raise RuntimeError(f"compiled batch model missing {name!r} space")
            if name == "p":
                view_defaults = default_p
            elif name == "x":
                view_defaults = _batch_default_vector(
                    space.infos, space.total_size, state_defaults
                )
            elif name == "xd":
                view_defaults = _batch_default_vector(
                    space.infos, space.total_size, discrete_state_defaults
                )
            else:
                view_defaults = None
            view = BatchVariableView(
                infos=space.infos,
                total_size=space.total_size,
                batch_size=self.batch_size,
                kind=space.kind,
                _defaults=view_defaults,
            )
            object.__setattr__(self, name, view)

    @property
    def dt(self) -> float:
        """返回离散化步长，单位为秒。"""
        return self.settings.dt

    def to_numpy(self, value: BatchValue, *, copy: bool = True) -> NumpyArray:
        """将宿主数值转换为 NumPy 数组，保留其形状。

        Args:
            value: NumPy 数组、Python 序列或数值标量。
            copy: 是否复制数据，默认 `True`。

        Returns:
            可用于记录或数值检查的 NumPy 数组。
        """
        return self.backend.to_numpy(value, copy=copy)

    def dump(self) -> dict[str, object]:
        """返回模型的可序列化摘要。

        Returns:
            含后端、目标、步长、单实例维度、执行顺序、artifact 键与批大小的字典。
        """
        return {
            "backend": self.backend.name,
            "target": self.provenance.kind.value,
            "dt": self.dt,
            "n_x": self.n_x,
            "n_u": self.n_u,
            "n_y": self.n_y,
            "n_e": self.n_e,
            "execution_order": list(self.description.execution_order),
            "artifact_key": self.artifact.key if self.artifact is not None else None,
            "batch_size": self.batch_size,
        }

    @property
    def state_pairs(self) -> tuple[StatePairInfo, ...]:
        """返回按完整路径配对的状态存储与切空间导数元数据。"""
        return self.description.state_pairs

    @property
    def n_x(self) -> int:
        """返回单个模型实例的状态向量标量数。"""
        return self.x.total_size

    @property
    def n_xdot(self) -> int:
        """返回单个模型实例的状态导数向量标量数。"""
        return self.xdot.total_size

    @property
    def n_xd(self) -> int:
        """返回单个模型实例的离散状态向量标量数。"""
        return self.xd.total_size

    @property
    def n_u(self) -> int:
        """返回单个模型实例的输入向量标量数。"""
        return self.u.total_size

    @property
    def n_p(self) -> int:
        """返回单个模型实例的参数向量标量数。"""
        return self.p.total_size

    @property
    def n_y(self) -> int:
        """返回单个模型实例的输出向量标量数。"""
        return self.y.total_size

    @property
    def n_e(self) -> int:
        """返回单个模型实例的效应向量标量数。"""
        return self.effects.total_size

    @property
    def continuous_fn(self) -> StepFn[NumpyArray]:
        """返回检查 batch 输入形状后的连续动力学与输出函数。"""
        return _BatchStep(
            self.functions.continuous_fn,
            self.batch_size,
            (self.n_x, self.n_xd, self.n_u, self.n_p, self.n_xdot, self.n_y, self.n_e),
        )

    @property
    def discrete_fn(self) -> DiscreteFn[NumpyArray]:
        """返回检查 batch 输入形状后执行一步更新的函数。

        Raises:
            RuntimeError: native 模块没有离散函数时抛出。
        """
        function = self.functions.discrete_fn
        if function is None:
            raise RuntimeError("Batch program has no discrete_fn")
        return _BatchDiscrete(
            function,
            self.batch_size,
            (self.n_x, self.n_xd, self.n_u, self.n_p, self.n_xdot, self.n_y, self.n_e),
        )

    @property
    def constrain_fn(self) -> ConstrainFn[NumpyArray]:
        """返回检查 batch 输入形状后执行状态约束的函数。

        Raises:
            RuntimeError: native 模块没有约束函数时抛出。
        """
        function = self.functions.constrain_fn
        if function is None:
            raise RuntimeError("Batch program has no constrain_fn")
        return _BatchConstrain(
            function,
            self.batch_size,
            (self.n_x, self.n_xd, self.n_u, self.n_p, self.n_xdot, self.n_y, self.n_e),
        )

    @property
    def flow_fn(self) -> FlowFn[NumpyArray]:
        """返回检查 batch 形状后推进可变时长物理流的函数。

        Raises:
            RuntimeError: native 模块没有流函数时抛出。
        """
        function = self.functions.flow_fn
        if function is None:
            raise RuntimeError("Batch program has no flow_fn")
        return _BatchFlow(
            function,
            self.batch_size,
            (self.n_x, self.n_xd, self.n_u, self.n_p, self.n_xdot, self.n_y, self.n_e),
        )
