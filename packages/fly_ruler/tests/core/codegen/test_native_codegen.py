from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path
from unittest.mock import patch

import casadi as ca
import fly_ruler_core as core
import numpy as np
import pytest
from fly_ruler_core import artifacts, runtime, targets
from fly_ruler_core.artifacts.store import _SCHEMA_VERSION
from fly_ruler_core.codegen.casadi.native import _cmake_path
from fly_ruler_core.codegen.options import CompileOptions

from ..scenarios import make_native_model, native_vectors


@pytest.mark.skipif(shutil.which("cmake") is None, reason="cmake is not installed")
def test_native_discrete_outputs_match_casadi(tmp_path: Path) -> None:
    model = make_native_model(
        context=core.OperationContext(
            store=tmp_path / "cache", parallel_jobs=2, build_verbose=True
        )
    )
    continuous_function = model.function_set.continuous
    discrete_function = model.function_set.discrete
    assert continuous_function.sz_arg() > continuous_function.n_in()
    assert continuous_function.sz_res() > continuous_function.n_out()
    assert discrete_function.sz_arg() > discrete_function.n_in()
    assert discrete_function.sz_res() > discrete_function.n_out()
    compiler_context = core.OperationContext(
        store=tmp_path / "cache", parallel_jobs=2, build_verbose=True
    )
    native = runtime.bind(
        core.compiler.compile(
            model.program,
            target=targets.NativeTarget(),
            context=compiler_context,
            options=CompileOptions(
                prune_unused=model.target_program.description.prune_unused
            ),
        )
    )

    x, xd, u, p = native_vectors(model)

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
    assert manifest["schema_version"] == _SCHEMA_VERSION
    assert manifest["key"] == native.artifact.key
    assert model.artifact is not None
    assert native.program.plan_key == model.program.plan_key
    with patch(
        "fly_ruler_core.codegen.casadi.native._generate_native_code",
        side_effect=AssertionError("native generation must not run on a cache hit"),
    ):
        cached = runtime.bind(
            core.compiler.compile(
                model.program,
                target=targets.NativeTarget(),
                context=compiler_context,
                options=CompileOptions(
                    prune_unused=model.target_program.description.prune_unused
                ),
            )
        )
    assert cached.artifact is not None
    assert cached.artifact.cache_hit

    restored = runtime.bind(
        core.compiler.compile(
            model.program,
            target=targets.NativeTarget(),
            context=core.OperationContext(store=tmp_path / "cache", cache="readonly"),
            options=CompileOptions(
                prune_unused=model.target_program.description.prune_unused
            ),
        )
    )
    restored_x = restored.discrete_fn(0.0, x, xd, u, p).x_next
    np.testing.assert_allclose(restored_x, x_next)


@pytest.mark.skipif(shutil.which("cmake") is None, reason="cmake is not installed")
def test_memory_model_requires_off_native_codegen(tmp_path: Path) -> None:
    model = make_native_model()
    assert model.target_program.path.is_dir()
    native = runtime.bind(
        core.compiler.compile(
            model.program,
            target=targets.NativeTarget(),
            options=CompileOptions(
                prune_unused=model.target_program.description.prune_unused
            ),
        )
    )
    assert native.target_program.path.is_dir()


