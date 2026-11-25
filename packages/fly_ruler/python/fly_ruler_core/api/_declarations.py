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
from typing import Literal, cast

from fly_ruler_core._core import (
    PySignal,
    _fr_connect,
    _fr_constrain,
    _fr_dstate,
    _fr_dynamics,
    _fr_effect,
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
from fly_ruler_core.model.types import Dimension, DType, ManifoldType

from ._assets import _externalize
from ._values import _as_signal, _normalize_default, _normalize_dim
from .types import ExpressionValue, NumericValue

# ---------------------------------------------------------------------------
# 端口声明
# ---------------------------------------------------------------------------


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

    Raises:
        TypeError: 维度不是零至二维非负整数，或包含 bool、浮点、字符串。
        ValueError: 名称或当前 builder 作用域不允许该声明。

    """
    return _fr_input(
        name, _normalize_dim(dim), dtype=dtype, unit=unit, description=description
    )


def state(
    name: str,
    dim: Dimension,
    *,
    default: NumericValue | None = None,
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

    Raises:
        TypeError: 维度含非整数，或数值输入的类型、秩、序列结构不受支持。
        ValueError: 名称、作用域或显式形状与声明内容不一致。

    Note:
        矩阵状态不提供 sparse 声明或返回信号的稀疏结构设置接口。
        default 只定义初值，其中的零不定义结构零；载荷托管不改变此语义。
    """
    normalized_dim = _normalize_dim(dim)
    builder = _get_current_builder()
    block_path = builder.scope_path
    path = f"{block_path}::{name}"
    normalized_default: object = default
    if default is not None:
        normalized_default, normalized_dim = _normalize_default(
            default, declaration="fr.state", dim=normalized_dim
        )
    stored_default = _externalize(
        normalized_default, kind="state", path=path, role="default"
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
    default: NumericValue | None = None,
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

    Raises:
        TypeError: 维度含非整数，或数值输入的类型、秩、序列结构不受支持。
        ValueError: 名称、作用域或显式形状与声明内容不一致。

    Note:
        矩阵状态不提供 sparse 声明或返回信号的稀疏结构设置接口。
        default 只定义初值，其中的零不定义结构零；载荷托管不改变此语义。
    """
    normalized_dim = _normalize_dim(dim)
    builder = _get_current_builder()
    block_path = builder.scope_path
    path = f"{block_path}::{name}"
    normalized_default: object = default
    if default is not None:
        normalized_default, normalized_dim = _normalize_default(
            default, declaration="fr.dstate", dim=normalized_dim
        )
    stored_default = _externalize(
        normalized_default, kind="dstate", path=path, role="default"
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
    default: NumericValue | None = None,
    dtype: DType = "Float",
    unit: str = "",
    description: str = "",
) -> PySignal:
    """声明参数端口，仅可在 `@fr.block` 函数体内使用。

    Args:
        name: 参数名称，在同一块内唯一。
        dim: 参数维度；省略时从 `default` 推断，默认 `None`。
        default: 数值默认值；与 `dim` 至少提供一个，显式维度必须匹配其形状。
        dtype: 数据类型，默认 `"Float"`。
        unit: 单位文本，默认空字符串。
        description: 说明文本，默认空字符串。

    Returns:
        PySignal: 引用该参数的信号。

    Raises:
        TypeError: 缺少维度与默认值，或默认值不是规则的标量/向量/矩阵数值。
        ValueError: 默认值形状与显式 `dim` 不匹配。

    Note:
        矩阵参数不提供 sparse 声明或返回信号的稀疏结构设置接口。
        default 只定义默认数值，其中的零不定义结构零；载荷托管不改变此语义。
    """
    dim = _normalize_dim(dim) if dim is not None else None
    normalized_default: object = default
    if default is not None:
        normalized_default, dim = _normalize_default(
            default, declaration="fr.param", dim=dim
        )
    elif dim is None:
        raise TypeError("fr.param requires either dim or default to infer dimension")

    builder = _get_current_builder()
    block_path = builder.scope_path
    path = f"{block_path}::{name}"
    stored_default = _externalize(
        normalized_default, kind="param", path=path, role="default"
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
    value: ExpressionValue,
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

    Raises:
        TypeError: 维度含非整数，或数值输入的类型、秩、序列结构不受支持。
        ValueError: 名称或当前 builder 作用域不允许该声明。

    Examples:
        ```python
        fr.output("y", u)
        fr.output("z", x + u, dim=(1,))
        ```
    """
    sig = _as_signal(value)
    dim = tuple(sig.dim) if dim is None else _normalize_dim(dim)
    if dtype is None:
        dtype = cast(DType, sig.dtype)

    return _fr_output(
        name, sig, dim=dim, dtype=dtype, unit=unit, description=description
    )


# ---------------------------------------------------------------------------
# 语义构造函数 — 直接写入 builder，返回 None
# ---------------------------------------------------------------------------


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


def dynamics(items: Mapping[PySignal, ExpressionValue]) -> None:
    """声明连续动力学映射，仅可在 `@fr.block` 函数体内使用。

    Args:
        items: `{状态信号: 右侧表达式}` 映射，键必须是 `fr.state` 的返回值。

    Examples:
        ```python
        fr.dynamics({x: -k * x, v: a})
        ```
    """
    _fr_dynamics({state_sig: _as_signal(value) for state_sig, value in items.items()})


def next_step(
    items: Mapping[PySignal, ExpressionValue],
    *,
    sample_at: Literal["start", "end"] = "end",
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
        {dstate_sig: _as_signal(value) for dstate_sig, value in items.items()},
        sample_at=sample_at,
    )


def constrain(items: Mapping[PySignal, ExpressionValue]) -> None:
    """声明状态约束映射，仅可在 `@fr.block` 函数体内使用。

    约束在积分后应用，把状态值替换为约束表达式的结果。

    Args:
        items: `{状态信号: 约束表达式}` 映射，键必须是 `fr.state` 的返回值。

    Examples:
        ```python
        fr.constrain({q: q / fr.math.norm(q)})
        ```
    """
    _fr_constrain({state_sig: _as_signal(value) for state_sig, value in items.items()})


def effect(
    name: str,
    value: ExpressionValue,
    *,
    unit: str = "",
    description: str = "",
    dim: Dimension | None = None,
    dtype: DType | None = None,
    group: str = "default",
) -> None:
    """声明带元数据的持久诊断量，块、系统与嵌套系统内均可使用。

    Args:
        name: 当前作用域内唯一的诊断名，不含路径分隔符。
        value: 每次连续或离散求值时观察的表达式，不创建连接端口。
        unit: 单位文本，例如 m/s 或 J；默认不标注单位。
        description: 诊断量的含义。
        dim: 可选形状断言；省略时使用表达式形状，不做广播或 reshape。
        dtype: 可选逻辑类型断言（Float/Bool），不转换表达式或数值缓冲区。
        group: 整树精确匹配的诊断组名，默认为 default，可用点连接多段标识符。

    Raises:
        TypeError: 表达式、形状或元数据字段类型不受支持。
        ValueError: 作用域、名称或组名非法，重复声明，或 dim/dtype 不匹配。

    Note:
        公开路径为声明作用域的 `<path>::<name>`。系统级合成块仅用于调度，
        不进入公开身份。返回 None，不能作为接线源或声明状态更新。
        未被顶层构建选中时，仍校验声明并登记诊断目录，但不保留表达式。

    Examples:
        ```python
        fr.effect("energy", 0.5 * mass * speed**2, unit="J", description="动能")
        ```
    """
    _fr_effect(
        name,
        _as_signal(value),
        unit=unit,
        description=description,
        dim=None if dim is None else _normalize_dim(dim),
        dtype=dtype,
        group=group,
    )


# ---------------------------------------------------------------------------
# 系统输出 — 直接声明
# ---------------------------------------------------------------------------


def export(**items: ExpressionValue) -> None:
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
            plant = MyBlock("plant")
            fr.connect(u, plant.u)
            fr.export(y=plant.y)
            fr.export(err=ref - plant.y)
        ```
    """
    builder = _get_current_builder()
    if builder.scope_kind not in ("system", "subsystem"):
        raise RuntimeError("fr.export(...) is only valid inside an @fr.system body.")

    for name, value in items.items():
        sig = _as_signal(value)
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
