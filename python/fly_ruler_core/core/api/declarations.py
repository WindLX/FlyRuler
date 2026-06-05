"""
用户可见的声明函数
=================

在 ``@fr.block`` / ``@fr.system`` 函数体内可用的全部声明函数。

作用域感知
----------
所有声明函数都通过 Rust thread-local ``CURRENT_BUILDER`` 获取当前 builder，
由 Rust ``PyIrBuilder.scope_stack`` 负责 scope 管理。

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

from ..._core import (
    PySignal,
    _fr_connect,
    _fr_constrain,
    _fr_dstate,
    _fr_dynamics,
    _fr_effects,
    _fr_input,
    _fr_next_step,
    _fr_output,
    _fr_param,
    _fr_resource,
    _fr_state,
    _fr_system_output,
    _get_current_builder,
    expr,
)
from ...basic import Dimension, DType, ManifoldType

# ---------------------------------------------------------------------------
# Signal helpers
# ---------------------------------------------------------------------------


def _as_signal(value: Any) -> PySignal:
    """将非 PySignal 值包装为常量 Signal。"""
    if isinstance(value, PySignal):
        return value
    return expr("const", value)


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
    return _fr_input(name, dim, dtype=dtype, unit=unit, description=description)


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
    return _fr_state(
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
    return _fr_dstate(name, dim, dtype=dtype, unit=unit, description=description)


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
    return _fr_param(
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
    wrapped = expr("identity", sig, shape=dim, dtype=dtype)
    return _fr_output(
        name, wrapped, dim=dim, dtype=dtype, unit=unit, description=description
    )


# ---------------------------------------------------------------------------
# 语义构造函数 — 直接写入 builder，返回 None
# ---------------------------------------------------------------------------


def effects(**items: Any) -> None:
    """
    声明 effects。

    effects 是任意表达式，在每个仿真步被求值并记录。

    Usage::

        fr.effects(energy=0.5 * m * v**2, speed=v)
    """
    _fr_effects({name: _as_signal(value) for name, value in items.items()})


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
    _fr_dynamics({state_sig: _as_signal(value) for state_sig, value in items.items()})


def next_step(items: Mapping[PySignal, Any]) -> None:
    """
    声明离散状态更新映射 ``{dstate_signal: next_value_expression}``。

    Usage::

        fr.next_step({counter: counter + 1})
    """
    _fr_next_step(
        {dstate_sig: _as_signal(value) for dstate_sig, value in items.items()}
    )


def constrain(items: Mapping[PySignal, Any]) -> None:
    """
    声明状态约束映射 ``{state_signal: constraint_expression}``。

    约束在积分后应用：将状态值替换为约束表达式的结果。

    Usage::

        fr.constrain({q: q / norm(q)})  # 四元数归一化
    """
    _fr_constrain({state_sig: _as_signal(value) for state_sig, value in items.items()})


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
    builder = _get_current_builder()
    if builder.scope_kind not in ("system", "subsystem"):
        raise RuntimeError(
            "fr.outputs(...) is only valid as an @fr.system return value."
        )

    result: dict[str, PySignal] = {}
    for name, value in items.items():
        sig = value if isinstance(value, PySignal) else _as_signal(value)
        result[name] = _fr_system_output(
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
    _fr_connect(src, dst)
