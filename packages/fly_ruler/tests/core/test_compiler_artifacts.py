from __future__ import annotations

import cProfile
import json
import subprocess
import sys
from collections.abc import Mapping
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import CodeType
from unittest.mock import patch

import fly_ruler_core as fr
import numpy as np
import pytest
from fly_ruler_core.artifacts.store import (
    LAYOUT_VERSION,
    SCHEMA_VERSION,
    _ArtifactStore,
)
from fly_ruler_core.payloads import PAYLOADS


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
        "layout_version",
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


@pytest.mark.parametrize("include_exprs", [True, False])
def test_canonical_ir_preserves_existing_keys_and_external_payloads(
    tmp_path: Path,
    include_exprs: bool,
) -> None:
    @fr.block
    def Lookup() -> None:
        """插值与外置参数。"""
        q = fr.input("q", 1)
        weights = fr.param("weights", default=np.arange(2048.0))
        table = fr.resource.interpolator(
            "table", [np.linspace(0.0, 1.0, 1024)], np.arange(1024.0)
        )
        value = table(q[0])
        fr.output("value", value + value + fr.math.sum(weights))

    @fr.system
    def Child() -> None:
        """嵌套查表子系统。"""
        q = fr.input("q", 1)
        lookup = Lookup("lookup")
        q >> lookup.q
        fr.export(value=lookup.value)

    @fr.system
    def Root() -> None:
        """保留中文描述的根系统。"""
        q = fr.input("q", 1)
        child = Child("child")
        q >> child.q
        fr.export(value=child.value)

    builder = Root.build("Root")
    store = _ArtifactStore(tmp_path)
    # The pre-optimization two-pass representation is the compatibility oracle:
    # payload summaries, nested descriptions and semantic expression fields all
    # participate in the existing key; only authoring-session IDs are removed.
    legacy = PAYLOADS.for_json(builder._artifact_schema(include_exprs=include_exprs))

    def without_session_ids(value: object) -> object:
        if isinstance(value, Mapping):
            return {
                key: without_session_ids(item)
                for key, item in value.items()
                if key != "expr_id"
            }
        if isinstance(value, list):
            return [without_session_ids(item) for item in value]
        return value

    expected = without_session_ids(legacy)
    canonical = store.system_schema(builder, include_exprs=include_exprs)
    assert canonical == expected
    assert store.content_key(canonical) == store.content_key(expected)
    assert (
        store.system_schema(Root.build("Root"), include_exprs=include_exprs)
        == canonical
    )
    assert "external array" in json.dumps(canonical)

    assert (
        builder.finalize()._artifact_schema(include_exprs=include_exprs, canonical=True)
        == canonical
    )
    # Canonicalization must not mutate the authoring IR or the debug export.
    assert (
        PAYLOADS.for_json(builder._artifact_schema(include_exprs=include_exprs))
        == legacy
    )


@pytest.mark.parametrize("backend", ["numpy", "casadi", "jax", "torch"])
@pytest.mark.parametrize("policy", ["reuse", "rebuild", "readonly", "off"])
def test_compile_normalizes_full_ir_once_for_cache_and_inspection(
    tmp_path: Path, backend: str, policy: str
) -> None:
    pytest.importorskip(backend)
    target = {
        "numpy": fr.targets.numpy,
        "casadi": fr.targets.casadi,
        "jax": fr.targets.jax,
        "torch": fr.targets.TorchTarget(device="cpu", dtype="float64"),
    }[backend]
    compiler = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path))
    if policy in ("reuse", "readonly"):
        compiler.compile(ArtifactSystem.build("Root"), target=target)
    with patch.object(
        _ArtifactStore,
        "system_schema",
        autospec=True,
        side_effect=_ArtifactStore.system_schema,
    ) as normalize:
        model = fr.Compiler(
            fr.CompilerSpec(artifact_dir=tmp_path, cache_policy=policy)
        ).compile(ArtifactSystem.build("Root"), target=target)
    full_ir_calls = [
        call for call in normalize.call_args_list if call.kwargs["include_exprs"]
    ]
    assert len(full_ir_calls) == 1
    assert model.inspect.system_ir["name"] == "Root"
    assert model.compilation_report is not None
    timed_stages = {
        event.stage
        for event in model.compilation_report.events
        if event.elapsed_seconds is not None
    }
    assert "inspection" in timed_stages
    assert ("cache_lookup" in timed_stages) == (policy != "off")
    x_next, _, _, _ = model.discrete_fn(
        0.0,
        model.x.build({"Root.plant::x": [1.0]}),
        model.xd.build(),
        model.u.build({"Root::u": [2.0]}),
        model.p.default(),
    )
    np.testing.assert_allclose(model.to_numpy(x_next).reshape(-1), [1.02], rtol=1e-6)


