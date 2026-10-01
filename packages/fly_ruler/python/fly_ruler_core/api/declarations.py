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
)
from ..basic import Dimension, DType, ManifoldType
from ..payloads import PAYLOADS
from .shape import DeclValue, as_signal, infer_dim, infer_dtype, normalize_dim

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
        name, normalize_dim(dim), dtype=dtype, unit=unit, description=description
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
        normalize_dim(dim),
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
        name, normalize_dim(dim), dtype=dtype, unit=unit, description=description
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
    """
    声明参数端口。

    仅可在 ``@fr.block`` 函数体内使用。``dim`` 可显式传入；省略时
    从 ``default`` 推断。若两者都未提供，则无法确定参数布局。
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
    """
    声明组件输出值。

    直接写入 Rust builder，不需要 fr.io() 包装。``dim``/``dtype``
    省略时从 ``value`` 推断，显式传入时覆盖推断结果。

    Usage::

        fr.output("y", u)
        fr.output("z", x + u, dim=(1,))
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
    """
    声明 effects。

    effects 是任意表达式，在每个仿真步被求值并记录。Block 中声明的
    路径为 ``<block>::<name>``；System 中声明的路径为
    ``<system>::<name>``。System effect 会自动降为当前作用域内的
    synthetic Effect Block，因此跨 Block/subsystem 依赖仍参与正常调度。

    Usage::

        fr.effects(energy=0.5 * m * v**2, speed=v)
    """
    _fr_effects({name: as_signal(value) for name, value in items.items()})


def jacobian(*, output: PySignal, wrt: PySignal, name: str | None = None) -> PySignal:
    """Declare a system-level Jacobian between two physical signals.

    The query is deferred until the complete SystemIR is available. Euclidean
    signals use their storage coordinates, while SO3 signals automatically use
    the three-dimensional right-trivialized tangent convention shared by the
    RKMK integrator. The function is intentionally unavailable in ``@fr.block``
    because differentiation may cross subsystem and Block boundaries.
    """
    return _fr_jacobian(output, wrt, name=name)


def dynamics(items: Mapping[PySignal, DeclValue]) -> None:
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
    _fr_dynamics({state_sig: as_signal(value) for state_sig, value in items.items()})


def next_step(items: Mapping[PySignal, DeclValue]) -> None:
    """
    声明离散状态更新映射 ``{dstate_signal: next_value_expression}``。

    Usage::

        fr.next_step({counter: counter + 1})
    """
    _fr_next_step({dstate_sig: as_signal(value) for dstate_sig, value in items.items()})


def constrain(items: Mapping[PySignal, DeclValue]) -> None:
    """
    声明状态约束映射 ``{state_signal: constraint_expression}``。

    约束在积分后应用：将状态值替换为约束表达式的结果。

    Usage::

        fr.constrain({q: q / norm(q)})  # 四元数归一化
    """
    _fr_constrain({state_sig: as_signal(value) for state_sig, value in items.items()})


# ---------------------------------------------------------------------------
# 系统输出 — 直接声明
# ---------------------------------------------------------------------------


def export(**items: DeclValue) -> None:
    """
    声明系统输出端口（纯声明动作，无返回值）。

    仅可在 ``@fr.system`` 函数体内使用。

    Usage::

        @fr.system
        def MySystem():
            u = fr.input("u", (1,))
            plant = MyBlock(name="plant")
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
