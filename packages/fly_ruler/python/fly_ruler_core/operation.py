"""后端编译与第二阶段代码生成的结构化进度事件。

FlyRuler 首先是库，因此除非调用方显式开启，编译必须保持安静。同时，大型
飞行器模型的单次无差别停顿是不可接受的：用户需要知道进程是在等待
artifact 锁、编译 Rust 计划、下沉后端、重建 CasADi 函数，还是调用本地
工具链。

本模块为这些阶段提供共享数据模型与终端渲染器。数值与编译模块上报有类型
的事件，不直接打印。因此即使禁用终端输出，`CompilationReport` 仍然可用，
并为未来的 IDE 与图集成提供稳定的耗时和缓存信息。
"""

from __future__ import annotations

import sys
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from time import perf_counter
from types import MappingProxyType
from typing import Literal, TextIO

from rich.console import Console
from rich.text import Text

__all__ = [
    "OperationContext",
    "CompilationEvent",
    "CompilationReport",
    "CompilationVerbosity",
]

type CompilationVerbosity = Literal["quiet", "summary", "detailed", "debug"]
"""编译输出详细程度，决定哪些事件被打印。"""
type _CompilationEventLevel = Literal["summary", "detailed", "debug"]
"""编译事件所属的输出级别。"""
type _CompilationEventStatus = Literal[
    "started",
    "completed",
    "cache_hit",
    "cache_miss",
    "waiting",
    "warning",
    "failed",
]
"""编译事件的执行状态。"""

_VERBOSITY_RANK: dict[CompilationVerbosity, int] = {
    "quiet": 0,
    "summary": 1,
    "detailed": 2,
    "debug": 3,
}


def _format_duration(seconds: float) -> str:
    """按微秒、毫秒或秒格式化已测耗时，仅用于终端展示。"""
    if seconds < 0.001:
        return f"{seconds * 1_000_000:.0f} us"
    if seconds < 1.0:
        return f"{seconds * 1000:.1f} ms"
    return f"{seconds:.2f} s"


@dataclass(frozen=True)
class CompilationEvent:
    """编译或工程生成操作中的一次阶段事件。

    Args:
        stage: 事件所属阶段。
        status: started、completed、cache_hit、cache_miss、waiting、warning或failed。
        elapsed_seconds: 该阶段耗时（秒），未知时为 None。
        message: 可读说明，默认空字符串。
        details: 附加的标量细节，默认空字典。
    """

    stage: str
    """事件所属阶段。"""
    status: _CompilationEventStatus
    """阶段开始、完成、缓存命中/缺失、等待、告警或失败状态。"""
    elapsed_seconds: float | None = None
    """该阶段耗时（秒），未知时为 None。"""
    message: str = ""
    """可读说明。"""
    details: Mapping[str, str | int | float | bool] = field(default_factory=dict)
    """附加的标量细节。"""

    def __post_init__(self) -> None:
        """复制事件标量细节，确保报告冻结后不再受调用方字典修改影响。"""
        object.__setattr__(self, "details", MappingProxyType(dict(self.details)))


@dataclass(frozen=True)
class CompilationReport:
    """编译模型或生成工程保留的结构化结果。

    Args:
        operation: 操作种类，编译或代码生成。
        name: 模型名称。
        target: 目标后端或工程位置。
        total_seconds: 操作总耗时（秒）。
        events: 按发生顺序记录的事件元组。
    """

    operation: Literal["compile", "codegen"]
    """操作种类。"""
    name: str
    """模型名称。"""
    target: str
    """目标后端或工程位置。"""
    total_seconds: float
    """操作总耗时（秒）。"""
    events: tuple[CompilationEvent, ...]
    """按发生顺序记录的事件元组。"""


