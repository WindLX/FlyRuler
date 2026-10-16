from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path
from unittest.mock import patch

import casadi as ca
import fly_ruler_core as fr
import numpy as np
import pytest
from fly_ruler_core.artifacts.store import SCHEMA_VERSION
from fly_ruler_core.codegen.casadi.native import cmake_path
from jinja2 import Environment, FileSystemLoader, StrictUndefined
from numpy.typing import NDArray

_NATIVE_TEMPLATES = (
    Path(__file__).resolve().parents[3]
    / "python"
    / "fly_ruler_core"
    / "codegen"
    / "casadi"
    / "templates"
    / "native_python"
)


def _make_model(
    *, cache_policy: fr.ArtifactCachePolicy = "reuse", artifact_dir: Path | None = None
) -> fr.CasadiModel:
    @fr.block
    def Plant() -> None:
        u = fr.input("u", 1)
        x = fr.state("x", 1)
        gain = fr.param("gain", default=[-2.0])
        table = fr.resource.interpolator(
            name="table",
            grid_points=[np.array([0.0, 1.0, 2.0])],
            values=np.array([0.0, 1.0, 4.0]),
        )
        interpolated = table(u)
        fr.output("y", 3.0 * x + 4.0 * u + interpolated)
        fr.effects(interpolated=interpolated)
        fr.dynamics({x: gain * x + u + interpolated})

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
            cache_policy=cache_policy,
            artifact_dir=artifact_dir or fr.CompilerSpec().artifact_dir,
        )
    ).compile(Sys.build("Sys"), target=fr.targets.casadi)


def _vectors(
    model: fr.CasadiModel,
) -> tuple[
    NDArray[np.float64],
    NDArray[np.float64],
    NDArray[np.float64],
    NDArray[np.float64],
]:
    x = model.x.build({"Root.plant::x": [1.0]})
    xd = model.xd.build()
    u = model.u.build({"Root::u": [0.5]})
    p = model.p.build({"Root.plant::gain": [-2.0]})
    return (
        np.asarray(x, dtype=np.float64).reshape(-1),
        np.asarray(xd, dtype=np.float64).reshape(-1),
        np.asarray(u, dtype=np.float64).reshape(-1),
        np.asarray(p, dtype=np.float64).reshape(-1),
    )


@pytest.mark.skipif(shutil.which("cmake") is None, reason="cmake is not installed")
def test_native_discrete_outputs_match_casadi(tmp_path: Path) -> None:
    model = _make_model(artifact_dir=tmp_path / "cache")
    continuous_function = model.function_set.continuous
    discrete_function = model.function_set.discrete
    assert continuous_function.sz_arg() > continuous_function.n_in()
    assert continuous_function.sz_res() > continuous_function.n_out()
    assert discrete_function.sz_arg() > discrete_function.n_in()
    assert discrete_function.sz_res() > discrete_function.n_out()
    compiler = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path / "cache"))
    native = compiler.convert(model, target=fr.targets.NativeTarget())

    x, xd, u, p = _vectors(model)

    expected_continuous = model.continuous_fn(0.0, x, xd, u, p)
    expected_x, expected_xd, expected_y, expected_effects = model.discrete_fn(
        0.0, x, xd, u, p
    )
    native_continuous = native.continuous_fn(0.0, x, xd, u, p)
    constrained = native.constrain_fn(0.0, x, xd, u, p)
    for _ in range(32):
        x_next, xd_next, y, effects = native.discrete_fn(0.0, x, xd, u, p)

    for actual, expected in zip(native_continuous, expected_continuous, strict=True):
        np.testing.assert_allclose(actual, np.asarray(ca.DM(expected)).reshape(-1))
    np.testing.assert_allclose(constrained, np.asarray(x).reshape(-1))
    np.testing.assert_allclose(x_next, np.asarray(ca.DM(expected_x)).reshape(-1))
    np.testing.assert_allclose(xd_next, np.asarray(ca.DM(expected_xd)).reshape(-1))
    np.testing.assert_allclose(y, np.asarray(ca.DM(expected_y)).reshape(-1))
    np.testing.assert_allclose(effects, np.asarray(ca.DM(expected_effects)).reshape(-1))

    assert native.artifact is not None
    assert model.n_e == 1
    assert native.n_e == 1
    manifest = json.loads(native.artifact.manifest_path.read_text(encoding="utf-8"))
    assert manifest["schema_version"] == SCHEMA_VERSION
    assert manifest["key"] == native.artifact.key
    assert manifest["metadata"]["module_name"].startswith("_fly_ruler_native_")
    assert model.artifact is not None
    assert native.artifact.dependency("program").key == model.artifact.key
    wrapper = native.artifact.file(fr.ArtifactFile.WRAPPER_SOURCE).read_text(
        encoding="utf-8"
    )
    assert "std::vector<std::vector<const casadi_real*>> arg_pool" in wrapper
    assert "std::vector<std::vector<casadi_real*>> res_pool" in wrapper
    assert "continuous_fn(arg.data(), res.data()" in wrapper
    assert "discrete_fn(arg.data(), res.data()" in wrapper
    assert "const casadi_real* arg[5]" not in wrapper
    assert set(manifest["files"]) == {
        "native_module",
        "generated_c_source",
        "generated_c_units",
        "generated_c_header",
        "wrapper_source",
        "cmake_project",
        "model_info",
        "configure_log",
        "build_log",
    }
    assert not ({"module", "core_artifact", "source_checksums"} & manifest.keys())
    with patch(
        "fly_ruler_core.codegen.casadi.native.generate_native_code",
        side_effect=AssertionError("native generation must not run on a cache hit"),
    ):
        cached = compiler.convert(model, target=fr.targets.NativeTarget())
    assert cached.artifact is not None
    assert cached.artifact.cache_hit

    restored = fr.Compiler(
        fr.CompilerSpec(artifact_dir=tmp_path / "cache", cache_policy="readonly")
    ).convert(model, target=fr.targets.NativeTarget())
    restored_x = restored.discrete_fn(0.0, x, xd, u, p).x_next
    np.testing.assert_allclose(restored_x, x_next)


