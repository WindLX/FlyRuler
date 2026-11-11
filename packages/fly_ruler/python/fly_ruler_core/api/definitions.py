"""`@fr.block` 与 `@fr.system` 装饰器。

把 Python 函数包装为 `BlockDefinition` 或 `SystemDefinition`。在
`@fr.system` 函数体内调用时创建追踪子作用域，所有声明直接写入 Rust
`PyIrBuilder`，不需要 Python 侧 IR 聚合。
"""

from __future__ import annotations

import inspect
from collections.abc import Callable
from contextlib import suppress
from typing import Generic, ParamSpec, TypeVar, get_type_hints, overload

from pydantic import BaseModel

from fly_ruler_core._core import (
    PyBlockHandle,
    PyIrBuilder,
    PySubsystemHandle,
    _get_current_builder,
)
from fly_ruler_core.api.build_limits import _BUILD_LIMITS

P = ParamSpec("P")
C = TypeVar("C", bound=BaseModel)


def _signature(fn: Callable[..., None]) -> inspect.Signature:
    params = list(inspect.signature(fn).parameters.values())
    prefix = inspect.Parameter(
        "instance_name", inspect.Parameter.POSITIONAL_ONLY, annotation=str
    )
    while any(param.name == prefix.name for param in params):
        prefix = prefix.replace(
            name=f"_{prefix.name}",
        )
    return inspect.Signature([prefix, *params])


def _validate_config(fn: Callable[..., None], config: type[BaseModel]) -> None:
    params = list(inspect.signature(fn).parameters.values())
    if not params:
        raise TypeError("configured declaration callback must have a first parameter")
    try:
        annotation = get_type_hints(fn).get(params[0].name)
    except (NameError, TypeError) as exc:
        raise TypeError(
            "could not resolve configured declaration parameter annotation"
        ) from exc
    if annotation is not config:
        raise TypeError(
            "first callback parameter must be annotated exactly as "
            f"{config.__qualname__}"
        )


class BlockDefinition(Generic[P]):
    """装饰后的组件定义。

    在 `@fr.system` 作用域内调用时创建子作用域并把组件声明写入 Rust
    `PyIrBuilder`，返回供用户引用端口的 `PyBlockHandle`。
    `description` 自动取自声明函数的完整 docstring，经 `inspect.cleandoc`
    去除缩进后写入每个实例的 IR 与编译产物；无 docstring 时为空串。

    Args:
        fn: 在组件实例化时执行的声明回调。
    """

    def __init__(self, fn: Callable[P, None]) -> None:
        """包装 `@fr.block` 装饰的函数。

        Args:
            fn: 在组件实例化时执行的声明回调。
        """
        self.fn = fn
        """在组件实例化时执行的声明回调。"""
        self.type_id = fn.__name__
        """用于诊断与 IR 标识的组件类型名。"""
        self.__name__ = fn.__name__
        self.__doc__ = fn.__doc__
        self.description = inspect.cleandoc(fn.__doc__ or "")
        """去除声明缩进的组件说明，随实例写入 IR 与编译产物。"""
        self.__wrapped__ = fn
        self.__signature__ = _signature(fn)

    def __call__(
        self, instance_name: str, /, *args: P.args, **kwargs: P.kwargs
    ) -> PyBlockHandle:
        """在 system 或 subsystem 作用域内实例化组件。"""
        builder = _get_current_builder()
        if builder.scope_kind not in ("system", "subsystem"):
            builder._mark_failed()
            raise RuntimeError(
                "blocks may only be instantiated inside a system or subsystem"
            )
        started = False
        try:
            builder.begin_block(
                instance_name, self.type_id, description=self.description
            )
            started = True
            self.fn(*args, **kwargs)
        except BaseException:
            builder._mark_failed()
            if started:
                with suppress(BaseException):
                    builder.end_block()
            raise
        return builder.end_block()


class ConfiguredBlockDefinition(BlockDefinition[P], Generic[P, C]):
    """带有显式 Pydantic 配置模型的组件定义。

    Args:
        fn: 接收配置对象并声明组件的回调。
        config: 回调首参数使用的 Pydantic 模型类型。
    """

    Config: type[C]
    """此定义使用的 Pydantic 配置模型类型。"""

    def __init__(self, fn: Callable[P, None], config: type[C]) -> None:
        """验证配置类型并包装组件函数。

        Args:
            fn: 接收配置对象并声明组件的回调。
            config: 回调首参数使用的 Pydantic 模型类型。

        Raises:
            TypeError: 回调没有参数或首参数注解与配置类型不完全一致时抛出。
        """
        _validate_config(fn, config)
        super().__init__(fn)
        self.Config = config


