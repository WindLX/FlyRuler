"""用户可见的声明函数。

在 `@fr.block` / `@fr.system` 函数体内可用的全部声明函数。所有声明
通过 Rust thread-local `CURRENT_BUILDER` 取得当前 builder，直接写入
Rust `PyIrBuilder`，不需要 Python 侧 IR 聚合。

- 在 system 作用域中，`fr.input` 声明系统根输入端口。
- 在 block 作用域中，`fr.input` 声明组件输入端口，`fr.state` /
  `fr.dstate` / `fr.param` 声明组件的状态与参数。
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Literal

import numpy as np

from .._core import (
    PySignal,
    _fr_connect,
    _fr_constrain,
    _fr_dstate,
    _fr_dynamics,
    _fr_effects,
    _fr_input,
    _fr_jacobian,
    _fr_next_step,
    _fr_output,
    _fr_param,
    _fr_state,
    _fr_system_output,
    _get_current_builder,
    expr,
)
from ..basic import Dimension, DType, ManifoldType
from ..payloads import PAYLOADS
from .shape import DeclValue, as_signal, infer_dim, infer_dtype, normalize_dim

# ---------------------------------------------------------------------------
# 端口声明
# ---------------------------------------------------------------------------


def _externalize_state_default(
    value: DeclValue | None,
    *,
    name: str,
    path: str,
    dim: tuple[int, ...],
    kind: str,
) -> object | None:
    """校验状态初值形状并按参数默认值相同的载荷边界保存。"""
    if value is None:
        return None
    if isinstance(value, PySignal):
        raise TypeError(f"fr.{name} default must be a numeric constant, not a Signal")
    try:
        array = np.asarray(value)
    except (TypeError, ValueError) as error:
        raise TypeError(
            f"fr.{name} default must be a regular numeric array without ragged shapes"
        ) from error
    if array.dtype.kind not in "biuf":
        raise TypeError(f"fr.{name} default must contain numeric values")
    if array.ndim > 2:
        raise TypeError("state defaults support only scalar/vector/matrix values")
    value_dim = tuple(int(size) for size in array.shape) or (1,)
    if value_dim != dim:
        raise ValueError(
            f"fr.{name} default for {path!r} has shape {value_dim}, expected {dim}"
        )
    return PAYLOADS.externalize(value, kind=kind, path=path, role="default")


def input(
    name: str,
    dim: Dimension,
    *,
    dtype: DType = "Float",
    unit: str = "",
    description: str = "",
) -> PySignal:
    """声明输入端口，作用域决定它是系统根输入还是组件输入。

    Args:
        name: 端口名称。
        dim: 端口维度，单 int 或 int 的 list/tuple。
        dtype: 数据类型，默认 `"Float"`。
        unit: 单位文本，默认空字符串。
        description: 说明文本，默认空字符串。

    Returns:
        PySignal: 可作为下接线源或表达式的输入信号。
    """
    return _fr_input(
        name, normalize_dim(dim), dtype=dtype, unit=unit, description=description
    )


def state(
    name: str,
    dim: Dimension,
    *,
    default: DeclValue | None = None,
    dtype: DType = "Float",
    unit: str = "",
    description: str = "",
    manifold: ManifoldType = "Euclidean",
) -> PySignal:
    """声明连续状态端口，仅可在 `@fr.block` 函数体内使用。

    Args:
        name: 状态名称，在同一块内唯一。
        dim: 状态维度，单 int 或 int 的 list/tuple。
        default: 可选数值常量初值，形状必须与 `dim` 对应。
        dtype: 数据类型，默认 `"Float"`。
        unit: 单位文本，默认空字符串。
        description: 说明文本，默认空字符串。
        manifold: 状态流形，默认 `"Euclidean"`。

    Returns:
        PySignal: 作为 `fr.dynamics` 键与表达式的状态信号。
    """
    normalized_dim = normalize_dim(dim)
    builder = _get_current_builder()
    block_path = builder.scope_path
    path = f"{block_path}::{name}"
    stored_default = _externalize_state_default(
        default,
        name="state",
        path=path,
        dim=normalized_dim,
        kind="state",
    )
    return _fr_state(
        name,
        normalized_dim,
        default_value=stored_default,
        manifold=manifold,
        dtype=dtype,
        unit=unit,
        description=description,
    )


def dstate(
    name: str,
    dim: Dimension,
    *,
    default: DeclValue | None = None,
    dtype: DType = "Float",
    unit: str = "",
    description: str = "",
) -> PySignal:
    """声明离散状态端口，仅可在 `@fr.block` 函数体内使用。

    Args:
        name: 状态名称，在同一块内唯一。
        dim: 状态维度，单 int 或 int 的 list/tuple。
        default: 可选数值常量初值，形状必须与 `dim` 对应。
        dtype: 数据类型，默认 `"Float"`。
        unit: 单位文本，默认空字符串。
        description: 说明文本，默认空字符串。

    Returns:
        PySignal: 作为 `fr.next_step` 键与表达式的离散状态信号。
    """
    normalized_dim = normalize_dim(dim)
    builder = _get_current_builder()
    block_path = builder.scope_path
    path = f"{block_path}::{name}"
    stored_default = _externalize_state_default(
        default,
        name="dstate",
        path=path,
        dim=normalized_dim,
        kind="dstate",
    )
    return _fr_dstate(
        name,
        normalized_dim,
        default_value=stored_default,
        dtype=dtype,
        unit=unit,
        description=description,
    )


def param(
    name: str,
    dim: Dimension | None = None,
    *,
    default: DeclValue | None = None,
    dtype: DType = "Float",
    unit: str = "",
    description: str = "",
) -> PySignal:
    """声明参数端口，仅可在 `@fr.block` 函数体内使用。

    Args:
        name: 参数名称，在同一块内唯一。
        dim: 参数维度；省略时从 `default` 推断，默认 `None`。
        default: 参数默认值；与 `dim` 至少提供一个，默认 `None`。
        dtype: 数据类型，默认 `"Float"`。
        unit: 单位文本，默认空字符串。
        description: 说明文本，默认空字符串。

    Returns:
        PySignal: 引用该参数的信号。

    Raises:
        TypeError: `dim` 与 `default` 同时省略时抛出。
    """
    if dim is None:
        if default is None:
            msg = "fr.param requires either dim or default to infer dimension"
            raise TypeError(msg)
        dim = infer_dim(default)
    else:
        dim = normalize_dim(dim)

    builder = _get_current_builder()
    block_path = builder.scope_path
    path = f"{block_path}::{name}"
    stored_default = (
        PAYLOADS.externalize(default, kind="param", path=path, role="default")
        if default is not None
        else None
    )

    return _fr_param(
        name,
        dim,
        default_value=stored_default,
        dtype=dtype,
        unit=unit,
        description=description,
    )


# ---------------------------------------------------------------------------
# 输出声明
# ---------------------------------------------------------------------------


def output(
    name: str,
    value: DeclValue,
    *,
    dim: Dimension | None = None,
    dtype: DType | None = None,
    unit: str = "",
    description: str = "",
) -> PySignal:
    """声明组件输出值，直接写入当前块的 builder。

    Args:
        name: 输出名称。
        value: 输出表达式或字面量。
        dim: 输出维度；省略时从 `value` 推断，默认 `None`。
        dtype: 数据类型；省略时从 `value` 推断，默认 `None`。
        unit: 单位文本，默认空字符串。
        description: 说明文本，默认空字符串。

    Returns:
        PySignal: 写入 builder 后的输出信号。

    Examples:
        ```python
        fr.output("y", u)
        fr.output("z", x + u, dim=(1,))
        ```
    """
    sig = as_signal(value)
    dim = infer_dim(sig) if dim is None else normalize_dim(dim)
    if dtype is None:
        dtype = infer_dtype(sig)

    return _fr_output(
        name, sig, dim=dim, dtype=dtype, unit=unit, description=description
    )


# ---------------------------------------------------------------------------
# 语义构造函数 — 直接写入 builder，返回 None
# ---------------------------------------------------------------------------


def effects(**items: DeclValue) -> None:
    """声明按仿真步求值并记录的表达式，块内与系统内均可使用。

    Args:
        items: 关键字参数，名称到表达式值的映射。

    Note:
        块内声明的路径为 `<block>::<name>`，系统内为 `<system>::<name>`；
        系统 effect 会降为 synthetic Effect Block 参与调度。

    Examples:
        ```python
        fr.effects(energy=0.5 * m * v**2, speed=v)
        ```
    """
    _fr_effects({name: as_signal(value) for name, value in items.items()})


def jacobian(*, output: PySignal, wrt: PySignal, name: str | None = None) -> PySignal:
    """声明系统级 Jacobian，仅可在 `@fr.system` 函数体内使用。

    Args:
        output: 求导的输出信号。
        wrt: 输出依赖链上的物理信号，作为独立求导变量。
        name: 可选的 Jacobian 名称，默认 `None`。

    Returns:
        PySignal: 表示该 Jacobian 的信号。

    Note:
        查询延迟到完整 SystemIR 可用时求值。Euclidean 信号使用存储坐标，
        SO3 信号使用与 RKMK 积分器一致的右平凡化切空间约定。
        output 与 wrt 必须有公开物理路径，不能直接传入切片或其他临时表达式。
        wrt 可以是输入、状态、参数，或被输出实际消费的物理输出及其直接导出。
        旁路拼接、切片或重复计算得到的导出量，即使数值相同，也不自动成为
        求导节点；不在依赖链上时编译器报 jacobian_no_dependency。
    """
    return _fr_jacobian(output, wrt, name=name)


def dynamics(items: Mapping[PySignal, DeclValue]) -> None:
    """声明连续动力学映射，仅可在 `@fr.block` 函数体内使用。

    Args:
        items: `{状态信号: 右侧表达式}` 映射，键必须是 `fr.state` 的返回值。

    Examples:
        ```python
        fr.dynamics({x: -k * x, v: a})
        ```
    """
    _fr_dynamics({state_sig: as_signal(value) for state_sig, value in items.items()})


def next_step(
    items: Mapping[PySignal, DeclValue], *, sample_at: Literal["start", "end"] = "end"
) -> None:
    """声明离散状态更新映射，仅可在 `@fr.block` 函数体内使用。

    Args:
        items: `{离散状态信号: 下一时刻取值}` 映射，键必须是 `fr.dstate` 的返回值。
        sample_at: 候选在步初或步末求值，默认步末。均读旧离散状态，积分后同时提交。
            不改变 continuous_fn 的即时求值或 discrete_fn 的端点、提交前输出。

    Examples:
        ```python
        fr.next_step({counter: counter + 1})  # 默认步末采样
        fr.next_step({history: acceleration}, sample_at="start")
        ```
    """
    _fr_next_step(
        {dstate_sig: as_signal(value) for dstate_sig, value in items.items()},
        sample_at=sample_at,
    )


def constrain(items: Mapping[PySignal, DeclValue]) -> None:
    """声明状态约束映射，仅可在 `@fr.block` 函数体内使用。

    约束在积分后应用，把状态值替换为约束表达式的结果。

    Args:
        items: `{状态信号: 约束表达式}` 映射，键必须是 `fr.state` 的返回值。

    Examples:
        ```python
        fr.constrain({q: q / fr.math.norm(q)})
        ```
    """
    _fr_constrain({state_sig: as_signal(value) for state_sig, value in items.items()})


# ---------------------------------------------------------------------------
# 系统输出 — 直接声明
# ---------------------------------------------------------------------------


def export(**items: DeclValue) -> None:
    """声明系统输出端口，仅可在 `@fr.system` 函数体内使用。

    Args:
        items: 关键字参数，输出名称到输出表达式的映射。

    Raises:
        RuntimeError: 不在 `@fr.system` 作用域内调用时抛出。

    Note:
        返回 `None`，系统函数体不需要 `return` 输出字典。

    Examples:
        ```python
        @fr.system
        def MySystem():
            u = fr.input("u", (1,))
            plant = MyBlock(name="plant")
            fr.connect(u, plant.u)
            fr.export(y=plant.y)
            fr.export(err=ref - plant.y)
        ```
    """
    builder = _get_current_builder()
    if builder.scope_kind not in ("system", "subsystem"):
        raise RuntimeError("fr.export(...) is only valid inside an @fr.system body.")

    for name, value in items.items():
        sig = as_signal(value)
        _fr_system_output(
            name,
            sig,
            dim=sig.dim,
            dtype=sig.dtype,
            unit=sig.unit,
            description=sig.description,
        )


# ---------------------------------------------------------------------------
# connect — 连接两个端口
# ---------------------------------------------------------------------------


def connect(src: PySignal, dst: PySignal) -> None:
    """把源信号连接到目标端口，仅可在系统作用域内使用。

    Args:
        src: 源信号，可以是系统输入、组件输出或表达式。
        dst: 目标端口，必须是组件输入端口。

    Note:
        也可以使用 `>>` 操作符，例如 `u >> plant.u`。

    Examples:
        ```python
        fr.connect(u, plant.u)
        fr.connect(plant1.y, plant2.u)
        ```
    """
    _fr_connect(src, dst)


def time() -> PySignal:
    """取得当前求值时刻，积分阶段使用该阶段的绝对时间。

    Returns:
        以秒为单位的标量信号，不占用外部输入布局。
    """
    return expr("time")
