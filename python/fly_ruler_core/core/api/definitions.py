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
- 返回 ``BlockHandle`` 供用户引用组件端口。

``SystemDefinition``
--------------------
- 当用户写 ``@fr.system`` 时，函数被包装为 ``SystemDefinition`` 实例。
- 调用 ``MySystem(backend=..., name=...)`` 创建 ``SystemIR``，
  推入追踪作用域，执行系统函数体，收集根输入、组件实例、连接和输出。
"""

from __future__ import annotations

import inspect
from collections.abc import Callable, Mapping
from typing import Any, Generic, Type, TypeVar, cast

from ..ir.metadata import BaseConfig, BlockInterface
from ..ir.model import IOIR, BlockHandle, BlockIR, SystemIR
from ..runtime.backend import MathBackend
from ..trace.tracer import TraceScope, current_scope, push_scope

# ---------------------------------------------------------------------------
# 泛型参数
# ---------------------------------------------------------------------------

T = TypeVar("T")


# ---------------------------------------------------------------------------
# 工具函数
# ---------------------------------------------------------------------------


def first_config(args: tuple[Any, ...], kwargs: Mapping[str, Any]) -> BaseConfig | None:
    """
    从位置参数和关键字参数中提取第一个 ``BaseConfig`` 实例。

    用于 ``BlockDefinition.__call__`` 自动识别用户传入的
    配置对象（无论位置还是关键字）。
    """
    for value in args:
        if isinstance(value, BaseConfig):
            return value
    for value in kwargs.values():
        if isinstance(value, BaseConfig):
            return value
    return None


# ---------------------------------------------------------------------------
# BlockDefinition — 装饰后的组件
# ---------------------------------------------------------------------------


class BlockDefinition(Generic[T]):
    """
    装饰后的组件定义。

    将 ``@fr.block`` 装饰的函数包装为可调用的组件实例化器。
    在 system 作用域内调用时创建 ``BlockIR`` 并填充。

    Attributes
    ----------
    fn : Callable[..., T]
        原始组件函数。
    type_id : str
        组件类型标识（函数名）。
    Config : type[BaseConfig]
        从函数签名中推断的配置类（默认为 BaseConfig）。
    """

    def __init__(self, fn: Callable[..., T]):
        self.fn = fn
        self.type_id = fn.__name__
        self.__name__ = fn.__name__
        self.__doc__ = fn.__doc__
        self.Config = self._infer_config_class(fn)

    @staticmethod
    def _infer_config_class(fn: Callable[..., Any]) -> type[BaseConfig]:
        """
        从函数签名推断配置类。

        查找第一个类型为 ``BaseConfig`` 子类的参数（位置或关键字），
        作为组件的配置类型。如果没有则返回 ``BaseConfig``。
        """
        signature = inspect.signature(fn)
        for param_info in signature.parameters.values():
            default = param_info.default
            if isinstance(default, BaseConfig):
                return type(default)
            annotation = param_info.annotation
            if isinstance(annotation, type) and issubclass(annotation, BaseConfig):
                return annotation
        return BaseConfig

    def __call__(
        self, *args: Any, key: str | None = None, **kwargs: Any
    ) -> "BlockHandle":
        """
        在 system 作用域内实例化组件。

        此方法做了以下事情：

        1. 验证 ``key`` 参数必须显式提供且不重复
        2. 提取配置对象（从参数中查找 BaseConfig 实例）
        3. 创建 ``BlockIR``，注册到父 ``SystemIR.blocks``
        4. 创建子追踪作用域（kind="block"）并推入栈
        5. 在子作用域内执行组件函数体
        6. 验证返回值必须是 ``IOIR``
        7. 将 IOIR 中的 outputs/dynamics/next_step/constraints/effects 写入 BlockIR
        8. 弹出子作用域
        9. 返回 ``BlockHandle``

        Parameters
        ----------
        key : str
            组件实例的唯一键（在同一父作用域内必须唯一）。
        *args, **kwargs
            传递给组件函数的参数（包括可选的配置对象）。

        Returns
        -------
        BlockHandle
            组件端口访问句柄。

        Raises
        ------
        TypeError
            如果 key 未提供或组件函数未返回 fr.io(...)。
        ValueError
            如果 key 在父作用域中重复。
        """
        if key is None:
            raise TypeError(f"{self.type_id}(...) requires an explicit key='...'.")

        parent = current_scope()
        if key in parent.keys:
            raise ValueError(f"Duplicate block key '{key}' under '{parent.path}'.")
        parent.keys.add(key)

        path = f"{parent.path}.{key}"
        config = first_config(args, kwargs)
        blk = BlockIR(type_id=self.type_id, key=key, path=path, config=config)
        parent.system.blocks[path] = blk

        # 创建子追踪作用域
        child_scope = TraceScope("block", path=path, system=parent.system, block=blk)

        with push_scope(child_scope):
            declared = self.fn(*args, **kwargs)

            if not isinstance(declared, IOIR):
                raise TypeError(
                    f"@fr.block '{self.type_id}' must return fr.io(...), "
                    f"got {type(declared)!r}."
                )

            # 将 IOIR 的内容转移到 BlockIR
            blk.outputs.update(declared.outputs)
            for out_sig in blk.outputs.values():
                out_sig.owner = blk
            blk.dynamics.update(declared.dynamics)
            blk.next_step.update(declared.next_step)
            blk.constraints.update(declared.constraints)
            blk.effects.update(declared.effects)

        return blk.handle()

    def define(self, config: BaseConfig | None = None) -> BlockInterface:
        """
        获取组件的 ``BlockInterface``。

        通过在一个临时 SystemIR 中实例化组件来生成
        ``BlockInterface``（包含 inputs/outputs/states/... 的 spec 字典）。

        Parameters
        ----------
        config : BaseConfig | None
            可选的配置对象，用于覆盖默认配置。
        """
        from ..analysis import block_interface_from_ir

        cfg = config if config is not None else self.Config()
        sys_ir = SystemIR(
            name=f"_{self.type_id}_definition",
            backend=cast(Any, MathBackend),
        )
        scope = TraceScope("system", path="Root", system=sys_ir)
        with push_scope(scope):
            self(key=self.type_id, cfg=cfg)
        node = next(iter(sys_ir.blocks.values()))
        return block_interface_from_ir(node)


# ---------------------------------------------------------------------------
# SystemDefinition — 装饰后的系统
# ---------------------------------------------------------------------------


class SystemDefinition(Generic[T]):
    """
    装饰后的系统定义。

    将 ``@fr.system`` 装饰的函数包装为可调用的系统构造器。
    调用时创建 ``SystemIR`` 并返回。

    Usage::

        @fr.system
        def MySys():
            ...

        system_ir = MySys(backend=NumpyBackend, name="MySys")
    """

    def __init__(self, fn: Callable[..., T]):
        self.fn = fn
        self.__name__ = fn.__name__
        self.__doc__ = fn.__doc__

    def __call__(
        self,
        *args: Any,
        backend: Type[MathBackend[Any]],
        name: str | None = None,
        **kwargs: Any,
    ) -> SystemIR:
        """
        创建系统 IR。

        Parameters
        ----------
        backend : Type[MathBackend[Any]]
            数学后端类（如 ``NumpyBackend``）。
        name : str | None
            系统名称。默认使用函数名。
        *args, **kwargs
            传递给系统函数的参数。

        Returns
        -------
        SystemIR
            编译就绪的系统 IR。

        Raises
        ------
        TypeError
            如果系统函数未返回 fr.outputs(...)。
        """
        sys_ir = SystemIR(name=name or self.fn.__name__, backend=backend)
        scope = TraceScope("system", path="Root", system=sys_ir)
        with push_scope(scope):
            declared = self.fn(*args, **kwargs)
            if declared is None:
                declared = cast(Any, {})
            if not isinstance(declared, dict):
                raise TypeError("@fr.system functions must return fr.outputs(...).")
        return sys_ir


# ---------------------------------------------------------------------------
# 装饰器工厂
# ---------------------------------------------------------------------------


def block(fn: Callable[..., T]) -> BlockDefinition[T]:
    """
    将函数装饰为 FlyRuler Block 定义。

    Usage::

        @fr.block
        def MyBlock(cfg: MyConfig):
            u = fr.input("u", (1,))
            x = fr.state("x", (1,))
            ...
            return fr.io(y=fr.output(x, dim=(1,)))
    """
    return BlockDefinition(fn)


def system(fn: Callable[..., T]) -> SystemDefinition[T]:
    """
    将函数装饰为 FlyRuler 系统定义。

    Usage::

        @fr.system
        def MySystem():
            u = fr.input("u", (1,))
            plant = MyBlock(key="plant")
            fr.connect(u, plant.u)
            return fr.outputs(y=plant.y)

        sys = MySystem(backend=NumpyBackend, name="MySystem")
    """
    return SystemDefinition(fn)
