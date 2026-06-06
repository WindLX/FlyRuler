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
    _fr_state,
    _fr_system_output,
    _get_current_builder,
    expr,
)
from ...basic import Dimension, DType, ManifoldType

# ---------------------------------------------------------------------------
# Signal helpers
# ---------------------------------------------------------------------------


def _normalize_dim(dim: Any) -> tuple[int, ...]:
    """Normalize public dimension input before crossing the FFI boundary."""
    if isinstance(dim, int):
        dims: tuple[int, ...] = (dim,)
    elif isinstance(dim, list | tuple):
        dims = tuple(int(item) for item in dim)
    else:
        msg = f"dimension must be an int or tuple/list of ints, got {type(dim)!r}"
        raise TypeError(msg)

    if len(dims) > 2:
        msg = "FlyRuler dimensions currently support only scalar/vector/matrix values"
        raise TypeError(msg)
    if any(item < 0 for item in dims):
        raise TypeError("dimension entries must be non-negative")
    return dims


def _infer_sequence_dim(value: list[Any] | tuple[Any, ...]) -> tuple[int, ...]:
    if not value:
        return (0,)

    child_dims = [_infer_dim(item) for item in value]
    first = child_dims[0]
    if any(dim != first for dim in child_dims[1:]):
        raise TypeError("cannot infer dimension from ragged nested sequence")

    if first == (1,):
        return (len(value),)
    return _normalize_dim((len(value), *first))


def _infer_dim(value: Any) -> tuple[int, ...]:
    """Infer a FlyRuler dimension from a declaration value or default."""
    if isinstance(value, PySignal):
        return _normalize_dim(value.dim)

    shape = getattr(value, "shape", None)
    if shape is not None:
        dims = tuple(int(item) for item in shape)
        return _normalize_dim(dims or (1,))

    if isinstance(value, list | tuple):
        return _infer_sequence_dim(value)

    return (1,)


def _infer_dtype(value: Any) -> DType:
    """Infer the public DType used for output declarations and constants."""
    if isinstance(value, PySignal):
        return value.dtype  # type: ignore[return-value]

    dtype = getattr(value, "dtype", None)
    dtype_kind = getattr(dtype, "kind", "")
    if dtype_kind == "b":
        return "Bool"

    if isinstance(value, bool):
        return "Bool"

    if isinstance(value, list | tuple):
        child_dtypes = [_infer_dtype(item) for item in value]
        if child_dtypes and all(child_dtype == "Bool" for child_dtype in child_dtypes):
            return "Bool"

    return "Float"


def _as_signal(value: Any) -> PySignal:
    """将非 PySignal 值包装为带有推断元数据的常量 Signal。"""
    if isinstance(value, PySignal):
        return value
    return expr("const", value, shape=_infer_dim(value), dtype=_infer_dtype(value))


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
    return _fr_input(
        name, _normalize_dim(dim), dtype=dtype, unit=unit, description=description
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
    return _fr_state(
        name,
        _normalize_dim(dim),
        manifold=manifold,
        dtype=dtype,
        unit=unit,
        description=description,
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
    return _fr_dstate(
        name, _normalize_dim(dim), dtype=dtype, unit=unit, description=description
    )


def param(
    name: str,
    dim: Dimension | None = None,
    *,
    default: Any | None = None,
    dtype: DType = "Float",
    unit: str = "",
    description: str = "",
) -> PySignal:
    """
    声明参数端口。

    仅可在 ``@fr.block`` 函数体内使用。``dim`` 可显式传入；省略时
    从 ``default`` 推断。若两者都未提供，则无法确定参数布局。
    """
    if dim is None:
        if default is None:
            msg = "fr.param requires either dim or default to infer dimension"
            raise TypeError(msg)
        dim = _infer_dim(default)
    else:
        dim = _normalize_dim(dim)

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
    dim: Dimension | None = None,
    dtype: DType | None = None,
    unit: str = "",
    description: str = "",
) -> PySignal:
    """
    声明组件输出值。

    直接写入 Rust builder，不需要 fr.io() 包装。``dim``/``dtype``
    省略时从 ``value`` 推断，显式传入时覆盖推断结果。

    Usage::

        fr.output("y", u)
        fr.output("z", x + u, dim=(1,))
    """
    sig = _as_signal(value)
    dim = _infer_dim(sig) if dim is None else _normalize_dim(dim)
    if dtype is None:
        dtype = _infer_dtype(sig)

    return _fr_output(
        name, sig, dim=dim, dtype=dtype, unit=unit, description=description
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

    .. deprecated::
        使用 ``fr.export(**items)`` 替代。
    """
    builder = _get_current_builder()
    if builder.scope_kind not in ("system", "subsystem"):
        raise RuntimeError(
            "fr.outputs(...) is only valid as an @fr.system return value."
        )

    result: dict[str, PySignal] = {}
    for name, value in items.items():
        sig = _as_signal(value)
        result[name] = _fr_system_output(
            name,
            sig,
            dim=sig.dim,
            dtype=sig.dtype,
            unit=sig.unit,
            description=sig.description,
        )
    return result


def export(**items: Any) -> None:
    """
    声明系统输出端口（纯声明动作，无返回值）。

    仅可在 ``@fr.system`` 函数体内使用。

    Usage::

        @fr.system
        def MySystem():
            u = fr.input("u", (1,))
            plant = MyBlock(key="plant")
            fr.connect(u, plant.u)
            fr.export(y=plant.y)
            fr.export(err=ref - plant.y)

    .. note::
        ``fr.export()`` 是 ``fr.outputs()`` 的替代。差异在于：
        - ``export()`` 返回 ``None``（声明动作），不是 dict
        - System 函数体不需要 ``return``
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
    """
    连接两个端口：源 → 目标。

    目标端口必须是组件输入端口（kind="input"）。
    连接会被记录到当前系统的 builder 中。

    也可以用 ``>>`` 操作符（推荐）::

        u >> plant.u
        plant1.y >> plant2.u

    Usage::

        fr.connect(u, plant.u)           # 系统输入 → 组件输入
        fr.connect(plant1.y, plant2.u)   # 组件输出 → 组件输入
    """
    _fr_connect(src, dst)
