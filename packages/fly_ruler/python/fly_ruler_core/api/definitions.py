"""`@fr.block` 与 `@fr.system` 装饰器。

把 Python 函数包装为 `BlockDefinition` 或 `SystemDefinition`。在
`@fr.system` 函数体内调用时创建追踪子作用域，所有声明直接写入 Rust
`PyIrBuilder`，不需要 Python 侧 IR 聚合。
"""

from __future__ import annotations

import inspect
from collections.abc import Callable, Mapping
from typing import Any

from pydantic import BaseModel

from .._core import PyBlockHandle, PyIrBuilder, PySubsystemHandle, _get_current_builder

# ---------------------------------------------------------------------------
# 工具函数
# ---------------------------------------------------------------------------


def first_config(args: tuple[Any, ...], kwargs: Mapping[str, Any]) -> BaseModel | None:
    """从位置参数与关键字参数中取出第一个 `BaseModel` 实例。

    Args:
        args: 位置参数，按顺序检查每个元素。
        kwargs: 关键字参数，按插入顺序检查每个值。

    Returns:
        BaseModel | None: 找到的配置实例，没有时返回 `None`。
    """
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


class BlockDefinition:
    """装饰后的组件定义。

    在 `@fr.system` 作用域内调用时创建子作用域并把组件声明写入 Rust
    `PyIrBuilder`，返回供用户引用端口的 `PyBlockHandle`。
    """

    def __init__(self, fn: Callable[..., object]):
        """包装 `@fr.block` 装饰的函数。

        Args:
            fn: 组件函数，调用时其函数体在新的块作用域内执行。
        """
        self.fn = fn
        """被装饰的组件函数本体。"""
        self.type_id = fn.__name__
        """组件类型标识，取组件函数的限定名。"""
        self.__name__ = fn.__name__
        self.__doc__ = fn.__doc__
        self.Config = self._infer_config_class(fn)
        """组件配置类，从函数签名中带 `BaseModel` 默认值或标注的参数推断。"""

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
        self, *args: Any, name: str | None = None, **kwargs: Any
    ) -> PyBlockHandle:
        """在 system 作用域内实例化组件。"""
        if name is None:
            raise TypeError(f"{self.type_id}(...) requires an explicit name='...'.")

        builder = _get_current_builder()
        builder.begin_block(name, self.type_id)
        try:
            self.fn(*args, **kwargs)
        except Exception:
            builder.end_block()
            raise
        return builder.end_block()


# ---------------------------------------------------------------------------
# SystemDefinition — 装饰后的系统
# ---------------------------------------------------------------------------


class SystemDefinition:
    """装饰后的系统定义。

    作为顶级系统调用时创建新的系统 IR builder；嵌套在另一个系统定义内调用时
    创建子系统并附加到父 builder。
    """

    def __init__(self, fn: Callable[..., object]):
        """包装 `@fr.system` 装饰的函数。

        Args:
            fn: 系统函数，调用时其函数体在当前系统作用域内执行。
        """
        self.fn = fn
        """被装饰的系统函数本体。"""
        self.__name__ = fn.__name__
        self.__doc__ = fn.__doc__

    def __call__(
        self,
        *args: Any,
        name: str | None = None,
        **kwargs: Any,
    ) -> PyIrBuilder | PySubsystemHandle:
        """创建系统 IR builder 或嵌套子系统。

        当没有父作用域时（顶级调用），创建新的 PyIrBuilder 并返回。
        当在 @fr.system 或子系统内部调用时，将子系统附加到父 builder。
        """
        name = name or self.fn.__name__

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


def block(fn: Callable[..., object]) -> BlockDefinition:
    """把函数装饰为 FlyRuler Block 定义。

    Args:
        fn: 组件函数，函数体内的声明写入块作用域。

    Returns:
        BlockDefinition: 供 `@fr.system` 内实例化的组件定义。
    """
    return BlockDefinition(fn)


def system(fn: Callable[..., object]) -> SystemDefinition:
    """把函数装饰为 FlyRuler 系统定义。

    Args:
        fn: 系统函数，函数体内的声明写入系统作用域。

    Returns:
        SystemDefinition: 可创建 IR builder 或嵌套子系统的系统定义。
    """
    return SystemDefinition(fn)


__all__ = [
    "BlockDefinition",
    "SystemDefinition",
    "block",
    "system",
]
