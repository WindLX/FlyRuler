"""
@fr.block 和 @fr.system 装饰器
==================================

定义了将 Python 函数转换为组件/系统定义的核心装饰器。

``BlockDefinition``
-----------------------
- 当用户写 ``@fr.block`` 时，函数被包装为 ``BlockDefinition`` 实例。
- 在 ``@fr.system`` 函数体内调用 ``MyBlock(key="x")`` 时，
  ``BlockDefinition.__call__`` 被触发，创建一个追踪子作用域，
  执行组件函数体，所有声明直接写入 Rust PyIrBuilder。
- 返回 ``PyBlockHandle`` 供用户引用组件端口。

``SystemDefinition``
--------------------
- 当用户写 ``@fr.system`` 时，函数被包装为 ``SystemDefinition`` 实例。
- 调用 ``MySystem(name=...)`` 创建 ``PyIrBuilder``，
  推入追踪作用域，执行系统函数体，收集根输入、组件实例、连接和输出。

所有声明函数（fr.input, fr.state, fr.output, fr.dynamics 等）在调用时
直接写入 Rust builder，不需要 Python-side IR 聚合。

Scope 管理完全由 Rust PyIrBuilder 负责。各个声明函数通过 Rust thread-local
查找当前 builder，Python 侧不再维护 builder 栈。
"""

from __future__ import annotations

import inspect
from collections.abc import Callable, Mapping
from typing import Any, Generic, TypeVar

from pydantic import BaseModel

from ..._core import PyBlockHandle, PyIrBuilder, PySubsystemHandle, _get_current_builder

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

        builder = _get_current_builder()
        builder.begin_block(key, self.type_id)
        try:
            self.fn(*args, **kwargs)
        except Exception:
            builder.end_block()
            raise
        return builder.end_block()


# ---------------------------------------------------------------------------
# SystemDefinition — 装饰后的系统
# ---------------------------------------------------------------------------


class SystemDefinition(Generic[T]):
    """装饰后的系统定义。

    当作为顶级系统调用时创建一个新的系统 IR builder。
    当嵌套在另一个系统定义内调用时创建一个子系统。
    """

    def __init__(self, fn: Callable[..., T]):
        self.fn = fn
        self.__name__ = fn.__name__
        self.__doc__ = fn.__doc__

    def __call__(
        self,
        *args: Any,
        key: str | None = None,
        name: str | None = None,
        **kwargs: Any,
    ) -> PyIrBuilder | "PySubsystemHandle":
        """创建系统 IR builder 或嵌套子系统。

        当没有父作用域时（顶级调用），创建新的 PyIrBuilder 并返回。
        当在 @fr.system 或子系统内部调用时，将子系统附加到父 builder。
        """
        name = key or name or self.fn.__name__

        try:
            parent_builder = _get_current_builder()
        except (RuntimeError, ValueError):
            parent_builder = None

        if parent_builder is not None and parent_builder.scope_kind in (
            "system",
            "subsystem",
        ):
            # 嵌套子系统路径
            parent_builder.begin_subsystem(name)
            try:
                self.fn(*args, **kwargs)
            except Exception:
                parent_builder.end_subsystem()
                raise
            return parent_builder.end_subsystem()
        else:
            # 顶级系统路径
            builder = PyIrBuilder()
            builder.begin_system(name)  # Rust 侧自动注册 TLS
            try:
                self.fn(*args, **kwargs)
            except Exception:
                builder.end_system()  # 异常时清理 TLS
                raise
            builder.end_system()  # Rust 侧自动注销 TLS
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
