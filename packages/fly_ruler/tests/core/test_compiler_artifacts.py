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
from fly_ruler_core.artifacts.store import SCHEMA_VERSION, _ArtifactStore


@fr.block
def ArtifactPlant() -> None:
    u = fr.input("u", 1)
    x = fr.state("x", 1)
    fr.output("y", x)
    fr.dynamics({x: u})


@fr.system
def ArtifactSystem() -> None:
    u = fr.input("u", 1)
    plant = ArtifactPlant("plant")
    u >> plant.u
    fr.export(y=plant.y)


def test_backend_artifact_round_trip(tmp_path: Path) -> None:
    spec = fr.CompilerSpec(artifact_dir=tmp_path)
    first = fr.Compiler(spec).compile(
        ArtifactSystem.build("ArtifactSystem"), target=fr.targets.numpy
    )
    assert first.artifact is not None
    assert not first.artifact.cache_hit
    assert first.artifact.manifest_path.is_file()
    assert first.artifact.file(fr.ArtifactFile.LAYOUT).name == "layout.json"
    assert first.artifact.file(fr.ArtifactFile.LAYOUT).is_file()
    manifest = json.loads(first.artifact.manifest_path.read_text(encoding="utf-8"))
    assert set(manifest) == {
        "schema_version",
        "kind",
        "key",
        "metadata",
        "dependencies",
        "files",
    }
    assert manifest["schema_version"] == SCHEMA_VERSION
    assert set(manifest["files"]) == {"backend_source", "layout"}
    assert not ({"source", "plan", "layout", "assets"} & manifest.keys())
    assert all(
        {"path", "size", "checksum"} == set(entry)
        for entry in manifest["files"].values()
    )
    assert first.artifact.file(fr.ArtifactFile.SYSTEM_IR).is_file()
    assert first.artifact.dependency("plan").kind == "plan"
    assert first.artifact.dependency("system").kind == "system"
    assert "ArtifactStore" not in fr.__all__

    restored = fr.Compiler.load(first.artifact.path, target=fr.targets.numpy)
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
            "fly_ruler_core.compiler.compiler.PyCompiler.compile_from_builder",
            side_effect=AssertionError("Rust compiler must not run on a cache hit"),
        ),
        patch(
            "fly_ruler_core.codegen.python.generator._PythonModuleGenerator.compile",
            side_effect=AssertionError(
                "structural lowering must not run on a cache hit"
            ),
        ),
        patch(
            "fly_ruler_core.payloads.PayloadRegistry.save",
            side_effect=AssertionError("assets must not be repacked on a cache hit"),
        ),
    ):
        cached = fr.Compiler(spec).compile(
            ArtifactSystem.build("ArtifactSystem"), target=fr.targets.numpy
        )
    assert cached.artifact is not None
    assert cached.artifact.cache_hit


def test_artifact_schema_sorts_recursive_subsystems_for_stable_keys() -> None:
    @fr.system
    def Child() -> None:
        value = fr.input("value", (1,))
        fr.export(value=value)

    names = ("hotel", "alpha", "golf", "bravo", "foxtrot", "charlie", "echo", "delta")

    @fr.system
    def Parent() -> None:
        value = fr.input("value", (1,))
        for name in names:
            child = Child(name)
            value >> child.value

    schema = Parent.build("Root")._artifact_schema(include_exprs=True)
    subsystem_names = [subsystem["name"] for subsystem in schema["subsystems"]]
    assert subsystem_names == sorted(names)


def test_readonly_and_off_policies(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="readonly program cache miss"):
        fr.Compiler(
            fr.CompilerSpec(artifact_dir=tmp_path, cache_policy="readonly")
        ).compile(ArtifactSystem.build("ArtifactSystem"))

    model = fr.Compiler(
        fr.CompilerSpec(artifact_dir=tmp_path, cache_policy="off")
    ).compile(ArtifactSystem.build("ArtifactSystem"))
    assert model.artifact is None
    assert not list(tmp_path.iterdir())


def test_readonly_hit_and_rebuild_policy(tmp_path: Path) -> None:
    first = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path)).compile(
        ArtifactSystem.build("ArtifactSystem")
    )
    readonly = fr.Compiler(
        fr.CompilerSpec(artifact_dir=tmp_path, cache_policy="readonly")
    ).compile(ArtifactSystem.build("ArtifactSystem"))
    rebuilt = fr.Compiler(
        fr.CompilerSpec(artifact_dir=tmp_path, cache_policy="rebuild")
    ).compile(ArtifactSystem.build("ArtifactSystem"))
    assert first.artifact is not None
    assert readonly.artifact is not None
    assert rebuilt.artifact is not None
    assert readonly.artifact.cache_hit
    assert not rebuilt.artifact.cache_hit
    assert rebuilt.artifact.key == first.artifact.key


