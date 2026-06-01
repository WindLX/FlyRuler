"""
追踪作用域基础设施
==================

FlyRuler Signal-first API 的声明式语义依赖于**全局作用域栈**。

工作原理
--------
1. 用户调用 ``sys = MySystemDefinition(backend=...)`` 时，
   ``SystemDefinition.__call__`` 会创建一个 ``TraceScope(kind="system", ...)``
   并将其推入 ``scope_stack``。

2. ``@fr.system`` 函数体执行期间，所有声明函数
   （``fr.input``, ``fr.state``, ``fr.connect`` 等）通过 ``current_scope()``
   获取当前作用域，从而知道该往哪个 ``SystemIR`` 写入数据。

3. 当执行到 ``MyBlock(key="comp")`` 时，
   ``BlockDefinition.__call__`` 创建子作用域
   ``TraceScope(kind="block", ...)`` 并推入栈顶。
   组件函数体内的 ``fr.input``/``fr.state`` 等调用
   会写入该组件对应的 ``BlockIR``。

4. 组件函数返回后，子作用域被弹出，继续在 system 作用域中执行。

ContextVar
----------
使用 Python ``contextvars.ContextVar`` 实现线程安全/协程安全的作用域栈。
``push_scope()`` 返回的 contextmanager 保证异常退出时也能正确恢复。

命名约定
--------
以下函数为内部使用（被 declarations/definitions 间接调用）：
- ``current_scope()`` — 获取栈顶作用域
- ``push_scope()`` — 推入新作用域
- ``as_signal(value)`` — 将非 Signal 值包装为常量 Signal
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import Any, Literal

from ..ir.expr import Expr, Signal
from ..ir.expr import expr as _make_expr
from ..ir.model import BlockIR, SystemIR

# ---------------------------------------------------------------------------
# TraceScope — 单个追踪帧
# ---------------------------------------------------------------------------


@dataclass
class TraceScope:
    """
    追踪栈中的一个帧，代表当前正在声明的 system 或 block。

    在 ``@fr.system`` 函数体内创建的为 system 帧；
    在 ``@fr.block`` 实例化期间创建的为 block 帧。
    ``keys`` 集合记录当前作用域下已使用的 block key
    （用于检测重复 key）。

    Notes
    -----
    内部使用，不对外暴露。字段含义：

    - ``kind``: "system" 或 "block"
    - ``path``: 当前实体的全局路径（如 ``"Root"`` 或 ``"Root.plant"``）
    - ``system``: 所属的 SystemIR 对象
    - ``block``: 若在组件作用域内则为该 BlockIR，否则为 None
    - ``keys``: 已声明的 block key 集合（用于重复检测）
    """

    kind: Literal["system", "block"]
    path: str
    system: SystemIR
    block: BlockIR | None = None
    keys: set[str] = field(default_factory=set)


# ---------------------------------------------------------------------------
# 作用域栈（ContextVar，线程/协程安全）
# ---------------------------------------------------------------------------

_scope_stack: ContextVar[tuple[TraceScope, ...]] = ContextVar(
    "fly_ruler_signal_scope_stack", default=()
)
"""全局作用域栈。每个 ContextVar 上下文有独立的栈副本。"""


def current_scope() -> TraceScope:
    """
    获取当前追踪作用域（栈顶帧）。

    Returns
    -------
    TraceScope
        当前作用域。

    Raises
    ------
    RuntimeError
        如果没有活跃的作用域（声明函数在 @fr.system/@fr.block 外部被调用）。
    """
    stack = _scope_stack.get()
    if not stack:
        raise RuntimeError(
            "FlyRuler declarations must run inside @fr.system or @fr.block."
        )
    return stack[-1]


@contextmanager
def push_scope(scope: TraceScope) -> Iterator[None]:
    """
    推入一个新作用域，退出时自动弹出。

    用法::

        with push_scope(TraceScope("block", ...)):
            # 组件函数体内的声明都会写入该 block
            ...

    Parameters
    ----------
    scope : TraceScope
        要推入的新作用域帧。
    """
    token = _scope_stack.set((*_scope_stack.get(), scope))
    try:
        yield
    finally:
        _scope_stack.reset(token)


# ---------------------------------------------------------------------------
# 辅助函数
# ---------------------------------------------------------------------------


def as_signal(value: Any) -> Signal:
    """
    将非 Signal 值包装为常量 Signal。

    如果 value 已经是 Signal 直接返回；否则创建一个
    kind="const" 的 Signal，其 Expr.op="const"。

    用于 ``fr.output()``, ``fr.dynamics()`` 等接受
    Python 原生值的声明函数内部。
    """
    if isinstance(value, Signal):
        return value
    return Signal(name="const", kind="const", expr=Expr("const", (value,)))


def make_expr(op: str, *args: Any, **kwargs: Any) -> Signal:
    """
    创建表达式 Signal（委托给 ``expr.make_expr``）。

    此函数仅为统一导入路径而存在——所有 tracer 内部模块
    通过 ``from .tracer import make_expr`` 获取表达式工厂。

    等价于::

        from ..ir.expr import expr
        expr(op, *args, **kwargs)
    """
    return _make_expr(op, *args, **kwargs)
