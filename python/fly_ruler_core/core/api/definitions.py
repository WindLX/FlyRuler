"""
@fr.block 和 @fr.system 装饰器
=================================

定义了将 Python 函数转换为组件/系统定义的核心装饰器。

``BlockDefinition``
-----------------------
- 当用户写 ``@fr.block`` 时，函数被包装为 ``BlockDefinition`` 实例。
- 在 ``@fr.system`` 函数体内调用 ``MyBlock(key="x")`` 时，
  ``BlockDefinition.__call__`` 被触发，创建一个追踪子作用域，
  执行组件函数体，收集端口声明和语义信息。
- 返回 ``PyBlockHandle`` 供用户引用组件端口。

``SystemDefinition``
--------------------
- 当用户写 ``@fr.system`` 时，函数被包装为 ``SystemDefinition`` 实例。
- 调用 ``MySystem(backend=..., name=...)`` 创建 ``PyIrBuilder``，
  推入追踪作用域，执行系统函数体，收集根输入、组件实例、连接和输出。
"""

from __future__ import annotations

import inspect
from collections.abc import Callable, Mapping
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import Any, Generic, Iterator, Literal, TypeVar

from pydantic import BaseModel

from ..._core import PyBlockHandle, PyIrBuilder, PySignal

# ---------------------------------------------------------------------------
# 追踪作用域基础设施（原 tracer.py，内联至此）
# ---------------------------------------------------------------------------


@dataclass
class TraceScope:
    """追踪栈中的一个帧，代表当前正在声明的 system 或 block。"""

    kind: Literal["system", "block"]
    path: str
    builder: PyIrBuilder
    keys: set[str] = field(default_factory=set)


_scope_stack: ContextVar[tuple[TraceScope, ...]] = ContextVar(
    "fly_ruler_signal_scope_stack", default=()
)


def current_scope() -> TraceScope:
    """获取当前追踪作用域（栈顶帧）。"""
    stack = _scope_stack.get()
    if not stack:
        raise RuntimeError(
            "FlyRuler declarations must run inside @fr.system or @fr.block."
        )
    return stack[-1]


@contextmanager
def push_scope(scope: TraceScope) -> Iterator[None]:
    """推入一个新作用域，退出时自动弹出。"""
    token = _scope_stack.set((*_scope_stack.get(), scope))
    try:
        yield
    finally:
        _scope_stack.reset(token)


def as_signal(value: Any) -> PySignal:
    """将非 PySignal 值包装为常量 Signal。"""
    from ..._core import expr as _expr_fn

    if isinstance(value, PySignal):
        return value
    return _expr_fn("const", value)


# ---------------------------------------------------------------------------
# IOIR — 组件函数的返回值（原 ir/model.py，内联至此）
# ---------------------------------------------------------------------------


@dataclass
class IOIR:
    """组件函数的返回值容器。"""

    outputs: dict[str, Any] = field(default_factory=dict)
    dynamics: dict[Any, Any] = field(default_factory=dict)
    next_step: dict[Any, Any] = field(default_factory=dict)
    constraints: dict[Any, Any] = field(default_factory=dict)
    effects: dict[str, Any] = field(default_factory=dict)


# ---------------------------------------------------------------------------
# 泛型参数
# ---------------------------------------------------------------------------

T = TypeVar("T")


# ---------------------------------------------------------------------------
# 工具函数
# ---------------------------------------------------------------------------


def first_config(args: tuple[Any, ...], kwargs: Mapping[str, Any]) -> BaseModel | None:
    """从位置参数和关键字参数中提取第一个 ``BaseModel`` 实例。"""
    for value in args:
        if isinstance(value, BaseModel):
            return value
    for value in kwargs.values():
        if isinstance(value, BaseModel):
            return value
    return None


# ---------------------------------------------------------------------------
# BlockDefinition — 装饰后的组件
# ---------------------------------------------------------------------------


class BlockDefinition(Generic[T]):
    """
    装饰后的组件定义。

    将 ``@fr.block`` 装饰的函数包装为可调用的组件实例化器。
    在 system 作用域内调用时写入 Rust PyIrBuilder。
    """

    def __init__(self, fn: Callable[..., T]):
        self.fn = fn
        self.type_id = fn.__name__
        self.__name__ = fn.__name__
        self.__doc__ = fn.__doc__
        self.Config = self._infer_config_class(fn)

    @staticmethod
    def _infer_config_class(fn: Callable[..., Any]) -> type[BaseModel]:
        """从函数签名推断配置类。"""
        signature = inspect.signature(fn)
        for param_info in signature.parameters.values():
            default = param_info.default
            if isinstance(default, BaseModel):
                return type(default)
            annotation = param_info.annotation
            if isinstance(annotation, type) and issubclass(annotation, BaseModel):
                return annotation
        return BaseModel

    def __call__(
        self, *args: Any, key: str | None = None, **kwargs: Any
    ) -> "PyBlockHandle":
        """在 system 作用域内实例化组件。"""
        if key is None:
            raise TypeError(f"{self.type_id}(...) requires an explicit key='...'.")

        parent = current_scope()
        if key in parent.keys:
            raise ValueError(f"Duplicate block key '{key}' under '{parent.path}'.")
        parent.keys.add(key)

        builder = parent.builder
        block_path = builder.begin_block(key, self.type_id)

        child_scope = TraceScope("block", path=block_path, builder=builder)

        with push_scope(child_scope):
            declared = self.fn(*args, **kwargs)

            if not isinstance(declared, IOIR):
                raise TypeError(
                    f"@fr.block '{self.type_id}' must return fr.io(...), "
                    f"got {type(declared)!r}."
                )

        return builder.end_block()


# ---------------------------------------------------------------------------
# SystemDefinition — 装饰后的系统
# ---------------------------------------------------------------------------


class SystemDefinition(Generic[T]):
    """装饰后的系统定义。"""

    def __init__(self, fn: Callable[..., T]):
        self.fn = fn
        self.__name__ = fn.__name__
        self.__doc__ = fn.__doc__

    def __call__(
        self,
        *args: Any,
        backend: type | None = None,
        name: str | None = None,
        **kwargs: Any,
    ) -> PyIrBuilder:
        """创建系统 IR builder。"""
        builder = PyIrBuilder()
        builder.begin_system(name or self.fn.__name__)
        scope = TraceScope("system", path="Root", builder=builder)
        with push_scope(scope):
            declared = self.fn(*args, **kwargs)
            if declared is None:
                declared = {}
            if not isinstance(declared, dict):
                raise TypeError("@fr.system functions must return fr.outputs(...).")
        builder.end_system()
        return builder


# ---------------------------------------------------------------------------
# 装饰器工厂
# ---------------------------------------------------------------------------


def block(fn: Callable[..., T]) -> BlockDefinition[T]:
    """将函数装饰为 FlyRuler Block 定义。"""
    return BlockDefinition(fn)


def system(fn: Callable[..., T]) -> SystemDefinition[T]:
    """将函数装饰为 FlyRuler 系统定义。"""
    return SystemDefinition(fn)
