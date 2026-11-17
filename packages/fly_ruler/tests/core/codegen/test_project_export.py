from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import fly_ruler_core as core
import numpy as np
import pytest
from fly_ruler_core import api as fr
from fly_ruler_core import runtime, targets


def _make_model(artifact_dir: Path | None = None) -> runtime.CasadiModel:
    @fr.block
    def Plant() -> None:
        u = fr.input("u", 1)
        x = fr.state("x", 1)
        table = fr.resource.interpolator(
            name="table",
            grid_points=[np.array([0.0, 1.0, 2.0])],
            values=np.array([0.0, 1.0, 4.0]),
        )
        interpolated = table(u)
        fr.output("y", x + interpolated)
        fr.effect("interpolated", interpolated)
        fr.dynamics({x: -2.0 * x + u + interpolated})

    @fr.system
    def Sys() -> None:
        u = fr.input("u", 1)
        plant = Plant("plant")
        u >> plant.u
        fr.export(y=plant.y)

    return runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                Sys.build("Sys"),
                settings=core.ModelSettings(integrator="rk4", dt=0.01),
                context=core.OperationContext(store=artifact_dir),
            ),
            target=targets.casadi,
            context=core.OperationContext(store=artifact_dir),
        )
    )


@pytest.mark.skipif(shutil.which("cmake") is None, reason="cmake is not installed")
def test_cpp_project_builds_and_smoke_runs(tmp_path: Path) -> None:
    model = _make_model()
    output_dir = tmp_path / "cpp_model"
    project = core.projects.export(
        model.target_program,
        target=targets.CppTarget(project_name="demo_model"),
        output_dir=output_dir,
        context=core.OperationContext(store=tmp_path / "artifacts"),
    )

    build_dir = output_dir / "build"
    subprocess.run(
        ["cmake", "-S", str(output_dir), "-B", str(build_dir)],
        check=True,
        capture_output=True,
        text=True,
    )
    subprocess.run(
        ["cmake", "--build", str(build_dir)],
        check=True,
        capture_output=True,
        text=True,
    )
    executable = build_dir / project.description.smoke_target
    result = subprocess.run(
        [
            str(executable),
            str(project.artifact.file(core.artifacts.ArtifactFile.NATIVE_RESOURCES)),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    assert "x_next" in result.stdout
    assert "y" in result.stdout


def test_project_codegen_reports_cold_and_warm_stages(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    model = _make_model(tmp_path / "artifacts")
    compiler_context = core.OperationContext(
        store=tmp_path / "artifacts", verbosity="detailed", color=False
    )
    first = core.projects.export(
        model.target_program,
        target=targets.CppTarget(),
        output_dir=tmp_path / "first",
        context=compiler_context,
    )

    capsys.readouterr()
    assert first.compilation_report is not None
    cold_events = {
        (event.stage, event.status) for event in first.compilation_report.events
    }
    assert ("casadi_c", "completed") in cold_events
    assert ("templates", "completed") in cold_events
    assert not first.artifact.cache_hit
    assert first.compilation_report.operation == "codegen"
    assert first.compilation_report.target == "cpp_project"

    second = core.projects.export(
        model.target_program,
        target=targets.CppTarget(),
        output_dir=tmp_path / "first",
        overwrite=True,
        context=core.OperationContext(
            store=tmp_path / "artifacts", verbosity="summary", color=False
        ),
    )
    capsys.readouterr()
    assert second.compilation_report is not None
    warm_events = {
        (event.stage, event.status) for event in second.compilation_report.events
    }
    assert ("project", "cache_hit") in warm_events
    assert not any(
        event.stage == "casadi_c" for event in second.compilation_report.events
    )
    assert second.artifact is not None and second.artifact.cache_hit
