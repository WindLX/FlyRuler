"""
用户可见的声明函数
=================

在 ``@fr.block`` / ``@fr.system`` 函数体内可用的全部声明函数。

作用域感知
----------
所有声明函数都通过 ``current_scope()`` 获取当前追踪作用域，
从而知道应该将端口/连接写入哪个 Rust ``PyIrBuilder``。

- 在 **system 作用域** 中：``fr.input`` 声明系统根输入端口，
  其他声明函数（state/dstate/param 等）不可用。
- 在 **block 作用域** 中：``fr.input`` 声明组件输入端口，
  ``fr.state`` / ``fr.dstate`` / ``fr.param`` 声明组件的状态和参数。

所有声明直接写入 Rust builder，不需要 Python-side IR 聚合。
没有 ``fr.io()`` 返回值 — ``@fr.block`` 函数体中的声明直接写入 builder。
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from ..._core import PySignal
from ..._core import expr as _expr_fn
from ...basic import Dimension, DType, ManifoldType
from .definitions import current_scope

# ---------------------------------------------------------------------------
# Signal helpers
# ---------------------------------------------------------------------------


def _as_signal(value: Any) -> PySignal:
    """将非 PySignal 值包装为常量 Signal。"""
    if isinstance(value, PySignal):
        return value
    return _expr_fn("const", value)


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
    """
    声明输入端口。

    在 ``@fr.system`` 函数体内调用时声明系统根输入端口；
    在 ``@fr.block`` 函数体内调用时声明组件输入端口。
    """
    return current_scope().builder.add_input(
        name, dim, dtype=dtype, unit=unit, description=description
    )


def state(
    name: str,
    dim: Dimension,
    *,
    dtype: DType = "Float",
    unit: str = "",
    description: str = "",
    manifold: ManifoldType = "Euclidean",
) -> PySignal:
    """
    声明连续状态端口。

    仅可在 ``@fr.block`` 函数体内使用。
    """
    return current_scope().builder.add_state(
        name, dim, manifold=manifold, dtype=dtype, unit=unit, description=description
    )


def dstate(
    name: str,
    dim: Dimension,
    *,
    dtype: DType = "Float",
    unit: str = "",
    description: str = "",
) -> PySignal:
    """
    声明离散状态端口。

    仅可在 ``@fr.block`` 函数体内使用。
    """
    return current_scope().builder.add_dstate(
        name, dim, dtype=dtype, unit=unit, description=description
    )


def param(
    name: str,
    dim: Dimension,
    *,
    default: Any | None = None,
    dtype: DType = "Float",
    unit: str = "",
    description: str = "",
) -> PySignal:
    """
    声明参数端口。

    仅可在 ``@fr.block`` 函数体内使用。
    """
    return current_scope().builder.add_param(
        name,
        dim,
        default_value=default,
        dtype=dtype,
        unit=unit,
        description=description,
    )


# ---------------------------------------------------------------------------
# 输出声明
# ---------------------------------------------------------------------------


def output(
    name: str,
    value: Any,
    *,
    dim: Dimension,
    dtype: DType = "Float",
    unit: str = "",
    description: str = "",
) -> PySignal:
    """
    声明组件输出值。

    直接写入 Rust builder，不需要 fr.io() 包装。

    Usage::

        fr.output("y", u, dim=(1,))
        fr.output("z", x + u, dim=(1,))
    """
    sig = _as_signal(value)
    # Wrap in identity expression to override inferred dim with explicit one.
    wrapped = _expr_fn("identity", sig, shape=dim, dtype=dtype)
    return current_scope().builder.add_output(
        name, wrapped, dim=dim, dtype=dtype, unit=unit, description=description
    )


# ---------------------------------------------------------------------------
# 语义构造函数 — 直接写入 builder，返回 None
# ---------------------------------------------------------------------------


def effects(**items: Any) -> None:
    """
    声明探针（effects/probes）。

    探针是任意表达式，在每个仿真步被求值并记录，用于监控。

    Usage::

        fr.effects(energy=0.5 * m * v**2, speed=v)
    """
    current_scope().builder.add_effects(
        {name: _as_signal(value) for name, value in items.items()}
    )


def dynamics(items: Mapping[PySignal, Any]) -> None:
    """
    声明连续动力学映射 ``{state_signal: rhs_expression}``。

    Usage::

        fr.dynamics({x: -k * x, v: a})

    Parameters
    ----------
    items : Mapping[PySignal, Any]
        状态 Signal → 右侧表达式 的映射。键必须是 ``fr.state(...)``
        返回的 PySignal。
    """
    current_scope().builder.add_dynamics(
        {state_sig: _as_signal(value) for state_sig, value in items.items()}
    )


def next_step(items: Mapping[PySignal, Any]) -> None:
    """
    声明离散状态更新映射 ``{dstate_signal: next_value_expression}``。

    Usage::

        fr.next_step({counter: counter + 1})
    """
    current_scope().builder.add_next_step(
        {dstate_sig: _as_signal(value) for dstate_sig, value in items.items()}
    )


def constrain(items: Mapping[PySignal, Any]) -> None:
    """
    声明状态约束映射 ``{state_signal: constraint_expression}``。

    约束在积分后应用：将状态值替换为约束表达式的结果。

    Usage::

        fr.constrain({q: q / norm(q)})  # 四元数归一化
    """
    current_scope().builder.add_constraints(
        {state_sig: _as_signal(value) for state_sig, value in items.items()}
    )


# ---------------------------------------------------------------------------
# 系统输出 — 直接声明
# ---------------------------------------------------------------------------


def outputs(**items: Any) -> dict[str, PySignal]:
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
    dict[str, PySignal]
        名称 → 系统输出 PySignal 的映射。
    """
    scope = current_scope()
    if scope.kind != "system":
        raise RuntimeError(
            "fr.outputs(...) is only valid as an @fr.system return value."
        )

    builder = scope.builder
    result: dict[str, PySignal] = {}
    for name, value in items.items():
        sig = value if isinstance(value, PySignal) else _as_signal(value)
        result[name] = builder.add_system_output(
            name,
            sig,
            dim=sig.dim,
            dtype=sig.dtype,
            unit=sig.unit,
            description=sig.description,
        )
    return result


# ---------------------------------------------------------------------------
# connect — 连接两个端口
# ---------------------------------------------------------------------------


def connect(src: PySignal, dst: PySignal) -> None:
    """
    连接两个端口：源 → 目标。

    目标端口必须是组件输入端口（kind="input"）。
    连接会被记录到当前系统的 builder 中。

    Usage::

        fr.connect(u, plant.u)           # 系统输入 → 组件输入
        fr.connect(plant1.y, plant2.u)   # 组件输出 → 组件输入
    """
    current_scope().builder.add_connection(src, dst)
