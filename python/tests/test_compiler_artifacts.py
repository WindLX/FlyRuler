from __future__ import annotations

import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

import fly_ruler_core as fr
import numpy as np
import pytest


@fr.block
def ArtifactPlant():
    u = fr.input("u", 1)
    x = fr.state("x", 1)
    fr.output("y", x)
    fr.dynamics({x: u})


@fr.system
def ArtifactSystem():
    u = fr.input("u", 1)
    plant = ArtifactPlant(name="plant")
    u >> plant.u
    fr.export(y=plant.y)


def test_backend_artifact_round_trip(tmp_path: Path) -> None:
    spec = fr.CompilerSpec(artifact_dir=tmp_path)
    first = fr.Compiler(spec).compile(ArtifactSystem())
    assert first.artifact is not None
    assert not first.artifact.cache_hit
    assert first.artifact.manifest_path.is_file()
    assert (first.artifact.path / "generated_numpy_layout.md").is_file()
    manifest = json.loads(first.artifact.manifest_path.read_text(encoding="utf-8"))
    assert "dependencies" in manifest
    assert set(manifest["files"]) == {"backend_source", "layout"}
    assert not ({"source", "plan", "layout", "assets"} & manifest.keys())
    assert all(
        {"path", "size", "checksum"} == set(entry)
        for entry in manifest["files"].values()
    )

    restored = fr.Compiler.load_artifact(first.artifact.path)
    assert restored.artifact is not None
    assert restored.artifact.cache_hit
    x = restored.x.build({"Root.plant::x": [1.0]})
    result = restored.discrete_fn(
        0.0,
        x,
        restored.xd.build(),
        restored.u.build({"Root::u": [2.0]}),
        restored.p.build(),
    )
    np.testing.assert_allclose(result[0], [1.02])

    with (
        patch(
            "fly_ruler_core.compiler.PyCompiler.compile_from_builder",
            side_effect=AssertionError("Rust compiler must not run on a cache hit"),
        ),
        patch(
            "fly_ruler_core.codegen.numpy_backend.NumPyCodeGen.compile",
            side_effect=AssertionError(
                "structural lowering must not run on a cache hit"
            ),
        ),
        patch(
            "fly_ruler_core.artifact_store.write_payload_npz",
            side_effect=AssertionError("assets must not be repacked on a cache hit"),
        ),
    ):
        cached = fr.Compiler(spec).compile(ArtifactSystem())
    assert cached.artifact is not None
    assert cached.artifact.cache_hit


def test_readonly_and_off_policies(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="readonly artifact cache miss"):
        fr.Compiler(
            fr.CompilerSpec(artifact_dir=tmp_path, cache_policy="readonly")
        ).compile(ArtifactSystem())

    model = fr.Compiler(
        fr.CompilerSpec(artifact_dir=tmp_path, cache_policy="off")
    ).compile(ArtifactSystem())
    assert model.artifact is None
    assert not list(tmp_path.iterdir())


def test_readonly_hit_and_rebuild_policy(tmp_path: Path) -> None:
    first = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path)).compile(
        ArtifactSystem()
    )
    readonly = fr.Compiler(
        fr.CompilerSpec(artifact_dir=tmp_path, cache_policy="readonly")
    ).compile(ArtifactSystem())
    rebuilt = fr.Compiler(
        fr.CompilerSpec(artifact_dir=tmp_path, cache_policy="rebuild")
    ).compile(ArtifactSystem())
    assert first.artifact is not None
    assert readonly.artifact is not None
    assert rebuilt.artifact is not None
    assert readonly.artifact.cache_hit
    assert not rebuilt.artifact.cache_hit
    assert rebuilt.artifact.key == first.artifact.key


def test_concurrent_compiles_publish_one_valid_artifact(tmp_path: Path) -> None:
    def compile_once() -> fr.CompiledModel[np.ndarray]:
        return fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path)).compile(
            ArtifactSystem()
        )

    with ThreadPoolExecutor(max_workers=2) as executor:
        models = tuple(executor.map(lambda _: compile_once(), range(2)))
    artifacts = tuple(model.artifact for model in models)
    assert all(artifact is not None for artifact in artifacts)
    keys = {artifact.key for artifact in artifacts if artifact is not None}
    assert len(keys) == 1
    assert sorted(
        artifact.cache_hit for artifact in artifacts if artifact is not None
    ) == [False, True]
    assert models[0].artifact is not None
    restored = fr.Compiler.load_artifact(models[0].artifact.manifest_path)
    np.testing.assert_allclose(
        restored.u.build({"Root::u": [2.0]}),
        [2.0],
    )


def test_casadi_functions_are_persisted_with_backend_artifact(tmp_path: Path) -> None:
    model = fr.Compiler(
        fr.CompilerSpec(backend=fr.backends.casadi, artifact_dir=tmp_path)
    ).compile(ArtifactSystem())
    assert model.artifact is not None
    for name in ("continuous.casadi", "constrain.casadi", "discrete.casadi"):
        assert (model.artifact.path / name).is_file()

    restored = fr.Compiler.load_artifact(model.artifact.manifest_path)
    from fly_ruler_core.codegen.casadi_functions import (
        load_or_create_casadi_functions,
    )

    with patch(
        "fly_ruler_core.codegen.casadi_functions.create_casadi_functions",
        side_effect=AssertionError("symbolic graph must not be reconstructed"),
    ):
        functions = load_or_create_casadi_functions(restored)
    assert tuple(function.name() for function in functions) == (
        "continuous_fn",
        "constrain_fn",
        "discrete_fn",
    )


