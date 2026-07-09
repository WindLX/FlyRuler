from __future__ import annotations

import json
import shutil
import subprocess
from typing import Any, cast

import fly_ruler_core as fr
import pytest

from fly_ruler_std.blocks.continous import StateSpace
from fly_ruler_std.codegen import CodegenConfig, export_codegen_project


def _make_model() -> fr.CompiledModel[Any]:
    @fr.system
    def Sys():
        u = fr.input("u", (1,))
        plant = StateSpace(
            StateSpace.Config(xdim=1, udim=1, ydim=1),
            name="plant",
        )
        u >> plant.u
        fr.export(y=plant.y)

    builder = cast(fr.PyIrBuilder, Sys())
    return fr.Compiler(
        fr.CompilerSpec(
            backend=fr.backends.casadi,
            integrator="rk4",
            dt=0.01,
        )
    ).compile(builder)


def test_export_cpp_project_generates_expected_layout(tmp_path) -> None:
    model = _make_model()
    output_dir = tmp_path / "cpp_model"
    project = export_codegen_project(
        model,
        CodegenConfig(
            target="cpp_project",
            output_dir=output_dir,
            project_name="demo_model",
        ),
    )

    assert project.output_dir == output_dir
    assert project.target == "cpp_project"
    assert (output_dir / "CMakeLists.txt").exists()
    assert (output_dir / "README.md").exists()
    assert (output_dir / "include" / "flyruler_model.hpp").exists()
    assert (output_dir / "src" / "flyruler_model.cpp").exists()
    assert (output_dir / "src" / "combined.c").exists()
    assert (output_dir / "src" / "combined.h").exists()
    assert (output_dir / "examples" / "smoke.cpp").exists()
    assert "pybind11" not in (output_dir / "CMakeLists.txt").read_text()

    info = json.loads(project.metadata_path.read_text())
    assert info["target"] == "cpp_project"
    assert info["n_x"] == model.n_x
    assert info["n_u"] == model.n_u
    assert "cmake -S" in project.build_hint


@pytest.mark.skipif(shutil.which("cmake") is None, reason="cmake is not installed")
def test_cpp_project_builds_and_smoke_runs(tmp_path) -> None:
    model = _make_model()
    output_dir = tmp_path / "cpp_model"
    export_codegen_project(
        model,
        CodegenConfig(
            target="cpp_project",
            output_dir=output_dir,
            project_name="demo_model",
        ),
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


def test_export_px4_module_generates_external_module_layout(tmp_path) -> None:
    model = _make_model()
    output_dir = tmp_path / "px4_external"
    project = export_codegen_project(
        model,
        CodegenConfig(
            target="px4_module",
            output_dir=output_dir,
            project_name="FlyRuler PX4 Demo",
            module_name="flyruler_demo",
        ),
    )

    module_dir = output_dir / "src" / "modules" / "flyruler_demo"
    root_cmake = output_dir / "CMakeLists.txt"
    module_cmake = module_dir / "CMakeLists.txt"
    module_cpp = module_dir / "flyruler_demo.cpp"

    assert project.target == "px4_module"
    assert root_cmake.exists()
    assert module_cmake.exists()
    assert module_cpp.exists()
    assert (module_dir / "flyruler_model.hpp").exists()
    assert (module_dir / "flyruler_model.cpp").exists()
    assert (module_dir / "combined.c").exists()
    assert (module_dir / "combined.h").exists()
    assert project.metadata_path == module_dir / "model_info.json"

    assert "modules/flyruler_demo" in root_cmake.read_text()
    module_cmake_text = module_cmake.read_text()
    assert "px4_add_module" in module_cmake_text
    assert "EXTERNAL" in module_cmake_text
    assert "MODULE modules__flyruler_demo" in module_cmake_text
    assert "MAIN flyruler_demo" in module_cmake_text
    assert "flyruler_demo_main" in module_cpp.read_text()
    assert "make px4_sitl EXTERNAL_MODULES_LOCATION" in project.build_hint

    info = json.loads(project.metadata_path.read_text())
    assert info["target"] == "px4_module"
    assert info["module_name"] == "flyruler_demo"


def test_px4_module_rejects_vectorized_codegen(tmp_path) -> None:
    model = _make_model()
    with pytest.raises(ValueError, match="single-sample"):
        export_codegen_project(
            model,
            CodegenConfig(
                target="px4_module",
                output_dir=tmp_path / "px4_external",
                vectorize=True,
                batch_size=4,
            ),
        )


def test_codegen_rejects_project_target_for_native_loader(tmp_path) -> None:
    from fly_ruler_std.codegen import codegen

    model = _make_model()
    with pytest.raises(ValueError, match="export_codegen_project"):
        codegen(
            model,
            CodegenConfig(target="cpp_project", output_dir=tmp_path / "cpp"),
        )
