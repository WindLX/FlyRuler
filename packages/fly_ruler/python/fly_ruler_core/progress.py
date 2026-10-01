"""Structured progress events for backend compilation and second-stage codegen.

FlyRuler is primarily a library, so compilation must remain silent unless the
caller explicitly opts in.  At the same time, large aircraft models make a
single undifferentiated pause unacceptable: users need to know whether the
process is waiting for an artifact lock, compiling the Rust plan, lowering a
backend, reconstructing CasADi functions, or invoking a native toolchain.

This module provides the shared data model and terminal renderer for those
stages.  Numerical/compiler modules report typed events; they do not print
directly.  ``CompilationReport`` therefore remains useful when terminal output
is disabled and gives future IDE/graph integrations a stable source of timing
and cache information.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass, field
from time import perf_counter
from typing import Literal, TextIO

from rich.console import Console
from rich.text import Text

type CompilationVerbosity = Literal["quiet", "summary", "detailed", "debug"]
type CompilationEventLevel = Literal["summary", "detailed", "debug"]
type CompilationEventStatus = Literal[
    "started",
    "completed",
    "cache_hit",
    "cache_miss",
    "waiting",
    "warning",
    "failed",
]

_VERBOSITY_RANK: dict[CompilationVerbosity, int] = {
    "quiet": 0,
    "summary": 1,
    "detailed": 2,
    "debug": 3,
}


@dataclass(frozen=True)
class CompilationEvent:
    """One completed observation in a compile or codegen operation."""

    stage: str
    status: CompilationEventStatus
    elapsed_seconds: float | None = None
    message: str = ""
    details: dict[str, str | int | float | bool] = field(default_factory=dict)


@dataclass(frozen=True)
class CompilationReport:
    """Structured result retained by a compiled model or generated project."""

    operation: Literal["compile", "codegen"]
    name: str
    target: str
    total_seconds: float
    events: tuple[CompilationEvent, ...]


class _CompilationReporter:
    """Collect events and optionally render them to a terminal stream.

    The reporter deliberately measures only boundaries visible to Python.  A
    ``rust`` event measures the complete PyO3 compiler call, while later events
    measure Python lowering, CasADi graph construction, or external processes.
    Timings are runtime observations and never enter content-addressed keys or
    serialized compiled plans.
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
        # Rich owns terminal capability detection. With color enabled it emits
        # ANSI only for a real color-capable terminal; redirected logs and test
        # capture remain plain text. Setting color=False bypasses Rich entirely
        # so applications embedding FlyRuler can guarantee simple text output.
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
        status: CompilationEventStatus,
        *,
        elapsed_seconds: float | None = None,
        message: str = "",
        details: dict[str, str | int | float | bool] | None = None,
        level: CompilationEventLevel = "detailed",
    ) -> None:
        """Record an event and render it when the selected level permits."""
        event = CompilationEvent(
            stage=stage,
            status=status,
            elapsed_seconds=elapsed_seconds,
            message=message,
            details=details or {},
        )
        self.events.append(event)
        if _VERBOSITY_RANK[self.verbosity] < _VERBOSITY_RANK[level]:
            return

        duration = (
            ""
            if elapsed_seconds is None
            else f" {self._format_duration(elapsed_seconds):>9}"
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
        details: dict[str, str | int | float | bool] | None = None,
    ) -> CompilationReport:
        """Finish the operation, print its summary, and freeze all events."""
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
        """Forward an external tool line only in debug mode.

        CMake output still goes to its durable log regardless of verbosity;
        this method merely mirrors the same bytes to the selected terminal.
        """
        if self.verbosity == "debug":
            line = f"    {text.rstrip()}"
            if self.console is None:
                print(line, file=self.stream, flush=True)
            else:
                self.console.print(Text(line, style="dim"), soft_wrap=True)

    @staticmethod
    def _format_duration(seconds: float) -> str:
        if seconds < 0.001:
            return f"{seconds * 1_000_000:.0f} us"
        if seconds < 1.0:
            return f"{seconds * 1000:.1f} ms"
        return f"{seconds:.2f} s"


__all__ = [
    "CompilationEvent",
    "CompilationReport",
    "CompilationVerbosity",
]
