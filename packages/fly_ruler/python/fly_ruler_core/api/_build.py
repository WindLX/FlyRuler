"""顶层声明选项与其临时默认作用域。"""

from __future__ import annotations

import re
import sys
from collections.abc import Generator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass

from fly_ruler_core._core import _get_current_builder


@dataclass(frozen=True)
class BuildOptions:
    """一次顶层声明的规模预算、资产编码和诊断选项。

    Args:
        max_expression_nodes: 单个表达式根可达的去重节点上限。
        max_expression_depth: 表达式依赖深度上限，包含透明信号包装。
        max_total_nodes: 整次声明累计创建的节点上限，含丢弃的临时节点。
        externalize_threshold: 单个物理数组的内联元素上限；超过即外置。
            含 NaN 或正负无穷的状态、离散状态和参数默认值始终外置，包括标量。
            0 表示声明内所有非空数组外置；作用域外常量仍自包含内联。
        include_effects: True 保留全部，False 关闭全部，frozenset 只保留指定组。
    """

    max_expression_nodes: int = 1_000_000
    """单个已登记表达式根的去重节点上限。"""
    max_expression_depth: int = 512
    """依赖深度上限，不是 Python 调用栈深度。"""
    max_total_nodes: int = 20_000_000
    """整次构建预算，不因进入 Block 或 Subsystem 重置。"""
    externalize_threshold: int = 1024
    """单个物理数组的内联元素上限，不是内存字节数。"""
    include_effects: bool | frozenset[str] = True
    """整树诊断选择；组名精确匹配，空集合不保留任何 effect。"""

    def __post_init__(self) -> None:
        """检查预算、编码阈值和诊断开关，拒绝隐式转换。"""
        for name, value in (
            ("max_expression_nodes", self.max_expression_nodes),
            ("max_expression_depth", self.max_expression_depth),
            ("max_total_nodes", self.max_total_nodes),
        ):
            if type(value) is not int or value <= 0 or value > sys.maxsize:
                raise ValueError(f"{name} must be a positive platform-sized integer")
        if (
            type(self.externalize_threshold) is not int
            or self.externalize_threshold < 0
        ):
            raise ValueError("externalize_threshold must be a non-negative integer")
        if not isinstance(self.include_effects, bool):
            if not isinstance(self.include_effects, frozenset):
                raise TypeError("include_effects must be a bool or frozenset[str]")
            for group in self.include_effects:
                if not isinstance(group, str):
                    raise TypeError("effect group must be a str")
                if (
                    re.fullmatch(
                        r"[A-Za-z][A-Za-z0-9_-]*(?:\.[A-Za-z][A-Za-z0-9_-]*)*", group
                    )
                    is None
                ):
                    raise ValueError(f"invalid effect group: {group!r}")


_DEFAULT_BUILD_OPTIONS = BuildOptions()
_BUILD_OPTIONS: ContextVar[BuildOptions] = ContextVar(
    "flyruler_build_options", default=_DEFAULT_BUILD_OPTIONS
)


@contextmanager
def build_options(options: BuildOptions) -> Generator[None]:
    """为随后启动的顶层声明设置选项，退出时恢复外层值。

    Args:
        options: 不可变声明选项；每次 System.build 开始时固定快照。

    Returns:
        用于 with 的声明选项上下文管理器；退出时恢复外层值。

    Yields:
        无返回值；作用域内可以顺序构建多个模型。

    Raises:
        TypeError: options 不是 BuildOptions。
        RuntimeError: 在活动声明回调中试图切换选项；本接口不覆盖子树。
    """
    if not isinstance(options, BuildOptions):
        raise TypeError("options must be BuildOptions")
    if _get_current_builder(required=False) is not None:
        raise RuntimeError(
            "build_options must be entered outside an active declaration"
        )
    token = _BUILD_OPTIONS.set(options)
    try:
        yield
    finally:
        _BUILD_OPTIONS.reset(token)
