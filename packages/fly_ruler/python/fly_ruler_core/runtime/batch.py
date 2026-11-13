"""固定批量大小的通用模型视图。

`BatchModel` 把任意后端的标量运行函数组织成定长批量调用：每个模型实例占一行，
`x`、`xd` 是逐行状态，`u`、`p` 可以共享一行或逐行给出，`t0` 可以共享标量或
`(B, 1)`，可变时长流的时长同样接受标量或 `(B, 1)`。视图本身不认识具体后端，
构造、切片、拼接与宿主转换全部委托给 `RuntimeOps`，
native NumPy 使用同一套路径与形状契约；
native 目标的 C ABI 保持逐行缓冲不变。

`to_numpy` 是记录器与宿主求解器使用的所有权边界；数值执行保持 native NumPy 数组。
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from math import prod
from typing import Generic, Protocol, Self, TypeVar, cast

import numpy as np
from numpy.typing import ArrayLike

from fly_ruler_core.artifacts import Artifact
from fly_ruler_core.codegen.options import CompileOptions
from fly_ruler_core.model._initial import _resolve_defaults
from fly_ruler_core.model.description import (
    ModelDescription,
    OptimizationReport,
    StatePairInfo,
    VariableInfo,
    _optimization_report,
)
from fly_ruler_core.model.program import ModelProgram, TargetProgram
from fly_ruler_core.model.settings import ModelSettings
from fly_ruler_core.model.target import TargetKind
from fly_ruler_core.operation import CompilationReport

from .backend import NumpyArray, RuntimeInput, _NumPyRuntime
from .bound import BoundProgram
from .functions import (
    ConstrainFn,
    ContinuousResult,
    DiscreteFn,
    DiscreteResult,
    FlowFn,
    ObserveFn,
    RuntimeFunctions,
    StepFn,
)
from .protocols import BackendRuntime, RuntimeOps

ArrayT = TypeVar("ArrayT")
"""批量视图使用的后端数组类型。"""

ArrayCovT = TypeVar("ArrayCovT", covariant=True)
"""只读协议使用的协变后端数组类型。"""

type BatchValue[ArrayT] = ArrayT | ArrayLike
"""批量变量的可取取值：后端数组或宿主序列。"""
type BatchKey = str | VariableInfo
"""批量取值映射的键：完整路径、短名称或变量元数据。"""


class _ColumnSliceable(Protocol[ArrayCovT]):
    """支持按 `flat[:, start:stop]` 取列的后端二维数组。"""

    def __getitem__(self, key: tuple[slice, slice], /) -> ArrayCovT:
        """按批轴和变量列轴取得后端切片，保留具体后端数组类型。"""
        ...


class _VectorSliceable(Protocol[ArrayCovT]):
    """支持按一维半开区间取切片的后端向量。"""

    def __getitem__(self, key: slice, /) -> ArrayCovT:
        """从后端一维向量取得连续半开切片。"""
        ...


class _Shaped(Protocol):
    """暴露只读 `shape` 的后端数组。"""

    @property
    def shape(self) -> tuple[int, ...]:
        """提供批量校验所需的静态形状元组，不执行宿主数值转换。"""
        ...


def _uses_numpy_ops(ops: type[RuntimeOps[ArrayT]]) -> bool:
    """判断运行操作是否就是 NumPy 实现，用于保留精确形状检查。"""
    return ops is cast(type[RuntimeOps[ArrayT]], _NumPyRuntime)


def _column_slice(flat: ArrayT, start: int, stop: int) -> ArrayT:
    """在批量矩阵的第二轴上取半开区间切片，不改动后端类型。"""
    return cast("_ColumnSliceable[ArrayT]", flat)[:, start:stop]


def _vector_slice(vector: ArrayT, start: int, stop: int) -> ArrayT:
    """在后端一维向量上取半开区间切片。"""
    return cast("_VectorSliceable[ArrayT]", vector)[start:stop]


def _host_array(value: object) -> np.ndarray | None:
    """把宿主标量或序列转换为 NumPy 数组，非宿主值返回 `None`。"""
    if isinstance(value, np.ndarray | list | tuple | int | float | bool):
        return np.asarray(value, dtype=np.float64)
    return None


def _declared_shape(value: object) -> tuple[int, ...] | None:
    """返回值的声明形状；无法判定时返回 `None`。"""
    if isinstance(value, np.ndarray):
        return tuple(value.shape)
    host = _host_array(value)
    if host is not None:
        return tuple(host.shape)
    return tuple(cast("_Shaped", value).shape)


def _build_column(
    ops: type[RuntimeOps[ArrayT]],
    value: BatchValue[ArrayT],
    info: VariableInfo,
    batch_size: int,
    kind: str,
    shared: bool,
) -> ArrayT:
    """把一个变量的取值打包成 `(batch_size, info.size)` 列。

    `shared` 为真时允许 `info.dim` 形状的共享行并广播到所有批；否则只接受
    逐行 `(batch_size, *dim)`，拒绝未带批维的显式取值。

    Args:
        ops: 后端数组操作。
        value: 变量取值。
        info: 变量元数据。
        batch_size: 批量大小。
        kind: 变量空间名，用于错误信息。
        shared: 是否允许共享行。

    Returns:
        形状为 `(batch_size, info.size)` 的后端列。

    Raises:
        ValueError: 取值形状不符合逐行或共享约定时抛出。
    """
    expected = (batch_size, *info.dim)
    shape = _declared_shape(value)
    if shape is not None:
        if shape == expected:
            return ops.reshape(ops.array(value, expected), (batch_size, info.size))
        # u/p 允许共享一行；单标量变量再额外接受裸标量，与 NumPy VariableView
        # 接受标量取值的语义一致。
        if shared and (shape == info.dim or (info.size == 1 and shape == ())):
            row = ops.array(value, (1, *info.dim))
            return ops.reshape(
                _tile_rows(ops, row, batch_size), (batch_size, info.size)
            )
        raise ValueError(
            f"expected {kind} variable {info.path!r} with shape {expected}, got {shape}"
        )
    size = ops.size(cast(ArrayT, value))
    if size == prod(expected):
        return ops.reshape(cast(ArrayT, value), (batch_size, info.size))
    if shared and size == info.size:
        row = ops.reshape(cast(ArrayT, value), (1, *info.dim))
        return ops.reshape(_tile_rows(ops, row, batch_size), (batch_size, info.size))
    raise ValueError(f"expected {kind} variable {info.path!r} with shape {expected}")


def _tile_rows(ops: type[RuntimeOps[ArrayT]], row: ArrayT, batch_size: int) -> ArrayT:
    """把形状 `(1, width)` 的单行复制到 `(batch_size, width)`。

    Args:
        ops: 后端数组操作。
        row: 形状为 `(1, width)` 的单行。
        batch_size: 目标行数。

    Returns:
        首轴为 `batch_size` 的批量矩阵，值与单行相同。
    """
    return ops.concatenate([row] * batch_size, axis=0)


def _batch_default_vector(
    infos: tuple[VariableInfo, ...],
    total_size: int,
    defaults: Mapping[str, np.ndarray],
) -> NumpyArray | None:
    """把按路径给出的默认值打包成单实例扁平向量。

    Args:
        infos: 变量元数据，顺序与扁平向量一致。
        total_size: 单实例标量总数。
        defaults: 完整路径到宿主默认值数组的映射。

    Returns:
        形状 `(total_size,)` 的 `float64` 向量；没有默认值时返回 `None`。

    Raises:
        ValueError: 某个默认值的元素总数与变量大小不一致时抛出。
    """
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
class BatchVariableView(Generic[ArrayT]):
    """定长 batch 扁平向量空间的路径索引与打包视图。"""

    infos: tuple[VariableInfo, ...]
    """按向量存储顺序排列的变量元数据。"""
    total_size: int
    """单个模型实例的空间标量总数。"""
    batch_size: int
    """每批模型实例数。"""
    kind: str
    """空间名称，例如 `x`、`u` 或 `p`。"""
    _defaults: NumpyArray | ArrayT | None = None
    """单实例默认值向量；没有默认值时为 `None`。"""
    backend: type[RuntimeOps[ArrayT]] | None = None
    """负责构造、切片与拼接的后端操作；`None` 表示 NumPy 默认实现。"""
    _ops: type[RuntimeOps[ArrayT]] = field(init=False, repr=False)
    _by_path: dict[str, VariableInfo] = field(init=False)
    _by_name: dict[str, VariableInfo] = field(init=False)

    def __post_init__(self) -> None:
        """绑定数组操作并建立路径索引；缺省操作仅用于明确的 NumPy 变量视图。"""
        ops = self.backend
        if ops is None:
            ops = cast(type[RuntimeOps[ArrayT]], _NumPyRuntime)
        object.__setattr__(self, "_ops", ops)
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

    def build(
        self, values: Mapping[BatchKey, BatchValue[ArrayT]] | None = None
    ) -> ArrayT:
        """把各变量值打包为形状 `(batch_size, total_size)` 的矩阵。

        Args:
            values: 以完整路径、短名称或 `VariableInfo` 为键的批量值映射；
                缺失值使用参数默认值或零。

        Returns:
            后端原生 `(batch_size, total_size)` 矩阵，每行对应一个模型实例。

        Raises:
            KeyError: 出现未知变量时抛出。
            ValueError: 某变量值不符合 `(batch_size, *dim)` 形状时抛出。
        """
        path_values: dict[str, object] = {}
        for key, input_value in (values or {}).items():
            if isinstance(key, VariableInfo):
                item = self._by_path.get(key.path)
                if item is None:
                    raise KeyError(f"unknown {self.kind} variable path {key.path!r}")
            elif key in self._by_path:
                item = self._by_path[key]
            else:
                item = self._by_name.get(key)
                if item is None:
                    raise KeyError(f"unknown {self.kind} variable {key!r}")
            path_values[item.path] = input_value

        ops = self._ops
        if not self.infos:
            return ops.zeros((self.batch_size, 0))
        shared = self.kind in ("u", "p")
        columns: list[ArrayT] = []
        for info in self.infos:
            path = info.path
            if path in path_values:
                columns.append(
                    _build_column(
                        ops,
                        cast(BatchValue[ArrayT], path_values[path]),
                        info,
                        self.batch_size,
                        self.kind,
                        shared,
                    )
                )
                continue
            if self._defaults is not None:
                default = _vector_slice(
                    cast(ArrayT, self._defaults), info.start, info.stop
                )
                row = ops.array(default, (1, *info.dim))
                array = _tile_rows(ops, row, self.batch_size)
            else:
                columns.append(ops.zeros((self.batch_size, info.size)))
                continue
            columns.append(ops.reshape(array, (self.batch_size, info.size)))
        return ops.concatenate(columns, axis=1)

    def read(self, flat: BatchValue[ArrayT], *, by: str = "name") -> dict[str, ArrayT]:
        """把批量扁平矩阵拆成按路径或短名称索引的变量数组。

        Args:
            flat: 形状为 `(batch_size, total_size)` 的矩阵。
            by: 返回键类型，`"name"` 或 `"path"`，默认为 `"name"`。

        Returns:
            键到形状 `(batch_size, *dim)` 的后端数组映射。

        Raises:
            ValueError: 键类型无效或输入矩阵形状不匹配时抛出。
        """
        if by not in ("name", "path"):
            raise ValueError("BatchVariableView.read(by=...) must be 'name' or 'path'.")
        ops = self._ops
        expected = (self.batch_size, self.total_size)
        if isinstance(flat, np.ndarray):
            if flat.shape != expected:
                raise ValueError(
                    f"expected flat {self.kind} batch with shape {expected}, "
                    f"got {flat.shape}"
                )
        elif ops.size(cast(ArrayT, flat)) != self.batch_size * self.total_size:
            raise ValueError(f"expected flat {self.kind} batch with shape {expected}")
        result: dict[str, ArrayT] = {}
        for info in self.infos:
            sliced = _column_slice(cast(ArrayT, flat), info.start, info.stop)
            if len(info.dim) > 1:
                sliced = ops.reshape(sliced, (self.batch_size, *info.dim))
            key = info.name if by == "name" else info.path
            result[key] = sliced
        return result

    def default(self) -> ArrayT:
        """返回参数空间默认值，按行复制到整个 batch。

        Returns:
            形状为 `(batch_size, total_size)` 的默认参数矩阵。

        Raises:
            TypeError: 该视图不是参数空间 `p` 时抛出。
        """
        if self.kind != "p":
            raise TypeError("Only parameter variables provide default().")
        ops = self._ops
        if self._defaults is None:
            row = ops.reshape(ops.zeros((self.total_size,)), (1, self.total_size))
        else:
            row = ops.array(cast(ArrayT, self._defaults), (1, self.total_size))
        return _tile_rows(ops, row, self.batch_size)


def _require_shape(
    ops: type[RuntimeOps[ArrayT]],
    value: object,
    expected: tuple[int, ...],
    label: str,
) -> None:
    """校验值的形状；NumPy 后端精确匹配，其余后端按元素总数匹配。"""
    if _uses_numpy_ops(ops):
        array = np.asarray(value)
        if array.shape != expected:
            raise ValueError(
                f"expected {label} with shape {expected}, got {array.shape}"
            )
        return
    host = _host_array(value)
    if host is not None:
        if host.shape != expected:
            raise ValueError(
                f"expected {label} with shape {expected}, got {host.shape}"
            )
        return
    expected_size = prod(expected)
    actual = ops.size(cast(ArrayT, value))
    if actual != expected_size:
        raise ValueError(
            f"expected {label} with shape {expected} ({expected_size} values), "
            f"got {actual}"
        )


def _check_step_time(
    ops: type[RuntimeOps[ArrayT]], value: object, batch_size: int
) -> None:
    """校验一步函数时间接受共享标量或逐行 `(B, 1)`。"""
    if _uses_numpy_ops(ops):
        array = np.asarray(value)
        if array.ndim == 0 or array.shape == (batch_size, 1):
            return
        raise ValueError(
            f"batch runtime time t0 must be a shared scalar or ({batch_size}, 1), "
            f"got {array.shape}"
        )
    host = _host_array(value)
    if host is not None:
        if host.ndim == 0 or host.shape == (batch_size, 1):
            return
        raise ValueError(
            f"batch runtime time t0 must be a shared scalar or ({batch_size}, 1), "
            f"got {host.shape}"
        )
    size = ops.size(cast(ArrayT, value))
    if size not in (1, batch_size):
        raise ValueError(
            f"batch runtime time t0 must be a shared scalar or ({batch_size}, 1)"
        )


def _normalize_rows(
    ops: type[RuntimeOps[ArrayT]],
    value: object,
    width: int,
    batch_size: int,
    label: str,
) -> ArrayT:
    """把 `(width,)` 共享行或 `(B, width)` 逐行值规范为逐行矩阵。

    Args:
        ops: 后端数组操作。
        value: 共享行或逐行矩阵。
        width: 单行标量数。
        batch_size: 批量大小。
        label: 错误信息中的变量名。

    Returns:
        形状为 `(batch_size, width)` 的后端矩阵。

    Raises:
        ValueError: 值与两种可接受形状都不匹配时抛出。
    """
    expected = (batch_size, width)
    if _uses_numpy_ops(ops):
        array = np.asarray(value, dtype=np.float64)
        if array.shape == expected:
            return cast(ArrayT, array)
        if array.shape == (width,):
            return cast(ArrayT, np.tile(array.reshape((1, width)), (batch_size, 1)))
        raise ValueError(f"expected {label} with shape {expected}, got {array.shape}")
    host = _host_array(value)
    if host is not None:
        if host.shape == expected:
            return ops.array(cast(BatchValue[ArrayT], value), expected)
        if host.shape == (width,):
            row = ops.array(cast(BatchValue[ArrayT], value), (1, width))
            return _tile_rows(ops, row, batch_size)
        raise ValueError(f"expected {label} with shape {expected}, got {host.shape}")
    size = ops.size(cast(ArrayT, value))
    if size == batch_size * width:
        return ops.reshape(cast(ArrayT, value), expected)
    if size == width:
        row = ops.reshape(cast(ArrayT, value), (1, width))
        return _tile_rows(ops, row, batch_size)
    raise ValueError(f"expected {label} with shape {expected}")


def _normalize_duration(
    ops: type[RuntimeOps[ArrayT]],
    value: object,
    batch_size: int,
) -> ArrayT:
    """把标量或 `(B, 1)` 时长规范为 `(B, 1)` 逐行时长。

    Args:
        ops: 后端数组操作。
        value: 共享标量或 `(batch_size, 1)` 时长。
        batch_size: 批量大小。

    Returns:
        形状为 `(batch_size, 1)` 的后端时长矩阵。

    Raises:
        ValueError: 值既不是共享标量也不是 `(B, 1)` 时抛出。
    """
    if _uses_numpy_ops(ops):
        array = np.asarray(value, dtype=np.float64)
        if array.ndim == 0:
            return cast(ArrayT, np.full((batch_size, 1), float(array)))
        _flow_duration_shape(array, batch_size)
        return cast(ArrayT, array)
    host = _host_array(value)
    if host is not None:
        if host.ndim == 0:
            row = ops.array(cast(BatchValue[ArrayT], value), (1, 1))
            return _tile_rows(ops, row, batch_size)
        _flow_duration_shape(host, batch_size)
        return ops.array(cast(BatchValue[ArrayT], value), (batch_size, 1))
    size = ops.size(cast(ArrayT, value))
    if size == 1:
        row = ops.array(cast(ArrayT, value), (1, 1))
        return _tile_rows(ops, row, batch_size)
    if size == batch_size:
        return ops.reshape(cast(ArrayT, value), (batch_size, 1))
    raise ValueError(f"batch flow duration must have shape ({batch_size}, 1)")


def _shared_time_scalar(value: object) -> None:
    """校验批量运行时时间是 0 维共享标量。

    Args:
        value: 待校验的时间值。

    Raises:
        ValueError: 值不是 0 维标量时抛出。
    """
    if np.asarray(value).ndim != 0:
        raise ValueError("batch runtime time t0 must be a shared scalar")


def _flow_start_shape(value: object, batch_size: int) -> None:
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


def _flow_duration_shape(value: object, batch_size: int) -> None:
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


def _check_flow_time(
    ops: type[RuntimeOps[ArrayT]], value: object, batch_size: int
) -> None:
    """校验可变时长流的起点时间接受共享标量或逐行 `(B, 1)`。"""
    if _uses_numpy_ops(ops):
        _flow_start_shape(value, batch_size)
        return
    host = _host_array(value)
    if host is not None:
        _flow_start_shape(host, batch_size)
        return
    size = ops.size(cast(ArrayT, value))
    if size not in (1, batch_size):
        raise ValueError(f"batch flow t0 must be a shared scalar or ({batch_size}, 1)")


@dataclass(frozen=True)
class _BatchStep(Generic[ArrayT]):
    """批量连续动力学与输出的形状检查包装。"""

    function: StepFn[ArrayT]
    batch_size: int
    dimensions: tuple[int, int, int, int, int, int, int]
    ops: type[RuntimeOps[ArrayT]]

    def __call__(
        self,
        t0: float | RuntimeInput[ArrayT],
        x0: RuntimeInput[ArrayT],
        xd0: RuntimeInput[ArrayT],
        u: RuntimeInput[ArrayT],
        p: RuntimeInput[ArrayT],
    ) -> ContinuousResult[ArrayT]:
        """校验批量输入与共享时间，逐样本调用标量动力学并按批轴合并四类结果。"""
        nx, nxd, nu, np_, nx_dot, ny, ne = self.dimensions
        _check_step_time(self.ops, t0, self.batch_size)
        _require_shape(self.ops, x0, (self.batch_size, nx), "x0")
        _require_shape(self.ops, xd0, (self.batch_size, nxd), "xd0")
        u_values = _normalize_rows(self.ops, u, nu, self.batch_size, "u")
        p_values = _normalize_rows(self.ops, p, np_, self.batch_size, "p")
        result = self.function(t0, x0, xd0, u_values, p_values)
        _require_shape(self.ops, result.xdot, (self.batch_size, nx_dot), "xdot")
        _require_shape(self.ops, result.xd_next, (self.batch_size, nxd), "xd_next")
        _require_shape(self.ops, result.y, (self.batch_size, ny), "y")
        _require_shape(self.ops, result.effects, (self.batch_size, ne), "effects")
        return result


@dataclass(frozen=True)
class _BatchDiscrete(Generic[ArrayT]):
    """批量一步离散更新的形状检查包装。"""

    function: DiscreteFn[ArrayT]
    batch_size: int
    dimensions: tuple[int, int, int, int, int, int, int]
    ops: type[RuntimeOps[ArrayT]]

    def __call__(
        self,
        t0: float | RuntimeInput[ArrayT],
        x0: RuntimeInput[ArrayT],
        xd0: RuntimeInput[ArrayT],
        u: RuntimeInput[ArrayT],
        p: RuntimeInput[ArrayT],
    ) -> DiscreteResult[ArrayT]:
        """校验固定批大小并逐样本推进同一步长，按批轴返回状态、输出与效应。"""
        nx, nxd, nu, np_, _nx_dot, ny, ne = self.dimensions
        _check_step_time(self.ops, t0, self.batch_size)
        _require_shape(self.ops, x0, (self.batch_size, nx), "x0")
        _require_shape(self.ops, xd0, (self.batch_size, nxd), "xd0")
        u_values = _normalize_rows(self.ops, u, nu, self.batch_size, "u")
        p_values = _normalize_rows(self.ops, p, np_, self.batch_size, "p")
        result = self.function(t0, x0, xd0, u_values, p_values)
        _require_shape(self.ops, result.x_next, (self.batch_size, nx), "x_next")
        _require_shape(self.ops, result.xd_next, (self.batch_size, nxd), "xd_next")
        _require_shape(self.ops, result.y, (self.batch_size, ny), "y")
        _require_shape(self.ops, result.effects, (self.batch_size, ne), "effects")
        return result


@dataclass(frozen=True)
class _BatchArrayFunction(Generic[ArrayT]):
    """单数组返回函数的批量形状检查，供约束和纯观测共用。"""

    function: ConstrainFn[ArrayT]
    batch_size: int
    dimensions: tuple[int, int, int, int, int, int, int]
    ops: type[RuntimeOps[ArrayT]]
    output_size: int
    label: str

    def __call__(
        self,
        t0: float | RuntimeInput[ArrayT],
        x0: RuntimeInput[ArrayT],
        xd0: RuntimeInput[ArrayT],
        u: RuntimeInput[ArrayT],
        p: RuntimeInput[ArrayT],
    ) -> ArrayT:
        """校验并拆分批量输入，执行逐样本单数组入口后按批轴合并。"""
        nx, nxd, nu, np_, _nx_dot, _ny, _ne = self.dimensions
        _check_step_time(self.ops, t0, self.batch_size)
        _require_shape(self.ops, x0, (self.batch_size, nx), "x0")
        _require_shape(self.ops, xd0, (self.batch_size, nxd), "xd0")
        u_values = _normalize_rows(self.ops, u, nu, self.batch_size, "u")
        p_values = _normalize_rows(self.ops, p, np_, self.batch_size, "p")
        result = self.function(t0, x0, xd0, u_values, p_values)
        _require_shape(
            self.ops, result, (self.batch_size, self.output_size), self.label
        )
        return result


@dataclass(frozen=True)
class _BatchFlow(Generic[ArrayT]):
    """按行推进可变时长物理流，并校验批量形状。

    起点时间与时长都接受共享标量或逐行 `(B, 1)`；标量时长会被广播成逐行
    时长后交给后端函数。native 目标在生成图调用前按行选取起点，本层只负责
    形状与前缀校验。
    """

    function: FlowFn[ArrayT]
    batch_size: int
    dimensions: tuple[int, int, int, int, int, int, int]
    ops: type[RuntimeOps[ArrayT]]

    def __call__(
        self,
        t0: float | RuntimeInput[ArrayT],
        x0: RuntimeInput[ArrayT],
        xd0: RuntimeInput[ArrayT],
        u: RuntimeInput[ArrayT],
        p: RuntimeInput[ArrayT],
        duration_s: float | RuntimeInput[ArrayT],
    ) -> ArrayT:
        """按共享或逐样本时长推进批量连续状态，保持输出的固定批轴。"""
        nx, nxd, nu, np_, _nx_dot, _ny, _ne = self.dimensions
        _check_flow_time(self.ops, t0, self.batch_size)
        _require_shape(self.ops, x0, (self.batch_size, nx), "x0")
        _require_shape(self.ops, xd0, (self.batch_size, nxd), "xd0")
        u_values = _normalize_rows(self.ops, u, nu, self.batch_size, "u")
        p_values = _normalize_rows(self.ops, p, np_, self.batch_size, "p")
        duration = _normalize_duration(self.ops, duration_s, self.batch_size)
        result = self.function(t0, x0, xd0, u_values, p_values, duration)
        _require_shape(self.ops, result, (self.batch_size, nx), "flow result")
        return result


@dataclass(frozen=True)
class BatchModel(Generic[ArrayT]):
    """由固定批量大小的后端函数执行的模型视图。

    每次函数调用都接收批量矩阵，首维必须等于 `batch_size`；`x`、`xd` 逐行，
    `u`、`p` 可共享或逐行，`t0` 与流时长可共享标量或逐行 `(B, 1)`。native
    目标保持逐行 C ABI。
    """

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

    @property
    def batch_size(self) -> int:
        """返回 native 目标中固定的批量大小。"""
        size = self.target_program.description.batch_size
        if size is None:
            raise ValueError("Batch target has no batch size")
        return size

    x: BatchVariableView[ArrayT] = field(init=False)
    """连续状态的批量变量视图。"""
    xdot: BatchVariableView[ArrayT] = field(init=False)
    """状态导数的批量变量视图。"""
    xd: BatchVariableView[ArrayT] = field(init=False)
    """离散状态的批量变量视图。"""
    u: BatchVariableView[ArrayT] = field(init=False)
    """输入的批量变量视图。"""
    p: BatchVariableView[ArrayT] = field(init=False)
    """参数的批量变量视图，缺失值由参数默认值填充。"""
    y: BatchVariableView[ArrayT] = field(init=False)
    """输出的批量变量视图。"""
    effects: BatchVariableView[ArrayT] = field(init=False)
    """效应量的批量变量视图。"""

    def __post_init__(self) -> None:
        """核对批大小与执行提供者，再为本模型实例建立批量变量视图和函数适配。"""
        if not isinstance(self.backend, BackendRuntime):
            raise TypeError("BatchModel requires a BackendRuntime provider")
        if self.batch_size < 1:
            raise ValueError("BatchModel.batch_size must be at least 1")
        kind = self.target_program.description.kind
        if kind not in (TargetKind.NATIVE_BATCH,):
            raise ValueError("BatchModel requires native batch provenance")
        if self.target_program.description.batch_size != self.batch_size:
            raise ValueError(
                "BatchModel provenance batch_size must match the view batch_size"
            )
        if kind is TargetKind.NATIVE_BATCH and self.backend.name != "numpy":
            raise ValueError("native BatchModel requires the NumPy runtime backend")
        ops = self.backend.runtime_factory()
        default_p = (
            self.functions.default_p_fn()
            if self.functions.default_p_fn is not None
            else None
        )
        state_defaults = _resolve_defaults(
            self.program.plan.state_defaults, self.program.assets
        )
        discrete_state_defaults = _resolve_defaults(
            self.program.plan.discrete_state_defaults, self.program.assets
        )
        for name in ("x", "xdot", "xd", "u", "p", "y", "effects"):
            space = self.description.spaces.get(name)
            if space is None:
                raise RuntimeError(f"compiled batch model missing {name!r} space")
            view_defaults: NumpyArray | ArrayT | None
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
            view: BatchVariableView[ArrayT] = BatchVariableView(
                infos=space.infos,
                total_size=space.total_size,
                batch_size=self.batch_size,
                kind=space.kind,
                _defaults=view_defaults,
                backend=ops,
            )
            object.__setattr__(self, name, view)

    @property
    def optimization(self) -> OptimizationReport:
        """返回与单样本布局相同的只读依赖裁切报告。"""
        return _optimization_report(
            self.program.plan, enabled=self.options.prune_unused
        )

    @property
    def dt(self) -> float:
        """返回离散化步长，单位为秒。"""
        return self.settings.dt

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

    def to_numpy(self, value: BatchValue[ArrayT], *, copy: bool = True) -> NumpyArray:
        """把批量后端值转换为宿主 NumPy 数组，保留其形状。

        Args:
            value: 后端数组、宿主序列或数值标量。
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
            "backend_options": dict(self.backend.options),
            "target": self.target_program.description.kind.value,
            "dt": self.dt,
            "n_x": self.n_x,
            "n_u": self.n_u,
            "n_y": self.n_y,
            "n_e": self.n_e,
            "execution_order": list(self.description.execution_order),
            "artifact_key": self.artifact.key if self.artifact is not None else None,
            "batch_size": self.batch_size,
        }

    def _dimensions(self) -> tuple[int, int, int, int, int, int, int]:
        """返回各空间的单实例维度，供函数包装校验使用。"""
        return (
            self.n_x,
            self.n_xd,
            self.n_u,
            self.n_p,
            self.n_xdot,
            self.n_y,
            self.n_e,
        )

    @property
    def continuous_fn(self) -> StepFn[ArrayT]:
        """返回检查 batch 输入形状后的连续动力学与输出函数。"""
        return cast(
            StepFn[ArrayT],
            _BatchStep(
                self.functions.continuous_fn,
                self.batch_size,
                self._dimensions(),
                self.backend.runtime_factory(),
            ),
        )

    @property
    def discrete_fn(self) -> DiscreteFn[ArrayT]:
        """返回检查 batch 输入形状后执行一步更新的函数。

        Raises:
            RuntimeError: 批量模块没有离散函数时抛出。
        """
        function = self.functions.discrete_fn
        if function is None:
            raise RuntimeError("Batch program has no discrete_fn")
        return cast(
            DiscreteFn[ArrayT],
            _BatchDiscrete(
                function,
                self.batch_size,
                self._dimensions(),
                self.backend.runtime_factory(),
            ),
        )

    @property
    def observe_fn(self) -> ObserveFn[ArrayT]:
        """返回检查 batch 输入形状后执行纯观测的函数。

        Raises:
            RuntimeError: 批量模块没有纯观测函数时抛出。
        """
        function = self.functions.observe_fn
        if function is None:
            raise RuntimeError("Batch program has no observe_fn")
        return cast(
            ObserveFn[ArrayT],
            _BatchArrayFunction(
                function,
                self.batch_size,
                self._dimensions(),
                self.backend.runtime_factory(),
                self.n_y,
                "observe result",
            ),
        )

    @property
    def constrain_fn(self) -> ConstrainFn[ArrayT]:
        """返回检查 batch 输入形状后执行状态约束的函数。

        Raises:
            RuntimeError: 批量模块没有约束函数时抛出。
        """
        function = self.functions.constrain_fn
        if function is None:
            raise RuntimeError("Batch program has no constrain_fn")
        return cast(
            ConstrainFn[ArrayT],
            _BatchArrayFunction(
                function,
                self.batch_size,
                self._dimensions(),
                self.backend.runtime_factory(),
                self.n_x,
                "constrain result",
            ),
        )

    @property
    def flow_fn(self) -> FlowFn[ArrayT]:
        """返回检查 batch 形状后推进可变时长物理流的函数。

        Raises:
            RuntimeError: 批量模块没有流函数时抛出。
        """
        function = self.functions.flow_fn
        if function is None:
            raise RuntimeError("Batch program has no flow_fn")
        return cast(
            FlowFn[ArrayT],
            _BatchFlow(
                function,
                self.batch_size,
                self._dimensions(),
                self.backend.runtime_factory(),
            ),
        )