@pytest.mark.parametrize("change", ["expression", "table", "default"])
def test_semantic_ir_changes_invalidate_cache(tmp_path: Path, change: str) -> None:
    def build(*, changed: bool) -> fr.PyIrBuilder:
        @fr.block
        def Plant() -> None:
            q = fr.input("q", 1)
            gain = fr.param(
                "gain", default=2.0 if changed and change == "default" else 1.0
            )
            table = fr.resource.interpolator(
                "table",
                [[0.0, 1.0]],
                [0.0, 2.0 if changed and change == "table" else 1.0],
            )
            value = table(q[0]) * gain
            fr.output(
                "value", value + 1.0 if changed and change == "expression" else value
            )

        @fr.system
        def Root() -> None:
            q = fr.input("q", 1)
            plant = Plant("plant")
            q >> plant.q
            fr.export(value=plant.value)

        return Root.build("Root")

    compiler = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path))
    first = compiler.compile(build(changed=False), target=fr.targets.numpy)
    same = compiler.compile(build(changed=False), target=fr.targets.numpy)
    changed = compiler.compile(build(changed=True), target=fr.targets.numpy)
    assert first.artifact is not None and same.artifact is not None
    assert changed.artifact is not None
    assert same.artifact.cache_hit and same.artifact.key == first.artifact.key
    assert not changed.artifact.cache_hit
    assert (
        changed.artifact.dependency("system").key
        != first.artifact.dependency("system").key
    )
    assert changed.inspect.system_ir != first.inspect.system_ir
    _, _, y, _ = changed.continuous_fn(
        0.0,
        changed.x.build(),
        changed.xd.build(),
        changed.u.build({"Root::q": [0.5]}),
        changed.p.default(),
    )
    np.testing.assert_allclose(y, [1.5 if change == "expression" else 1.0])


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
        "fly_ruler_core.codegen.python.generator._PythonModuleGenerator.restore",
        side_effect=AssertionError("saved CasADi graph must not execute source"),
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
            "layout_version": LAYOUT_VERSION,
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
            "layout_version": LAYOUT_VERSION,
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
            "layout_version": LAYOUT_VERSION,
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


@pytest.mark.parametrize("target", [fr.targets.CppTarget(), fr.targets.Px4Target()])
def test_project_identity_is_independent_of_delivery_directory(
    tmp_path: Path, target
) -> None:
    compiler = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path / "cache"))
    model = compiler.compile(ArtifactSystem.build("Root"))
    first = compiler.export(model, target=target, output_dir=tmp_path / "first")
    second = compiler.export(model, target=target, output_dir=tmp_path / "second")
    assert first.artifact.key == second.artifact.key
    assert not first.artifact.cache_hit
    assert second.artifact.cache_hit
    different = {
        path.relative_to(first.output_dir).as_posix()
        for path in first.output_dir.rglob("*")
        if path.is_file()
        and path.read_bytes()
        != (second.output_dir / path.relative_to(first.output_dir)).read_bytes()
    }
    if isinstance(target, fr.targets.Px4Target):
        assert different == {"README.md"}
        readme = (second.output_dir / "README.md").read_text()
        assert str(second.output_dir) in readme
        assert str(first.output_dir) not in readme
        assert str(second.output_dir) in second.build_hint
        assert "EXTERNAL_MODULES_LOCATION=." in second.artifact.metadata["build_hint"]
    else:
        assert not different


def test_cache_and_bundle_prepare_assets_and_source_once(tmp_path: Path) -> None:
    @fr.block
    def Calculation() -> None:
        u = fr.input("u", 1)
        weights = fr.param("weights", default=np.arange(2048.0))
        fr.output("value", u + fr.math.sum(weights))

    @fr.system
    def Root() -> None:
        u = fr.input("u", 1)
        calculation = Calculation("calculation")
        u >> calculation.u
        fr.export(y=calculation.value)

    compiler = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path / "cache"))
    model = compiler.compile(Root.build("Root"), target=fr.targets.numpy)
    bundle = compiler.save(model, output_dir=tmp_path / "bundle")
    sources = {
        model.artifact.file(fr.ArtifactFile.BACKEND_SOURCE),
        bundle.file(fr.ArtifactFile.BACKEND_SOURCE),
    }
    system_files = {
        model.artifact.file(fr.ArtifactFile.SYSTEM_IR),
        bundle.file(fr.ArtifactFile.SYSTEM_IR),
    }
    source_reads = []
    system_reads = []
    read_text = Path.read_text

    def record_source(path, *args, **kwargs):
        if path in sources:
            source_reads.append(path)
        if path in system_files:
            system_reads.append(path)
        return read_text(path, *args, **kwargs)

    for index, load in enumerate(
        (
            lambda: compiler.compile(Root.build("Root"), target=fr.targets.numpy),
            lambda: compiler.load(bundle.path, target=fr.targets.numpy),
        )
    ):
        source_reads.clear()
        system_reads.clear()
        profile = cProfile.Profile()
        with patch.object(Path, "read_text", record_source), profile:
            restored = load()
        assert len(source_reads) == 1
        assert len(system_reads) == index
        assert (
            sum(
                entry.callcount
                for entry in profile.getstats()
                if isinstance(entry.code, CodeType)
                and entry.code.co_qualname == "PayloadRegistry.load"
            )
            == 1
        )
        calls = {
            name: sum(
                entry.callcount
                for entry in profile.getstats()
                if isinstance(entry.code, CodeType) and entry.code.co_qualname == name
            )
            for name in ("PayloadRegistry.collect", "ModelDescription.from_plan")
        }
        # Archive inspection and backend restoration each collect one unified
        # manifest, instead of scanning parameters and resources separately.
        assert calls["PayloadRegistry.collect"] == 2
        assert calls["ModelDescription.from_plan"] == 1
        np.testing.assert_allclose(restored.p.default(), model.p.default())