class _CompilationReporter:
    """收集本次操作的事件，并按所选详细程度输出到终端。

    只度量 Python 可见的阶段：rust 事件覆盖整个 PyO3 编译调用，其余事件
    对应 Python lowering、CasADi 构图或外部进程。耗时属于操作观察，
    不进入内容键或模型计划。
    """

    def __init__(
        self,
        operation: Literal["compile", "codegen"],
        name: str,
        target: str,
        verbosity: CompilationVerbosity,
        color: bool = True,
        stream: TextIO | None = None,
    ) -> None:
        """固定本次操作的呈现策略、事件列表与计时起点，不把终端状态写入内容身份。"""
        if verbosity not in _VERBOSITY_RANK:
            raise ValueError(
                "verbosity must be 'quiet', 'summary', 'detailed', or 'debug', "
                f"got {verbosity!r}."
            )
        if not isinstance(color, bool):
            raise TypeError("color must be a bool.")
        self.operation = operation
        self.name = name
        self.target = target
        self.verbosity = verbosity
        self.color = color
        self.stream = stream or sys.stderr
        # 终端能力检测由 Rich 负责。启用 color 时，只有真正的彩色终端
        # 才会收到 ANSI 序列；重定向的日志与测试捕获仍是纯文本。
        # color=False 完全绕过 Rich，使内嵌 FlyRuler 的应用
        # 能确保输出为简单文本。
        self.console = (
            Console(
                file=self.stream,
                color_system="standard",
                force_terminal=self.stream.isatty(),
                highlight=False,
                markup=False,
            )
            if color
            else None
        )
        self.started_at = perf_counter()
        self.events: list[CompilationEvent] = []
        if verbosity != "quiet":
            label = "compile" if operation == "compile" else "codegen"
            header = f"FlyRuler {label}: {name} [{target}]"
            if self.console is None:
                print(header, file=self.stream, flush=True)
            else:
                self.console.print(Text(header, style="bold cyan"), soft_wrap=True)

    def event(
        self,
        stage: str,
        status: _CompilationEventStatus,
        *,
        elapsed_seconds: float | None = None,
        message: str = "",
        details: Mapping[str, str | int | float | bool] | None = None,
        level: _CompilationEventLevel = "detailed",
        always: bool = False,
    ) -> None:
        """记录一个阶段事件，并按当前详细程度决定是否显示。

        Args:
            stage: 事件所属的阶段名。
            status: 本阶段实际发生的状态，取值与CompilationEvent相同。
            elapsed_seconds: 该阶段耗时，`None` 表示不计时。
            message: 事件附带的自由文本。
            details: 事件附带的键值明细。
            level: 渲染该事件所需的最低 verbosity。
            always: 为 `True` 时忽略 `verbosity` 门禁，无条件渲染。用于
                configure/build 失败这类必须让用户看到的事件：默认
                verbosity 是 `"quiet"`，而日志目录属于临时目录，失败
                信息一旦被门禁吞掉就再也拿不到。
        """
        event = CompilationEvent(
            stage=stage,
            status=status,
            elapsed_seconds=elapsed_seconds,
            message=message,
            details=details or {},
        )
        self.events.append(event)
        if not always and _VERBOSITY_RANK[self.verbosity] < _VERBOSITY_RANK[level]:
            return

        duration = (
            ""
            if elapsed_seconds is None
            else f" {_format_duration(elapsed_seconds):>9}"
        )
        detail_text = " ".join(f"{key}={value}" for key, value in event.details.items())
        suffix = "  ".join(part for part in (message, detail_text) if part)
        suffix = f"  {suffix}" if suffix else ""
        line = f"  {stage:<12} {status:<10}{duration}{suffix}"
        if self.console is None:
            print(line, file=self.stream, flush=True)
        else:
            status_style = {
                "completed": "green",
                "cache_hit": "bold green",
                "cache_miss": "yellow",
                "waiting": "yellow",
                "warning": "bold magenta",
                "failed": "bold red",
                "started": "cyan",
            }[status]
            rendered = Text(f"  {stage:<12} ", style="bold")
            rendered.append(f"{status:<10}", style=status_style)
            rendered.append(duration, style="dim")
            rendered.append(suffix)
            self.console.print(rendered, soft_wrap=True)

    def finish(
        self,
        *,
        details: Mapping[str, str | int | float | bool] | None = None,
    ) -> CompilationReport:
        """结束本次计时、输出摘要并交付不可变事件报告。"""
        total = perf_counter() - self.started_at
        self.event(
            "total",
            "completed",
            elapsed_seconds=total,
            details=details,
            level="summary",
        )
        return CompilationReport(
            operation=self.operation,
            name=self.name,
            target=self.target,
            total_seconds=total,
            events=tuple(self.events),
        )

    def debug_output(self, text: str) -> None:
        """仅在调试详细程度下显示外部工具输出行。

        CMake output still goes to its durable log regardless of verbosity;
        this method merely mirrors the same bytes to the selected terminal.
        """
        if self.verbosity == "debug":
            line = f"    {text.rstrip()}"
            if self.console is None:
                print(line, file=self.stream, flush=True)
            else:
                self.console.print(Text(line, style="dim"), soft_wrap=True)


@dataclass(frozen=True)
class OperationContext:
    """单次操作的显式存储、缓存策略和报告设置。"""

    store: Path | None = None
    """可写缓存根；None表示由操作持有临时工作目录。"""
    cache: Literal["reuse", "refresh", "readonly"] = "reuse"
    """复用、重建或只读；只读必须给出显式store。"""
    verbosity: CompilationVerbosity = "quiet"
    """编译事件的终端报告详细程度。"""
    color: bool = True
    """是否启用终端报告颜色。"""

    parallel_jobs: int | None = None
    """CMake构建并发；不改变目标内容身份。"""
    build_verbose: bool = False
    """是否记录实际编译与链接命令。"""
    stream_output: bool = True
    """是否同步CMake输出；完整日志仍保存。"""

    def __post_init__(self) -> None:
        """验证缓存与输出控制，固定缓存根的绝对位置；调度和日志不参与产物身份。"""
        if self.parallel_jobs is not None and (
            type(self.parallel_jobs) is not int or self.parallel_jobs < 1
        ):
            raise ValueError(
                "OperationContext.parallel_jobs must be a positive integer"
            )
        if not isinstance(self.build_verbose, bool) or not isinstance(
            self.stream_output, bool
        ):
            raise TypeError("OperationContext build output controls must be bool")
        if self.store is not None:
            object.__setattr__(self, "store", Path(self.store).resolve())
        if self.cache not in ("reuse", "refresh", "readonly"):
            raise ValueError(f"Unsupported cache policy: {self.cache!r}")
        if self.cache == "readonly" and self.store is None:
            raise ValueError("A readonly operation requires an explicit store")
        if self.verbosity not in ("quiet", "summary", "detailed", "debug"):
            raise ValueError(f"Unsupported verbosity: {self.verbosity!r}")
        if not isinstance(self.color, bool):
            raise TypeError("OperationContext.color must be bool")
