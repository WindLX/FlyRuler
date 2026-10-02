from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import fly_ruler_core as fr
import numpy as np
import pytest


def _make_model(artifact_dir: Path | None = None) -> fr.CasadiModel:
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
        fr.effects(interpolated=interpolated)
        fr.dynamics({x: -2.0 * x + u + interpolated})

    @fr.system
    def Sys() -> None:
        u = fr.input("u", 1)
        plant = Plant("plant")
        u >> plant.u
        fr.export(y=plant.y)

    return fr.Compiler(
        fr.CompilerSpec(
            integrator="rk4",
            dt=0.01,
            artifact_dir=artifact_dir or fr.CompilerSpec().artifact_dir,
        )
    ).compile(Sys.build("Sys"), target=fr.targets.casadi)


def test_export_cpp_project_generates_expected_layout(tmp_path: Path) -> None:
    model = _make_model()
    output_dir = tmp_path / "cpp_model"
    project = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path / "artifacts")).export(
        model,
        target=fr.targets.CppTarget(project_name="demo_model"),
        output_dir=output_dir,
    )

    assert project.output_dir == output_dir
    assert project.target == "cpp_project"
    assert project.artifact is not None
    assert model.artifact is not None
    assert project.artifact.metadata["target"] == "cpp_project"
    assert project.artifact.dependency("program").key == model.artifact.key
    assert project.artifact.file(fr.ArtifactFile.CMAKE_PROJECT).is_file()
    assert (output_dir / "CMakeLists.txt").exists()
    assert (output_dir / "README.md").exists()
    assert (output_dir / "include" / "flyruler_model.hpp").exists()
    assert (output_dir / "src" / "flyruler_model.cpp").exists()
    assert (output_dir / "generated" / "combined.c").exists()
    assert (output_dir / "generated" / "combined.h").exists()
    assert (output_dir / "examples" / "smoke.cpp").exists()
    assert "pybind11" not in (output_dir / "CMakeLists.txt").read_text()
    wrapper_header = (output_dir / "include" / "flyruler_model.hpp").read_text()
    wrapper_source = (output_dir / "src" / "flyruler_model.cpp").read_text()
    assert "continuous_arg_" in wrapper_header
    assert "continuous_res_" in wrapper_header
    assert "static constexpr int N_E = 1;" in wrapper_header
    assert "N_EFFECTS" not in wrapper_header
    assert "discrete_fn(discrete_arg_.data(), discrete_res_.data()" in wrapper_source
    assert "const double* arg[5]" not in wrapper_source

    info = json.loads((output_dir / "metadata" / "model_info.json").read_text())
    assert info["target"] == "cpp_project"
    assert info["n_x"] == model.n_x
    assert info["n_u"] == model.n_u
    assert info["n_e"] == model.n_e == 1
    assert "cmake -S" in project.build_hint


@pytest.mark.skipif(shutil.which("cmake") is None, reason="cmake is not installed")
def test_cpp_project_builds_and_smoke_runs(tmp_path: Path) -> None:
    model = _make_model()
    output_dir = tmp_path / "cpp_model"
    fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path / "artifacts")).export(
        model,
        target=fr.targets.CppTarget(project_name="demo_model"),
        output_dir=output_dir,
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
    executable = build_dir / "demo_model_smoke"
    result = subprocess.run(
        [str(executable)],
        check=True,
        capture_output=True,
        text=True,
    )
    assert "x_next" in result.stdout
    assert "y" in result.stdout


def test_export_px4_module_generates_external_module_layout(tmp_path: Path) -> None:
    model = _make_model()
    output_dir = tmp_path / "px4_external"
    project = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path / "artifacts")).export(
        model,
        target=fr.targets.Px4Target(
            project_name="FlyRuler PX4 Demo", module_name="flyruler_demo"
        ),
        output_dir=output_dir,
    )

    module_dir = output_dir / "src" / "modules" / "flyruler_demo"
    root_cmake = output_dir / "CMakeLists.txt"
    module_cmake = module_dir / "CMakeLists.txt"
    module_cpp = module_dir / "flyruler_demo.cpp"

    assert project.target == "px4_module"
    assert root_cmake.exists()
    assert module_cmake.exists()
    assert module_cpp.exists()
    assert (module_dir / "generated" / "combined.c").exists()
    assert (module_dir / "generated" / "combined.h").exists()
    assert (module_dir / "metadata" / "model_info.json").exists()
    assert (module_dir / "flyruler_model.hpp").exists()
    assert (module_dir / "flyruler_model.cpp").exists()

    assert "modules/flyruler_demo" in root_cmake.read_text()
    module_cmake_text = module_cmake.read_text()
    assert "px4_add_module" in module_cmake_text
    assert "EXTERNAL" in module_cmake_text
    assert "MODULE modules__flyruler_demo" in module_cmake_text
    assert "MAIN flyruler_demo" in module_cmake_text
    assert "flyruler_demo_main" in module_cpp.read_text()
    assert "FlyRulerModel::N_E" in module_cpp.read_text()
    assert "make px4_sitl EXTERNAL_MODULES_LOCATION" in project.build_hint

    info = json.loads((module_dir / "metadata" / "model_info.json").read_text())
    assert info["target"] == "px4_module"
    assert info["module_name"] == "flyruler_demo"
    assert info["n_e"] == model.n_e == 1


def test_export_accepts_project_target(tmp_path: Path) -> None:
    model = _make_model()
    project = fr.Compiler(fr.CompilerSpec(cache_policy="off")).export(
        model, target=fr.targets.CppTarget(), output_dir=tmp_path / "cpp"
    )
    assert project.target == "cpp_project"


def test_project_codegen_reports_cold_and_warm_stages(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    model = _make_model(tmp_path / "artifacts")
    compiler = fr.Compiler(
        fr.CompilerSpec(
            artifact_dir=tmp_path / "artifacts", verbosity="detailed", color=False
        )
    )
    first = compiler.export(
        model,
        target=fr.targets.CppTarget(),
        output_dir=tmp_path / "first",
    )

    cold_output = capsys.readouterr().err
    assert "FlyRuler codegen:" in cold_output
    assert "[cpp_project]" in cold_output
    assert "project      cache_miss" in cold_output
    assert "casadi_c     completed" in cold_output
    assert "templates    completed" in cold_output
    assert "export       completed" in cold_output
    assert "total        completed" in cold_output
    assert first.compilation_report.operation == "codegen"
    assert first.compilation_report.target == "cpp_project"

    second = fr.Compiler(
        fr.CompilerSpec(
            artifact_dir=tmp_path / "artifacts", verbosity="summary", color=False
        )
    ).export(
        model,
        target=fr.targets.CppTarget(),
        output_dir=tmp_path / "first",
        overwrite=True,
    )
    warm_output = capsys.readouterr().err
    assert "project      cache_hit" in warm_output
    assert "casadi_c" not in warm_output
    assert second.artifact is not None and second.artifact.cache_hit
