from __future__ import annotations

import json
import shutil
from typing import Any
from unittest.mock import patch

import casadi as ca
import fly_ruler_core as fr
import numpy as np
import pytest
from fly_ruler_core.codegen import NativeCodegenSpec, codegen


def _make_model(
    *, cache_policy: fr.ArtifactCachePolicy = "reuse", artifact_dir=None
) -> fr.CompiledModel[Any]:
    @fr.block
    def Plant():
        u = fr.input("u", 1)
        x = fr.state("x", 1)
        gain = fr.param("gain", default=[-2.0])
        fr.output("y", 3.0 * x + 4.0 * u)
        fr.dynamics({x: gain * x + u})

    @fr.system
    def Sys():
        u = fr.input("u", 1)
        plant = Plant(name="plant")
        u >> plant.u
        fr.export(y=plant.y)

    return fr.Compiler(
        fr.CompilerSpec(
            backend=fr.backends.casadi,
            integrator="rk4",
            dt=0.01,
            cache_policy=cache_policy,
            artifact_dir=artifact_dir or fr.CompilerSpec().artifact_dir,
        )
    ).compile(Sys())


def _vectors(model: fr.CompiledModel[Any]) -> tuple[Any, Any, Any, Any]:
    x = model.x.build({"Root.plant::x": [1.0]})
    xd = model.xd.build()
    u = model.u.build({"Root::u": [0.5]})
    p = model.p.build({"Root.plant::gain": [-2.0]})
    return x, xd, u, p


@pytest.mark.skipif(shutil.which("cmake") is None, reason="cmake is not installed")
def test_native_discrete_outputs_match_casadi(tmp_path) -> None:
    model = _make_model(artifact_dir=tmp_path / "cache")
    native = codegen(model, NativeCodegenSpec())

    x, xd, u, p = _vectors(model)

    expected_x, expected_xd, expected_y, expected_effects = model.discrete_fn(
        0.0, x, xd, u, p
    )
    x_next, xd_next, y, effects = native.discrete_fn(0.0, x, xd, u, p)

    np.testing.assert_allclose(x_next, np.asarray(ca.DM(expected_x)).reshape(-1))
    np.testing.assert_allclose(xd_next, np.asarray(ca.DM(expected_xd)).reshape(-1))
    np.testing.assert_allclose(y, np.asarray(ca.DM(expected_y)).reshape(-1))
    np.testing.assert_allclose(effects, np.asarray(ca.DM(expected_effects)).reshape(-1))

    assert native.artifact is not None
    manifest = json.loads(native.artifact.manifest_path.read_text(encoding="utf-8"))
    assert manifest["schema_version"] == 2
    assert manifest["key"] == native.artifact.key
    assert manifest["metadata"]["module_name"].startswith("_fly_ruler_native_")
    assert native.artifact.dependency("backend").key == model.artifact.key
    assert native.artifact.file(fr.ArtifactFile.COMPILED_PLAN).is_file()
    assert set(manifest["files"]) == {
        "native_module",
        "generated_c_source",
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
        cached = codegen(model, NativeCodegenSpec())
    assert cached.artifact is not None
    assert cached.artifact.cache_hit

    restored = codegen(model, NativeCodegenSpec(cache_policy="readonly"))
    restored_x, _, _, _ = restored.discrete_fn(0.0, x, xd, u, p)
    np.testing.assert_allclose(restored_x, x_next)


@pytest.mark.skipif(shutil.which("cmake") is None, reason="cmake is not installed")
def test_memory_model_requires_off_native_codegen(tmp_path) -> None:
    model = _make_model(cache_policy="off")
    assert model.artifact is None
    with pytest.raises(ValueError, match="requires a CasADi backend artifact"):
        codegen(model, NativeCodegenSpec())
    native = codegen(model, NativeCodegenSpec(cache_policy="off"))
    assert native.artifact is None


@pytest.mark.skipif(shutil.which("cmake") is None, reason="cmake is not installed")
def test_native_vectorized_discrete_outputs_are_batched_arrays(tmp_path) -> None:
    model = _make_model(artifact_dir=tmp_path / "cache")
    native = codegen(
        model,
        NativeCodegenSpec(
            batch_size=4,
            num_threads=2,
        ),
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
    x_next, xd_next, y, effects = native.discrete_fn(0.0, x, xd, u, p)

    assert x_next.shape == (4, model.n_x)
    assert xd_next.shape == (4, model.n_xd)
    assert y.shape == (4, model.n_y)
    assert effects.shape == (4, model.effects.total_size)
    np.testing.assert_allclose(x_next[0], np.asarray(ca.DM(expected_x)).reshape(-1))
    np.testing.assert_allclose(xd_next[0], np.asarray(ca.DM(expected_xd)).reshape(-1))
    np.testing.assert_allclose(y[0], np.asarray(ca.DM(expected_y)).reshape(-1))
    np.testing.assert_allclose(
        effects[0], np.asarray(ca.DM(expected_effects)).reshape(-1)
    )
