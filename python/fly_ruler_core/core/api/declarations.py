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

from ..._core import PySignal
from ..._core import expr as _expr_fn
from ...basic import Dimension, DType, ManifoldType
from .definitions import IOIR, as_signal, current_scope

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
    PySignal
        声明的输入端口 Signal。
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
    离散状态的更新规则由 ``fr.next_step(...)`` 定义。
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
    参数在编译时固定（不随时间变化），可通过 ``default=`` 指定默认值。

    Parameters
    ----------
    default : Any | None
        参数的默认值（numpy 数组或 Python 数值）。
        编译时此值被写入 ``param_defaults``，运行时若未覆盖则使用。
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
    value: Any,
    *,
    dim: Dimension,
    dtype: DType = "Float",
    unit: str = "",
    description: str = "",
) -> PySignal:
    """
    声明组件输出值。

    将表达式（PySignal 或 Python 常量）包装为命名的组件输出信号。

    Parameters
    ----------
    value : Any
        输出的表达式（PySignal）或 Python 常量值。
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
    PySignal
        带有 "output" kind 的新 PySignal (expression marker).
    """
    sig = as_signal(value)
    # Wrap in identity expression to override inferred dim with explicit one.
    # This ensures fr.io() reads the correct dim when calling add_output.
    return _expr_fn("identity", sig, shape=dim, dtype=dtype)


# ---------------------------------------------------------------------------
# 语义构造函数
# ---------------------------------------------------------------------------


def effects(**items: Any) -> dict[str, PySignal]:
    """
    构建探针（effects/probes）字典。

    探针是任意表达式，在每个仿真步被求值并记录，用于监控。

    Usage::

        fr.effects(energy=0.5 * m * v**2, speed=v)

    Returns
    -------
    dict[str, PySignal]
        名称 -> PySignal 的探针映射。
    """
    return {name: as_signal(value) for name, value in items.items()}


def dynamics(items: Mapping[PySignal, Any]) -> dict[PySignal, PySignal]:
    """
    构建连续动力学映射 ``{state_signal: rhs_expression}``。

    Usage::

        fr.dynamics({x: -k * x, v: a})

    Parameters
    ----------
    items : Mapping[PySignal, Any]
        状态 Signal → 右侧表达式 的映射。键必须是 ``fr.state(...)``
        返回的 PySignal。

    Returns
    -------
    dict[PySignal, PySignal]
        状态 → 导数的映射。
    """
    return {state_sig: as_signal(value) for state_sig, value in items.items()}


def next_step(items: Mapping[PySignal, Any]) -> dict[PySignal, PySignal]:
    """
    构建离散状态更新映射 ``{dstate_signal: next_value_expression}``。

    Usage::

        fr.next_step({counter: counter + 1})

    Parameters
    ----------
    items : Mapping[PySignal, Any]
        离散状态 Signal → 下一步值表达式 的映射。键必须是 ``fr.dstate(...)``
        返回的 PySignal。
    """
    return {dstate_sig: as_signal(value) for dstate_sig, value in items.items()}


def constrain(items: Mapping[PySignal, Any]) -> dict[PySignal, PySignal]:
    """
    构建状态约束映射 ``{state_signal: constraint_expression}``。

    约束在积分后应用：将状态值替换为约束表达式的结果。
    用于 SO3 流形上的归一化、代数约束等。

    Usage::

        fr.constrain({q: q / norm(q)})  # 四元数归一化

    Parameters
    ----------
    items : Mapping[PySignal, Any]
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

    - ``output_name=signal`` → 写入 builder.add_output
    - ``dynamics=fr.dynamics(...)`` → 写入 builder.add_dynamics
    - ``next_step=fr.next_step(...)`` → 写入 builder.add_next_step
    - ``constraints=fr.constrain(...)`` → 写入 builder.add_constraints
    - ``effects=fr.effects(...)`` → 写入 builder.add_effects

    Usage::

        return fr.io(
            y=fr.output(x, dim=(1,)),
            effects=fr.effects(monitor=some_expr),
            dynamics=fr.dynamics({x: dx}),
        )

    Raises
    ------
    TypeError
        如果某个关键字参数不是 PySignal、dynamics/next_step/constraints/effects 字典。
    """
    builder = current_scope().builder
    result = IOIR()
    for name, value in items.items():
        if name == "dynamics":
            builder.add_dynamics(cast(Mapping[PySignal, PySignal], value))
            result.dynamics.update(cast(Mapping[Any, Any], value))
        elif name == "next_step":
            builder.add_next_step(cast(Mapping[PySignal, PySignal], value))
            result.next_step.update(cast(Mapping[Any, Any], value))
        elif name == "constraints":
            builder.add_constraints(cast(Mapping[PySignal, PySignal], value))
            result.constraints.update(cast(Mapping[Any, Any], value))
        elif name == "effects":
            builder.add_effects(cast(Mapping[str, PySignal], value))
            result.effects.update(cast(Mapping[str, Any], value))
        elif isinstance(value, PySignal):
            builder.add_output(
                name,
                value,
                dim=value.dim,
                dtype=value.dtype,
                unit=value.unit,
                description=value.description,
            )
            result.outputs[name] = value
        else:
            raise TypeError(f"Unsupported fr.io item '{name}': {type(value)!r}")
    return result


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
        sig = value if isinstance(value, PySignal) else as_signal(value)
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

    Raises
    ------
    ValueError
        如果 dst 的 kind 不是 "input"。
    """
    current_scope().builder.add_connection(src, dst)