def test_concurrent_compiles_publish_one_valid_artifact(tmp_path: Path) -> None:
    def compile_once() -> fr.CompiledModel[np.ndarray]:
        return fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path)).compile(
            ArtifactSystem.build("ArtifactSystem"), target=fr.targets.numpy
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
    restored = fr.Compiler.load(
        models[0].artifact.manifest_path, target=fr.targets.numpy
    )
    np.testing.assert_allclose(
        restored.u.build({"Root::u": [2.0]}),
        [2.0],
    )


def test_casadi_functions_are_persisted_with_backend_artifact(tmp_path: Path) -> None:
    model = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path)).compile(
        ArtifactSystem.build("ArtifactSystem"), target=fr.targets.casadi
    )
    assert model.artifact is not None
    for name in ("continuous.casadi", "constrain.casadi", "discrete.casadi"):
        assert (model.artifact.path / name).is_file()

    with patch(
        "fly_ruler_core.codegen.casadi.functions.casadi_function_set",
        side_effect=AssertionError("symbolic graph must not be reconstructed"),
    ):
        restored = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path)).compile(
            ArtifactSystem.build("ArtifactSystem"), target=fr.targets.casadi
        )
    assert tuple(
        function.name()
        for function in (
            restored.function_set.continuous,
            restored.function_set.constrain,
            restored.function_set.discrete,
        )
    ) == (
        "continuous_fn",
        "constrain_fn",
        "discrete_fn",
    )