@pytest.mark.skipif(shutil.which("cmake") is None, reason="cmake is not installed")
def test_native_vectorized_discrete_outputs_are_batched_arrays(
    tmp_path: Path,
) -> None:
    model = make_native_model(
        context=core.OperationContext(
            store=tmp_path / "cache", parallel_jobs=2, build_verbose=True
        )
    )
    native = runtime.bind(
        core.compiler.compile(
            model.program,
            target=targets.NativeBatchTarget(batch_size=4, num_threads=2),
            context=core.OperationContext(
                store=tmp_path / "cache", parallel_jobs=2, build_verbose=True
            ),
            options=CompileOptions(
                prune_unused=model.target_program.description.prune_unused
            ),
        )
    )

    x_single, xd_single, u_single, p_single = native_vectors(model)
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
    model = make_native_model(
        context=core.OperationContext(store=tmp_path / "artifacts")
    )
    native = runtime.bind(
        core.compiler.compile(
            model.program,
            target=targets.NativeTarget(),
            context=core.OperationContext(
                store=tmp_path / "artifacts", verbosity="debug", color=False
            ),
            options=CompileOptions(
                prune_unused=model.target_program.description.prune_unused
            ),
        )
    )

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

    cached = runtime.bind(
        core.compiler.compile(
            model.program,
            target=targets.NativeTarget(),
            context=core.OperationContext(
                store=tmp_path / "artifacts", verbosity="summary", color=False
            ),
            options=CompileOptions(
                prune_unused=model.target_program.description.prune_unused
            ),
        )
    )
    warm_output = capsys.readouterr().err
    assert "cache=hit" in warm_output
    assert "cmake_build" not in warm_output
    assert cached.artifact is not None and cached.artifact.cache_hit


def test_cmake_path_normalizes_windows_separators() -> None:
    assert _cmake_path(r"D:\a\_temp\venv\Lib\site-packages") == (
        "D:/a/_temp/venv/Lib/site-packages"
    )
    assert _cmake_path(Path("relative/dir")) == "relative/dir"


@pytest.mark.skipif(sys.platform != "linux", reason="Linux compiler/linker flags")
@pytest.mark.parametrize("batch", [False, True])
def test_native_build_options_real_flags_cache_and_numerics(
    tmp_path: Path, batch: bool
) -> None:
    from fly_ruler_core.targets import NativeBuildOptions

    compiler_context = core.OperationContext(
        store=tmp_path, parallel_jobs=2, build_verbose=True
    )
    model = make_native_model(
        context=core.OperationContext(
            store=tmp_path, parallel_jobs=2, build_verbose=True
        )
    )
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
        cmake_args=(
            "-G",
            "Unix Makefiles",
            *(f"-D{key}={value}" for key, value in (defines).items()),
        )
    )
    target = (
        targets.NativeBatchTarget(2, build=options)
        if batch
        else targets.NativeTarget(build=options)
    )
    native = runtime.bind(
        core.compiler.compile(
            model.program,
            target=target,
            context=compiler_context,
            options=CompileOptions(
                prune_unused=model.target_program.description.prune_unused
            ),
        )
    )
    assert native.artifact is not None
    log = native.artifact.file(artifacts.ArtifactFile.BUILD_LOG).read_text()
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
    x, xd, u, p = native_vectors(model)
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
        cmake_args=(
            "-G",
            "Unix Makefiles",
            *(f"-D{key}={value}" for key, value in (defines).items()),
        )
    )
    cached = runtime.bind(
        core.compiler.compile(
            model.program,
            target=targets.NativeBatchTarget(2, build=scheduling)
            if batch
            else targets.NativeTarget(build=scheduling),
            context=core.OperationContext(store=tmp_path, parallel_jobs=1),
            options=CompileOptions(
                prune_unused=model.target_program.description.prune_unused
            ),
        )
    )
    assert cached.artifact is not None and cached.artifact.cache_hit
    assert cached.artifact.key == native.artifact.key
    if not batch:
        changed = runtime.bind(
            core.compiler.compile(
                model.program,
                target=targets.NativeTarget(
                    build=NativeBuildOptions(
                        cmake_args=(
                            "-G",
                            "Unix Makefiles",
                            *(
                                f"-D{key}={value}"
                                for key, value in (
                                    defines | {"CMAKE_C_FLAGS_RELEASE": "-O0 -DNDEBUG"}
                                ).items()
                            ),
                        )
                    )
                ),
                context=compiler_context,
                options=CompileOptions(
                    prune_unused=model.target_program.description.prune_unused
                ),
            )
        )
        assert changed.artifact is not None and not changed.artifact.cache_hit
        assert changed.artifact.key != native.artifact.key