@pytest.mark.skipif(shutil.which("cmake") is None, reason="cmake is not installed")
def test_memory_model_requires_off_native_codegen(tmp_path: Path) -> None:
    model = _make_model(cache_policy="off")
    assert model.artifact is None
    native = fr.Compiler(fr.CompilerSpec(cache_policy="off")).convert(
        model, target=fr.targets.NativeTarget()
    )
    assert native.artifact is None


@pytest.mark.skipif(shutil.which("cmake") is None, reason="cmake is not installed")
def test_native_vectorized_discrete_outputs_are_batched_arrays(
    tmp_path: Path,
) -> None:
    model = _make_model(artifact_dir=tmp_path / "cache")
    native = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path / "cache")).convert(
        model,
        target=fr.targets.NativeBatchTarget(batch_size=4, num_threads=2),
    )

    x_single, xd_single, u_single, p_single = _vectors(model)
    x = np.tile(np.asarray(x_single), (4, 1))
    xd_single_arr = np.asarray(xd_single)
    xd = np.tile(xd_single_arr, (4, 1)) if xd_single_arr.size else np.zeros((4, 0))
    u = np.tile(np.asarray(u_single), (4, 1))
    p = np.tile(np.asarray(p_single), (4, 1))

    expected_x, expected_xd, expected_y, expected_effects = model.discrete_fn(
        0.0, x_single, xd_single, u_single, p_single
    )
    result = native.discrete_fn(0.0, x, xd, u, p)
    x_next, xd_next, y, effects = result

    assert x_next.shape == (4, model.n_x)
    assert xd_next.shape == (4, model.n_xd)
    assert y.shape == (4, model.n_y)
    assert effects.shape == (4, model.n_e)
    np.testing.assert_allclose(x_next[0], np.asarray(ca.DM(expected_x)).reshape(-1))
    np.testing.assert_allclose(xd_next[0], np.asarray(ca.DM(expected_xd)).reshape(-1))
    np.testing.assert_allclose(y[0], np.asarray(ca.DM(expected_y)).reshape(-1))
    np.testing.assert_allclose(
        effects[0], np.asarray(ca.DM(expected_effects)).reshape(-1)
    )


