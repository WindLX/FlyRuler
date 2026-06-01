"""
用户可见的声明函数
=================

在 ``@fr.block`` / ``@fr.system`` 函数体内可用的全部声明函数。

作用域感知
----------
所有声明函数都通过 ``current_scope()`` 获取当前追踪作用域，
从而知道应该将端口/连接写入哪个 ``SystemIR`` 或 ``BlockIR``。

- 在 **system 作用域** 中：``fr.input`` 声明系统根输入端口，
  其他声明函数（state/dstate/param 等）不可用。
- 在 **block 作用域** 中：``fr.input`` 声明组件输入端口，
  ``fr.state`` / ``fr.dstate`` / ``fr.param`` 声明组件的状态和参数。

函数清单
--------
端口声明:
  - ``input(name, dim, ...)`` — 声明输入端口
  - ``state(name, dim, ...)`` — 声明连续状态
  - ``dstate(name, dim, ...)`` — 声明离散状态
  - ``param(name, dim, ...)`` — 声明参数（支持 default=）

语义构造:
  - ``output(value, dim, ...)`` — 声明组件输出值
  - ``effects(**items)`` — 构建探针字典
  - ``dynamics(items)`` — 构建连续动力学映射
  - ``next_step(items)`` — 构建离散状态更新映射
  - ``constrain(items)`` — 构建状态约束映射

返回值构造:
  - ``io(**items)`` — 构建组件的 ``IOIR`` 返回值
  - ``outputs(**items)`` — 构建系统的根输出字典

连接:
  - ``connect(src, dst)`` — 连接两个端口
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, cast

from ...basic import Dimension, DType, ManifoldType
from ..ir.expr import Expr, Signal, SignalKind
from ..ir.model import IOIR, ConnectionIR
from ..trace.tracer import as_signal, current_scope

# ---------------------------------------------------------------------------
# 内部通用声明逻辑
# ---------------------------------------------------------------------------


def _declare(
    kind: SignalKind,
    name: str,
    dim: Dimension,
    *,
    dtype: DType = "Float",
    unit: str = "",
    description: str = "",
    default: Any | None = None,
    manifold: ManifoldType = "Euclidean",
) -> Signal:
    """
    内部通用端口声明函数。

    根据当前作用域类型决定将 Signal 写入 SystemIR 还是 BlockIR。
    在 system 作用域下只允许 ``system_input`` 类型的声明；
    其他类型（state/dstate/param/input）只能在组件作用域下使用。

    Raises
    ------
    RuntimeError
        在 system 作用域下尝试声明非 system_input 类型。
    ValueError
        同作用域下重复声明同名端口。
    """
    scope = current_scope()

    # ---- 系统作用域：仅允许系统输入 ----
    if scope.kind == "system":
        if kind != "system_input":
            raise RuntimeError(f"fr.{kind} is only valid inside @fr.block.")
        if name in scope.system.inputs:
            raise ValueError(
                f"Duplicate system input '{name}' in '{scope.system.name}'."
            )
        sig = Signal(
            name=name,
            dim=dim,
            dtype=dtype,
            unit=unit,
            description=description,
            kind=kind,
            path=f"{scope.path}::{name}",
        )
        scope.system.inputs[name] = sig
        return sig

    # ---- 组件作用域 ----
    comp = scope.block
    assert comp is not None
    group = {
        "input": comp.inputs,
        "state": comp.states,
        "dstate": comp.discrete_states,
        "param": comp.params,
    }[kind]

    if name in group:
        raise ValueError(f"Duplicate {kind} '{name}' in block '{comp.path}'.")

    sig = Signal(
        name=name,
        dim=dim,
        dtype=dtype,
        unit=unit,
        description=description,
        kind=kind,
        path=f"{comp.path}::{name}",
        default=default,
        manifold=manifold,
        owner=comp,
    )
    group[name] = sig
    return sig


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
) -> Signal:
    """
    声明输入端口。

    在 ``@fr.system`` 函数体内调用时声明系统根输入端口；
    在 ``@fr.block`` 函数体内调用时声明组件输入端口。

    Parameters
    ----------
    name : str
        端口名称（在同一作用域内必须唯一）。
    dim : Dimension
        端口维度，标量=()，向量=(n,)，矩阵=(m,n)。
    dtype : DType
        数据类型（Float 或 Bool），默认 Float。
    unit : str
        物理单位（可选）。
    description : str
        描述文字（可选）。

    Returns
    -------
    Signal
        声明的输入端口 Signal。
    """
    scope = current_scope()
    kind: SignalKind = "system_input" if scope.kind == "system" else "input"
    return _declare(kind, name, dim, dtype=dtype, unit=unit, description=description)


def state(
    name: str,
    dim: Dimension,
    *,
    dtype: DType = "Float",
    unit: str = "",
    description: str = "",
    manifold: ManifoldType = "Euclidean",
) -> Signal:
    """
    声明连续状态端口。

    仅可在 ``@fr.block`` 函数体内使用。

    Parameters
    ----------
    name : str
        状态名称。
    dim : Dimension
        状态维度（标量/向量/矩阵）。
    manifold : ManifoldType
        流形类型。``"Euclidean"``（默认）用于欧氏空间状态；
        ``"SO3"`` 用于四元数/旋转状态（使用 RKMK 积分）。
    """
    return _declare(
        "state",
        name,
        dim,
        dtype=dtype,
        unit=unit,
        description=description,
        manifold=manifold,
    )


def dstate(
    name: str,
    dim: Dimension,
    *,
    dtype: DType = "Float",
    unit: str = "",
    description: str = "",
) -> Signal:
    """
    声明离散状态端口。

    仅可在 ``@fr.block`` 函数体内使用。
    离散状态的更新规则由 ``fr.next_step(...)`` 定义。
    """
    return _declare(
        "dstate", name, dim, dtype=dtype, unit=unit, description=description
    )


def param(
    name: str,
    dim: Dimension,
    *,
    default: Any | None = None,
    dtype: DType = "Float",
    unit: str = "",
    description: str = "",
) -> Signal:
    """
    声明参数端口。

    仅可在 ``@fr.block`` 函数体内使用。
    参数在编译时固定（不随时间变化），可通过 ``default=`` 指定默认值。

    Parameters
    ----------
    default : Any | None
        参数的默认值（numpy 数组或 Python 数值）。
        编译时此值被写入 ``param_defaults``，运行时若未覆盖则使用。
    """
    return _declare(
        "param",
        name,
        dim,
        dtype=dtype,
        unit=unit,
        description=description,
        default=default,
    )


# ---------------------------------------------------------------------------
# 输出声明
# ---------------------------------------------------------------------------


def output(
    value: Any,
    *,
    dim: Dimension,
    dtype: DType = "Float",
    unit: str = "",
    description: str = "",
) -> Signal:
    """
    声明组件输出值。

    将表达式（Signal 或 Python 常量）标记为命名的组件输出端口。

    Parameters
    ----------
    value : Any
        输出的表达式（Signal）或 Python 常量值。
    dim : Dimension
        输出端口维度。
    dtype : DType
        数据类型。
    unit : str
        物理单位。
    description : str
        描述文字。

    Returns
    -------
    Signal
        带有 "output" kind 的新 Signal。
    """
    sig = as_signal(value)
    return Signal(
        name="",
        dim=dim,
        dtype=dtype,
        unit=unit,
        description=description,
        kind="output",
        expr=sig.expr if sig.kind in {"expr", "const"} else Expr("identity", (sig,)),
    )


# ---------------------------------------------------------------------------
# 语义构造函数
# ---------------------------------------------------------------------------


def effects(**items: Any) -> dict[str, Signal]:
    """
    构建探针（effects/probes）字典。

    探针是任意表达式，在每个仿真步被求值并记录，用于监控。

    Usage::

        fr.effects(energy=0.5 * m * v**2, speed=v)

    Returns
    -------
    dict[str, Signal]
        名称 -> Signal 的探针映射。
    """
    return {name: as_signal(value) for name, value in items.items()}


def dynamics(items: Mapping[Signal, Any]) -> dict[Signal, Signal]:
    """
    构建连续动力学映射 ``{state_signal: rhs_expression}``。

    Usage::

        fr.dynamics({x: -k * x, v: a})

    Parameters
    ----------
    items : Mapping[Signal, Any]
        状态 Signal → 右侧表达式 的映射。键必须是 ``fr.state(...)``
        返回的 Signal。

    Returns
    -------
    dict[Signal, Signal]
        状态 → 导数的映射。
    """
    return {state_sig: as_signal(value) for state_sig, value in items.items()}


def next_step(items: Mapping[Signal, Any]) -> dict[Signal, Signal]:
    """
    构建离散状态更新映射 ``{dstate_signal: next_value_expression}``。

    Usage::

        fr.next_step({counter: counter + 1})

    Parameters
    ----------
    items : Mapping[Signal, Any]
        离散状态 Signal → 下一步值表达式 的映射。键必须是 ``fr.dstate(...)``
        返回的 Signal。
    """
    return {dstate_sig: as_signal(value) for dstate_sig, value in items.items()}


def constrain(items: Mapping[Signal, Any]) -> dict[Signal, Signal]:
    """
    构建状态约束映射 ``{state_signal: constraint_expression}``。

    约束在积分后应用：将状态值替换为约束表达式的结果。
    用于 SO3 流形上的归一化、代数约束等。

    Usage::

        fr.constrain({q: q / norm(q)})  # 四元数归一化

    Parameters
    ----------
    items : Mapping[Signal, Any]
        状态 Signal → 约束表达式 的映射。
    """
    return {state_sig: as_signal(value) for state_sig, value in items.items()}


# ---------------------------------------------------------------------------
# io / outputs — 返回值构造函数
# ---------------------------------------------------------------------------


def io(**items: Any) -> IOIR:
    """
    构建组件函数的返回值 ``IOIR``。

    每个 ``@fr.block`` 函数必须以 ``return fr.io(...)`` 结尾。
    ``fr.io`` 根据关键字参数名称分发到 ``IOIR`` 的不同字段：

    - ``output_name=signal`` → ``IOIR.outputs``
    - ``dynamics=fr.dynamics(...)`` → ``IOIR.dynamics``
    - ``next_step=fr.next_step(...)`` → ``IOIR.next_step``
    - ``constraints=fr.constrain(...)`` → ``IOIR.constraints``
    - ``effects=fr.effects(...)`` → ``IOIR.effects``

    Usage::

        return fr.io(
            y=fr.output(x, dim=(1,)),
            effects=fr.effects(monitor=some_expr),
            dynamics=fr.dynamics({x: dx}),
        )

    Raises
    ------
    TypeError
        如果某个关键字参数不是 Signal、dynamics/next_step/constraints/effects 字典。
    """
    result = IOIR()
    for name, value in items.items():
        if name == "dynamics":
            result.dynamics.update(cast(Mapping[Signal, Signal], value))
        elif name == "next_step":
            result.next_step.update(cast(Mapping[Signal, Signal], value))
        elif name == "constraints":
            result.constraints.update(cast(Mapping[Signal, Signal], value))
        elif name == "effects":
            result.effects.update(cast(Mapping[str, Signal], value))
        elif isinstance(value, Signal):
            # 普通 output 声明：在写入 IOIR 时同时设置 name 和 path
            value.name = name
            value.path = f"{current_scope().path}::{name}"
            result.outputs[name] = value
        else:
            raise TypeError(f"Unsupported fr.io item '{name}': {type(value)!r}")
    return result


def outputs(**items: Any) -> dict[str, Signal]:
    """
    构建系统根输出字典（``@fr.system`` 的返回值）。

    仅可在 ``@fr.system`` 函数体内使用。

    Usage::

        @fr.system
        def MySystem():
            u = fr.input("u", (1,))
            plant = MyBlock(key="plant")
            fr.connect(u, plant.u)
            return fr.outputs(y=plant.y)

    Returns
    -------
    dict[str, Signal]
        名称 → 系统输出 Signal 的映射。
    """
    scope = current_scope()
    if scope.kind != "system":
        raise RuntimeError(
            "fr.outputs(...) is only valid as an @fr.system return value."
        )

    result: dict[str, Signal] = {}
    for name, value in items.items():
        sig = value if isinstance(value, Signal) else output(value, dim=())
        sys_sig = Signal(
            name=name,
            dim=sig.dim,
            dtype=sig.dtype,
            unit=sig.unit,
            description=sig.description,
            kind="system_output",
            path=f"{scope.path}::{name}",
            expr=sig.expr
            if sig.kind in {"expr", "const"}
            else Expr("identity", (sig,)),
        )
        scope.system.outputs[name] = sys_sig
        result[name] = sys_sig
    return result


# ---------------------------------------------------------------------------
# connect — 连接两个端口
# ---------------------------------------------------------------------------


def connect(src: Signal, dst: Signal) -> None:
    """
    连接两个端口：源 → 目标。

    目标端口必须是组件输入端口（kind="input"）。
    连接会被记录到当前系统的 ``SystemIR.connections`` 列表中。

    Usage::

        fr.connect(u, plant.u)           # 系统输入 → 组件输入
        fr.connect(plant1.y, plant2.u)   # 组件输出 → 组件输入

    Raises
    ------
    ValueError
        如果 dst 的 kind 不是 "input"。
    """
    scope = current_scope()
    if src.kind == "expr":
        raise ValueError(
            "fr.connect source must be a port Signal (input/output/state/...), "
            "not an expression Signal. Wrap the expression in an @fr.block first."
        )
    if dst.kind != "input":
        raise ValueError("fr.connect destination must be a block input Signal.")
    scope.system.connections.append(ConnectionIR(src=src, dst=dst))