def test_jax_backend_artifact_round_trip(tmp_path: Path) -> None:
    jax = pytest.importorskip("jax")
    jax.config.update("jax_enable_x64", True)
    model = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path)).compile(
        ArtifactSystem.build("ArtifactSystem"), target=fr.targets.jax
    )
    assert model.artifact is not None
    restored = fr.Compiler.load(model.artifact.manifest_path, target=fr.targets.jax)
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
    def LargeParameter() -> None:
        table = fr.param("table", default=values)
        fr.output("total", fr.math.sum(table))

    @fr.system
    def LargeParameterSystem() -> None:
        block = LargeParameter("large")
        fr.export(total=block.total)

    model = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path)).compile(
        LargeParameterSystem.build("LargeParameterSystem"), target=fr.targets.numpy
    )
    assert model.artifact is not None
    with patch(
        "fly_ruler_core.payloads.PayloadRegistry.save",
        side_effect=AssertionError("warm compile must not recompress payloads"),
    ):
        warm = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path)).compile(
            LargeParameterSystem.build("LargeParameterSystem"),
            target=fr.targets.numpy,
        )
    assert warm.artifact is not None and warm.artifact.cache_hit
    script = """
import sys
import fly_ruler_core as fr
model = fr.Compiler.load(sys.argv[1], target=fr.targets.numpy)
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
    numpy_model = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path)).compile(
        ArtifactSystem.build("ArtifactSystem"), target=fr.targets.numpy
    )
    assert numpy_model.artifact is not None

    with patch(
        "fly_ruler_core.compiler.compiler.PyCompiler.compile_from_builder",
        side_effect=AssertionError("shared Rust plan must be restored"),
    ):
        casadi_model = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path)).compile(
            ArtifactSystem.build("ArtifactSystem"), target=fr.targets.casadi
        )
    assert casadi_model.artifact is not None
    assert (
        numpy_model.artifact.dependency("plan").key
        == casadi_model.artifact.dependency("plan").key
    )


def test_artifact_keys_change_with_backend_configuration(tmp_path: Path) -> None:
    euler = fr.Compiler(
        fr.CompilerSpec(artifact_dir=tmp_path, integrator="euler", dt=0.01)
    ).compile(ArtifactSystem.build("ArtifactSystem"))
    rk4 = fr.Compiler(
        fr.CompilerSpec(artifact_dir=tmp_path, integrator="rk4", dt=0.01)
    ).compile(ArtifactSystem.build("ArtifactSystem"))
    slower = fr.Compiler(
        fr.CompilerSpec(artifact_dir=tmp_path, integrator="euler", dt=0.02)
    ).compile(ArtifactSystem.build("ArtifactSystem"))
    assert euler.artifact is not None
    assert rk4.artifact is not None
    assert slower.artifact is not None
    assert len({euler.artifact.key, rk4.artifact.key, slower.artifact.key}) == 3


def test_corrupt_artifact_is_rejected(tmp_path: Path) -> None:
    model = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path)).compile(
        ArtifactSystem.build("ArtifactSystem")
    )
    assert model.artifact is not None
    source = model.artifact.file(fr.ArtifactFile.BACKEND_SOURCE)
    source.write_text("corrupt", encoding="utf-8")
    with pytest.raises(ValueError, match="checksum mismatch"):
        fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path)).compile(
            ArtifactSystem.build("ArtifactSystem")
        )


def test_missing_artifact_file_is_rejected(tmp_path: Path) -> None:
    model = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path)).compile(
        ArtifactSystem.build("ArtifactSystem")
    )
    assert model.artifact is not None
    model.artifact.file(fr.ArtifactFile.BACKEND_SOURCE).unlink()
    with pytest.raises(ValueError, match="file is missing"):
        fr.Compiler.load(model.artifact.path, target=fr.targets.casadi)


def test_artifact_dependency_cycle_is_rejected(tmp_path: Path) -> None:
    store = _ArtifactStore(tmp_path)
    first = tmp_path / "first"
    second = tmp_path / "second"
    store.write_json(
        first / "manifest.json",
        {
            "schema_version": SCHEMA_VERSION,
            "kind": "system",
            "key": "first",
            "metadata": {},
            "dependencies": {"second": "../second/manifest.json"},
            "files": {},
        },
    )
    store.write_json(
        second / "manifest.json",
        {
            "schema_version": SCHEMA_VERSION,
            "kind": "plan",
            "key": "second",
            "metadata": {},
            "dependencies": {"first": "../first/manifest.json"},
            "files": {},
        },
    )
    with pytest.raises(ValueError, match="dependency cycle"):
        store.open(first)


def test_missing_artifact_dependency_is_rejected(tmp_path: Path) -> None:
    store = _ArtifactStore(tmp_path)
    artifact_path = tmp_path / "backend"
    store.write_json(
        artifact_path / "manifest.json",
        {
            "schema_version": SCHEMA_VERSION,
            "kind": "program",
            "key": "program",
            "metadata": {},
            "dependencies": {"system": "../missing/manifest.json"},
            "files": {},
        },
    )
    with pytest.raises(FileNotFoundError, match="manifest not found"):
        store.open(artifact_path)


def test_duplicate_artifact_file_role_is_rejected(tmp_path: Path) -> None:
    store = _ArtifactStore(tmp_path)
    system_path = tmp_path / "system"
    first_file = system_path / "system_ir.json"
    store.write_bytes(first_file, b"{}")
    system = store.publish(
        system_path,
        kind="system",
        key="system",
        metadata={},
        dependencies={},
        files={fr.ArtifactFile.SYSTEM_IR: first_file},
    )
    plan_path = tmp_path / "plan"
    conflicting_file = plan_path / "other_system_ir.json"
    store.write_bytes(conflicting_file, b'{"different": true}')
    with pytest.raises(ValueError, match="Duplicate artifact file role"):
        store.publish(
            plan_path,
            kind="plan",
            key="plan",
            metadata={},
            dependencies={"system": system},
            files={fr.ArtifactFile.SYSTEM_IR: conflicting_file},
        )


def test_deep_expression_plan_round_trip(tmp_path: Path) -> None:
    @fr.block
    def DeepExpression() -> None:
        u = fr.input("u", 1)
        value = u
        for _ in range(180):
            value = value + 1.0
        fr.output("y", value)

    @fr.system
    def DeepSystem() -> None:
        u = fr.input("u", 1)
        block = DeepExpression("deep")
        u >> block.u
        fr.export(y=block.y)

    model = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path)).compile(
        DeepSystem.build("DeepSystem"), target=fr.targets.numpy
    )
    assert model.artifact is not None
    restored = fr.Compiler.load(model.artifact.manifest_path, target=fr.targets.numpy)
    _, _, y, _ = restored.continuous_fn(
        0.0,
        restored.x.build(),
        restored.xd.build(),
        restored.u.build({"Root::u": [2.0]}),
        restored.p.build(),
    )
    np.testing.assert_allclose(y, [182.0])


def test_descriptions_survive_artifact_cache_and_bundle_round_trip(
    tmp_path: Path,
) -> None:
    @fr.block
    def Plant() -> None:
        """块说明。\n\n包含第二段。"""
        u = fr.input("u", (1,))
        fr.output("y", u)

    @fr.system
    def Child() -> None:
        """子系统说明。"""
        u = fr.input("u", (1,))
        plant = Plant("plant")
        u >> plant.u
        fr.export(y=plant.y)

    @fr.system
    def Root() -> None:
        """根系统说明。"""
        u = fr.input("u", (1,))
        child = Child("child")
        u >> child.u
        fr.export(y=child.y)

    compiler = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path / "cache"))
    model = compiler.compile(Root.build("Root"), target=fr.targets.numpy)
    assert model.artifact is not None
    stored = json.loads(model.artifact.file(fr.ArtifactFile.SYSTEM_IR).read_text())
    assert stored["description"] == Root.description
    assert stored["subsystems"][0]["description"] == Child.description
    assert (
        stored["subsystems"][0]["blocks"]["Root.child.plant"]["description"]
        == Plant.description
    )
    cached = compiler.compile(Root.build("Root"), target=fr.targets.numpy)
    assert cached.artifact is not None and cached.artifact.cache_hit
    assert dict(cached.inspect.system_ir) == dict(model.inspect.system_ir)
    loaded = fr.Compiler.load(model.artifact.path, target=fr.targets.numpy)
    bundle = compiler.save(model, output_dir=tmp_path / "bundle")
    restored = fr.Compiler.load(bundle.path, target=fr.targets.numpy)
    for inspected in (model, cached, loaded, restored):
        system = dict(inspected.inspect.system_ir)
        assert system["description"] == Root.description
        child = system["subsystems"][0]
        assert child["description"] == Child.description
        assert child["blocks"]["Root.child.plant"]["description"] == Plant.description