@pytest.mark.skipif(shutil.which("cmake") is None, reason="cmake is not installed")
def test_native_codegen_reports_cmake_output_and_warm_cache(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    model = _make_model(artifact_dir=tmp_path / "artifacts")
    native = fr.Compiler(
        fr.CompilerSpec(
            artifact_dir=tmp_path / "artifacts", verbosity="debug", color=False
        )
    ).convert(model, target=fr.targets.NativeTarget())

    cold_output = capsys.readouterr().err
    assert "FlyRuler compile:" in cold_output
    assert "[native]" in cold_output
    assert "native_source completed" in cold_output
    assert "casadi_c     completed" in cold_output
    assert "cmake_configure started" in cold_output
    assert "cmake_configure completed" in cold_output
    assert "cmake_build  completed" in cold_output
    assert "total        completed" in cold_output
    assert native.compilation_report is not None
    assert native.compilation_report.target == "native"

    cached = fr.Compiler(
        fr.CompilerSpec(
            artifact_dir=tmp_path / "artifacts", verbosity="summary", color=False
        )
    ).convert(model, target=fr.targets.NativeTarget())
    warm_output = capsys.readouterr().err
    assert "cache=hit" in warm_output
    assert "cmake_build" not in warm_output
    assert cached.artifact is not None and cached.artifact.cache_hit


def test_cmake_path_normalizes_windows_separators() -> None:
    assert cmake_path(r"D:\a\_temp\venv\Lib\site-packages") == (
        "D:/a/_temp/venv/Lib/site-packages"
    )
    assert cmake_path(Path("relative/dir")) == "relative/dir"


def test_native_cmake_lists_has_no_windows_escape() -> None:
    """回归：Windows 路径里的 `\\a` 曾让 CMake 报 Invalid character escape。"""
    templates = Environment(
        loader=FileSystemLoader(_NATIVE_TEMPLATES),
        undefined=StrictUndefined,
        autoescape=False,
        keep_trailing_newline=True,
    )
    rendered = templates.get_template("CMakeLists.txt.jinja2").render(
        C_SOURCES=("units/kernel_0.c", "units/model_api.c"),
        MODULE_NAME="_fly_ruler_native_deadbeef",
        BUILD_TYPE="Release",
        PYBIND11_CMAKE_DIR=cmake_path(
            r"D:\a\_temp\venv\Lib\site-packages\pybind11\share\cmake\pybind11"
        ),
        ENABLE_OPENMP="OFF",
        OUTPUT_DIR=cmake_path(r"D:\a\_temp\flyruler-native-abcd\src"),
        CASADI_INCLUDE=cmake_path(r"D:\a\_temp\venv\Lib\site-packages\casadi\include"),
    )

    assert "\\" not in rendered
    assert "D:/a/_temp/venv/Lib/site-packages/pybind11/share/cmake/pybind11" in rendered
    assert "foreach(CONFIG_TYPE IN LISTS CMAKE_CONFIGURATION_TYPES)" in rendered
    assert (
        'RUNTIME_OUTPUT_DIRECTORY_${CONFIG_UPPER} "D:/a/_temp/flyruler-native-abcd/src"'
        in rendered
    )


def test_native_wrapper_avoids_posix_ssize_t() -> None:
    """回归：MSVC 没有 POSIX 的 `ssize_t`，生成代码只能用 `py::ssize_t`。"""
    source = (_NATIVE_TEMPLATES / "wrapper.cpp.jinja2").read_text(encoding="utf-8")

    assert "std::vector<py::ssize_t>" in source
    assert "std::vector<ssize_t>" not in source


@pytest.mark.skipif(sys.platform != "linux", reason="Linux compiler/linker flags")
@pytest.mark.parametrize("batch", [False, True])
def test_native_build_options_real_flags_cache_and_numerics(
    tmp_path: Path, batch: bool
) -> None:
    from fly_ruler_core.targets import NativeBuildOptions

    compiler = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path))
    model = _make_model(artifact_dir=tmp_path)
    defines = {
        "CMAKE_C_COMPILER": "cc",
        "CMAKE_CXX_COMPILER": "c++",
        "CMAKE_C_FLAGS_RELEASE": "-O1 -DNDEBUG",
        "CMAKE_CXX_FLAGS_RELEASE": "-O1 -DNDEBUG",
        "CMAKE_MODULE_LINKER_FLAGS": "-Wl,--as-needed",
        "CMAKE_INTERPROCEDURAL_OPTIMIZATION": "OFF",
        "CMAKE_EXPORT_COMPILE_COMMANDS": "ON",
    }
    options = NativeBuildOptions(
        parallel_jobs=2, verbose=True, generator="Unix Makefiles", cmake_defines=defines
    )
    target = (
        fr.targets.NativeBatchTarget(2, build=options)
        if batch
        else fr.targets.NativeTarget(build=options)
    )
    native = compiler.convert(model, target=target)
    assert native.artifact is not None
    log = native.artifact.file(fr.ArtifactFile.BUILD_LOG).read_text()
    assert "-O1 -DNDEBUG" in log
    assert "-flto" not in log
    assert "-O3" not in log
    assert "--as-needed" in log
    assert native.compilation_report is not None
    started = next(
        e
        for e in native.compilation_report.events
        if e.stage == "cmake_build" and e.status == "started"
    )
    assert "--parallel 2 --verbose" in str(started.details)
    x, xd, u, p = _vectors(model)
    args = (
        tuple(np.tile(value, (2, 1)) for value in (x, xd, u, p))
        if batch
        else (x, xd, u, p)
    )
    result = native.discrete_fn(0.0, *args)
    expected = model.discrete_fn(0.0, x, xd, u, p)
    for actual, reference in zip(result, expected, strict=True):
        np.testing.assert_allclose(
            actual[0] if batch else actual, np.asarray(reference).reshape(-1)
        )
    scheduling = NativeBuildOptions(
        parallel_jobs=1, generator="Unix Makefiles", cmake_defines=defines
    )
    cached = compiler.convert(
        model,
        target=fr.targets.NativeBatchTarget(2, build=scheduling)
        if batch
        else fr.targets.NativeTarget(build=scheduling),
    )
    assert cached.artifact is not None and cached.artifact.cache_hit
    assert cached.artifact.key == native.artifact.key
    if not batch:
        changed = compiler.convert(
            model,
            target=fr.targets.NativeTarget(
                build=NativeBuildOptions(
                    cmake_defines=defines | {"CMAKE_C_FLAGS_RELEASE": "-O0 -DNDEBUG"},
                    generator="Unix Makefiles",
                )
            ),
        )
        assert changed.artifact is not None and not changed.artifact.cache_hit
        assert changed.artifact.key != native.artifact.key