class SystemDefinition(Generic[P]):
    """装饰后的系统定义。

    `description` 自动取自声明函数的完整 docstring，经 `inspect.cleandoc`
    去除缩进后写入根系统或嵌套子系统的 IR 与编译产物；无 docstring 时为空串。

    Args:
        fn: 声明系统根端口和子组件的回调。
    """

    def __init__(self, fn: Callable[P, None]) -> None:
        """包装 `@fr.system` 装饰的函数。

        Args:
            fn: 声明系统根端口和子组件的回调。
        """
        self.fn = fn
        """构建系统 IR 或子系统实例时执行的声明回调。"""
        self.__name__ = fn.__name__
        self.__doc__ = fn.__doc__
        self.description = inspect.cleandoc(fn.__doc__ or "")
        """去除声明缩进的组件说明，随实例写入 IR 与编译产物。"""
        self.__wrapped__ = fn
        self.__signature__ = _signature(fn)

    def build(
        self, instance_name: str, /, *args: P.args, **kwargs: P.kwargs
    ) -> PyIrBuilder:
        """创建新的顶层系统 IR builder。

        Args:
            instance_name: 系统实例名，形成完整变量路径的根。
            args: 传给声明回调的位置参数。
            kwargs: 传给声明回调的关键字参数。

        Returns:
            已封口的 Rust `PyIrBuilder`，可交给 `compiler.prepare()`。

        Raises:
            RuntimeError: 调用时已有活动建模作用域。
            ValueError: 根实例名非法，或被捕获的子构造失败使根模型无法封口。

        Note:
            声明回调抛出的异常原样传播，建模作用域仍会释放。
        """
        try:
            active = _get_current_builder()
        except (RuntimeError, ValueError):
            pass
        else:
            active._mark_failed()
            raise RuntimeError("System.build() is only valid outside an active system")
        builder = PyIrBuilder()
        limits = _BUILD_LIMITS.get()
        builder.set_build_limits(
            limits.max_expression_nodes,
            limits.max_expression_depth,
            limits.max_total_nodes,
        )
        builder.begin_system(instance_name, description=self.description)
        try:
            self.fn(*args, **kwargs)
            builder.end_system()
        except BaseException:
            builder._mark_failed()
            with suppress(BaseException):
                builder.end_system()
            raise
        return builder

    def __call__(
        self, instance_name: str, /, *args: P.args, **kwargs: P.kwargs
    ) -> PySubsystemHandle:
        """在父 system 或 subsystem 中创建嵌套子系统。"""
        parent = _get_current_builder()
        if parent.scope_kind not in ("system", "subsystem"):
            parent._mark_failed()
            raise RuntimeError(
                "systems may only be instantiated inside a system or subsystem"
            )
        started = False
        try:
            parent.begin_subsystem(instance_name, description=self.description)
            started = True
            self.fn(*args, **kwargs)
        except BaseException:
            parent._mark_failed()
            if started:
                with suppress(BaseException):
                    parent.end_subsystem()
            raise
        return parent.end_subsystem()


class ConfiguredSystemDefinition(SystemDefinition[P], Generic[P, C]):
    """带有显式 Pydantic 配置模型的系统定义。

    Args:
        fn: 接收配置对象并声明系统的回调。
        config: 回调首参数使用的 Pydantic 模型类型。
    """

    Config: type[C]
    """此定义使用的 Pydantic 配置模型类型。"""

    def __init__(self, fn: Callable[P, None], config: type[C]) -> None:
        """验证配置类型并包装系统函数。

        Args:
            fn: 接收配置对象并声明系统的回调。
            config: 回调首参数使用的 Pydantic 模型类型。

        Raises:
            TypeError: 回调没有参数或首参数注解与配置类型不完全一致时抛出。
        """
        _validate_config(fn, config)
        super().__init__(fn)
        self.Config = config


@overload
def block(fn: Callable[P, None], /) -> BlockDefinition[P]: ...


@overload
def block(
    *, config: type[C]
) -> Callable[[Callable[P, None]], ConfiguredBlockDefinition[P, C]]: ...


def block(
    fn: Callable[..., None] | None = None, *, config: type[BaseModel] | None = None
) -> object:
    """把函数装饰为 FlyRuler Block 定义。

    Args:
        fn: 直接传入时作为 Block 声明回调；使用 `config=` 时留空。
        config: 可选的 Pydantic 配置类型，回调首参数必须精确标注为该类型。

    Returns:
        未配置时返回 `BlockDefinition`；配置时返回接收声明回调的装饰器。

    Raises:
        TypeError: 未提供回调或配置，或配置回调签名不符合约定时抛出。
    """
    if config is None:
        if fn is None:
            raise TypeError("block() requires a callback or config=...")
        return BlockDefinition(fn)
    return lambda callback: ConfiguredBlockDefinition(callback, config)


@overload
def system(fn: Callable[P, None], /) -> SystemDefinition[P]: ...


@overload
def system(
    *, config: type[C]
) -> Callable[[Callable[P, None]], ConfiguredSystemDefinition[P, C]]: ...


def system(
    fn: Callable[..., None] | None = None, *, config: type[BaseModel] | None = None
) -> object:
    """把函数装饰为 FlyRuler 系统定义。

    Args:
        fn: 直接传入时作为 System 声明回调；使用 `config=` 时留空。
        config: 可选的 Pydantic 配置类型，回调首参数必须精确标注为该类型。

    Returns:
        未配置时返回 `SystemDefinition`；配置时返回接收声明回调的装饰器。

    Raises:
        TypeError: 未提供回调或配置，或配置回调签名不符合约定时抛出。
    """
    if config is None:
        if fn is None:
            raise TypeError("system() requires a callback or config=...")
        return SystemDefinition(fn)
    return lambda callback: ConfiguredSystemDefinition(callback, config)