def test_jax_backend_artifact_round_trip(tmp_path: Path) -> None:
    jax = pytest.importorskip("jax")
    jax.config.update("jax_enable_x64", True)
    model = fr.Compiler(
        fr.CompilerSpec(backend=fr.backends.jax, artifact_dir=tmp_path)
    ).compile(ArtifactSystem())
    assert model.artifact is not None
    restored = fr.Compiler.load_artifact(model.artifact.manifest_path)
    x_next, _, _, _ = restored.discrete_fn(
        0.0,
        restored.x.build({"Root.plant::x": [1.0]}),
        restored.xd.build(),
        restored.u.build({"Root::u": [2.0]}),
        restored.p.build(),
    )
    np.testing.assert_allclose(x_next, [1.02])


def test_new_process_restores_external_payload(tmp_path: Path) -> None:
    values = np.arange(2048, dtype=np.float64)

    @fr.block
    def LargeParameter():
        table = fr.param("table", default=values)
        fr.output("total", fr.math.sum(table))

    @fr.system
    def LargeParameterSystem():
        block = LargeParameter(name="large")
        fr.export(total=block.total)

    model = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path)).compile(
        LargeParameterSystem()
    )
    assert model.artifact is not None
    script = """
import sys
import fly_ruler_core as fr
model = fr.Compiler.load_artifact(sys.argv[1])
_, _, y, _ = model.continuous_fn(
    0.0, model.x.build(), model.xd.build(), model.u.build(), model.p.default()
)
print(float(y[0]))
"""
    result = subprocess.run(
        [sys.executable, "-c", script, str(model.artifact.manifest_path)],
        check=True,
        capture_output=True,
        text=True,
    )
    assert float(result.stdout.strip()) == pytest.approx(float(values.sum()))


def test_second_backend_reuses_rust_plan(tmp_path: Path) -> None:
    numpy_model = fr.Compiler(
        fr.CompilerSpec(backend=fr.backends.numpy, artifact_dir=tmp_path)
    ).compile(ArtifactSystem())
    assert numpy_model.artifact is not None

    with patch(
        "fly_ruler_core.compiler.PyCompiler.compile_from_builder",
        side_effect=AssertionError("shared Rust plan must be restored"),
    ):
        casadi_model = fr.Compiler(
            fr.CompilerSpec(backend=fr.backends.casadi, artifact_dir=tmp_path)
        ).compile(ArtifactSystem())
    assert casadi_model.artifact is not None
    numpy_manifest = numpy_model.artifact.manifest_path.read_text(encoding="utf-8")
    casadi_manifest = casadi_model.artifact.manifest_path.read_text(encoding="utf-8")
    assert (
        json.loads(numpy_manifest)["plan_key"]
        == json.loads(casadi_manifest)["plan_key"]
    )


def test_artifact_keys_change_with_backend_configuration(tmp_path: Path) -> None:
    euler = fr.Compiler(
        fr.CompilerSpec(artifact_dir=tmp_path, integrator="euler", dt=0.01)
    ).compile(ArtifactSystem())
    rk4 = fr.Compiler(
        fr.CompilerSpec(artifact_dir=tmp_path, integrator="rk4", dt=0.01)
    ).compile(ArtifactSystem())
    slower = fr.Compiler(
        fr.CompilerSpec(artifact_dir=tmp_path, integrator="euler", dt=0.02)
    ).compile(ArtifactSystem())
    assert euler.artifact is not None
    assert rk4.artifact is not None
    assert slower.artifact is not None
    assert len({euler.artifact.key, rk4.artifact.key, slower.artifact.key}) == 3


def test_corrupt_artifact_is_rejected(tmp_path: Path) -> None:
    model = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path)).compile(
        ArtifactSystem()
    )
    assert model.artifact is not None
    source = model.artifact.path / "generated_numpy_flyruler.py"
    source.write_text("corrupt", encoding="utf-8")
    with pytest.raises(ValueError, match="checksum mismatch"):
        fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path)).compile(ArtifactSystem())


def test_deep_expression_plan_round_trip(tmp_path: Path) -> None:
    @fr.block
    def DeepExpression():
        u = fr.input("u", 1)
        value = u
        for _ in range(180):
            value = value + 1.0
        fr.output("y", value)

    @fr.system
    def DeepSystem():
        u = fr.input("u", 1)
        block = DeepExpression(name="deep")
        u >> block.u
        fr.export(y=block.y)

    model = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path)).compile(DeepSystem())
    assert model.artifact is not None
    restored = fr.Compiler.load_artifact(model.artifact.manifest_path)
    _, _, y, _ = restored.continuous_fn(
        0.0,
        restored.x.build(),
        restored.xd.build(),
        restored.u.build({"Root::u": [2.0]}),
        restored.p.build(),
    )
    np.testing.assert_allclose(y, [182.0])
