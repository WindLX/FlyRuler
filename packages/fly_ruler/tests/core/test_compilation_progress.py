"""Terminal verbosity and structured compilation-report regressions."""

from __future__ import annotations

from io import StringIO
from pathlib import Path
from typing import cast

import fly_ruler_core as core
import pytest
from fly_ruler_core import api as fr
from fly_ruler_core import operation, runtime, targets
from fly_ruler_core.operation import _CompilationReporter


class _TtyBuffer(StringIO):
    """In-memory stream that lets Rich exercise its terminal color path."""

    def isatty(self) -> bool:
        return True


@fr.block
def _ProgressPlant() -> None:
    command = fr.input("command", (1,))
    state = fr.state("state", (1,))
    fr.output("state_out", state)
    fr.effect("state_energy", state * state)
    fr.dynamics({state: command})


@fr.system
def _ProgressSystem() -> None:
    command = fr.input("command", (1,))
    plant = _ProgressPlant("plant")
    command >> plant.command
    fr.export(state=plant.state_out)


def test_quiet_compile_retains_report_without_terminal_output(
    capsys: pytest.CaptureFixture[str],
) -> None:
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                _ProgressSystem.build("_ProgressSystem"),
                context=core.OperationContext(verbosity="quiet"),
            ),
            context=core.OperationContext(verbosity="quiet"),
        )
    )

    assert capsys.readouterr().err == ""
    assert model.compilation_report is not None
    assert model.compilation_report.operation == "compile"
    assert model.compilation_report.target == "casadi"
    assert {event.stage for event in model.compilation_report.events} >= {
        "program",
        "total",
    }


def test_detailed_compile_reports_cold_stages_and_model_statistics(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                _ProgressSystem.build("_ProgressSystem"),
                context=core.OperationContext(
                    store=tmp_path, verbosity="detailed", color=False
                ),
            ),
            context=core.OperationContext(
                store=tmp_path, verbosity="detailed", color=False
            ),
        )
    )

    output = capsys.readouterr().err
    assert "FlyRuler compile: _ProgressSystem [casadi]" in output
    assert "program      cache_miss" in output
    assert "artifact     completed" in output
    assert "total        completed" in output
    assert "x=1" in output
    assert "u=1" in output
    assert "effects=1" in output
    assert "cache=miss" in output
    assert model.compilation_report is not None
    assert model.compilation_report.total_seconds >= 0.0
    intervals = [
        (event.stage, event.status) for event in model.compilation_report.events
    ]
    assert (
        intervals.index(("program", "started"))
        < intervals.index(("program", "completed"))
        < intervals.index(("artifact", "started"))
    )
    assert model.n_e == 1


def test_summary_compile_reports_warm_backend_cache_hit(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                _ProgressSystem.build("_ProgressSystem"),
                context=core.OperationContext(store=tmp_path),
            ),
            context=core.OperationContext(store=tmp_path),
        )
    )
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                _ProgressSystem.build("_ProgressSystem"),
                context=core.OperationContext(
                    store=tmp_path, verbosity="summary", color=False
                ),
            ),
            context=core.OperationContext(
                store=tmp_path, verbosity="summary", color=False
            ),
        )
    )

    output = capsys.readouterr().err
    assert "program      cache_hit" in output
    assert "rust" not in output
    assert "total        completed" in output
    assert "cache=hit" in output
    assert model.artifact is not None and model.artifact.cache_hit
    assert model.compilation_report is not None
    assert any(
        event.stage == "program" and event.status == "cache_hit"
        for event in model.compilation_report.events
    )


def test_compiler_rejects_unknown_verbosity() -> None:
    with pytest.raises(ValueError, match="Unsupported verbosity"):
        core.OperationContext(verbosity=cast(operation.CompilationVerbosity, "verbose"))


def test_progress_uses_rich_color_by_default_on_a_terminal() -> None:
    stream = _TtyBuffer()
    reporter = _CompilationReporter(
        "compile", "demo", "numpy", "summary", stream=stream
    )
    reporter.event("backend", "cache_hit", level="summary")
    reporter.finish(details={"cache": "hit"})

    output = stream.getvalue()
    assert "\x1b[" in output
    assert "cache_hit" in output


def test_progress_color_can_be_disabled_explicitly() -> None:
    stream = _TtyBuffer()
    reporter = _CompilationReporter(
        "compile", "demo", "numpy", "summary", color=False, stream=stream
    )
    reporter.event("program", "cache_miss", level="summary")
    reporter.finish(details={"cache": "miss"})

    output = stream.getvalue()
    assert "\x1b[" not in output
    assert "program      cache_miss" in output


def test_failure_event_renders_even_when_verbosity_is_quiet() -> None:
    """回归：native 构建失败的原因必须在默认 quiet 下也可见。"""
    stream = StringIO()
    reporter = _CompilationReporter(
        "compile", "demo", "native", "quiet", color=False, stream=stream
    )
    reporter.event(
        "cmake_configure",
        "failed",
        message="log=/tmp/configure.log\nCMake Error at CMakeLists.txt:12",
        always=True,
    )

    output = stream.getvalue()
    assert "cmake_configure failed" in output
    assert "CMake Error at CMakeLists.txt:12" in output


def test_detailed_event_stays_hidden_when_verbosity_is_quiet() -> None:
    stream = StringIO()
    reporter = _CompilationReporter(
        "compile", "demo", "native", "quiet", color=False, stream=stream
    )
    reporter.event("cmake_build", "completed", level="detailed")

    assert stream.getvalue() == ""
    assert targets.Px4Target().module_name == "flyruler_model"
