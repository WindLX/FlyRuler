from __future__ import annotations

import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import fly_ruler_core as core
import numpy as np
import pytest
from fly_ruler_core import api as fr
from fly_ruler_core import artifacts, runtime, targets
from fly_ruler_core import runtime as execution
from fly_ruler_core.artifacts.store import (
    _LAYOUT_VERSION,
    _SCHEMA_VERSION,
    _ArtifactStore,
)
from fly_ruler_core.model.declaration import ModelDeclaration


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


@pytest.mark.parametrize("backend", ["numpy", "casadi", "jax"])
def test_backend_artifact_round_trip(tmp_path: Path, backend: str) -> None:
    context = core.OperationContext(store=tmp_path / "cache")
    target = {"numpy": targets.numpy, "casadi": targets.casadi, "jax": targets.jax}[
        backend
    ]
    program = core.compiler.prepare(
        ArtifactSystem.build("ArtifactSystem"), context=context
    )
    first = core.compiler.compile(program, target=target, context=context)
    cached = core.compiler.compile(program, target=target, context=context)
    assert not first.artifact.cache_hit
    assert cached.artifact.cache_hit
    assert first.artifact.key == cached.artifact.key
    saved = core.artifacts.save(cached, output_dir=tmp_path / "saved")
    restored = execution.bind(saved)
    result = restored.discrete_fn(
        0.0,
        restored.x.build({"Root.plant::x": [1.0]}),
        restored.xd.build(),
        restored.u.build({"Root::u": [2.0]}),
        restored.p.default(),
    )
    np.testing.assert_allclose(restored.to_numpy(result.x_next).reshape(-1), [1.02])


@pytest.mark.parametrize("change", ["expression", "table", "default"])
def test_semantic_ir_changes_invalidate_cache(tmp_path: Path, change: str) -> None:
    def build(*, changed: bool) -> ModelDeclaration:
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

    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(),
        core.CompileOptions(),
        core.OperationContext(store=tmp_path),
    )
    first = execution.bind(
        core.compiler.compile(
            core.compiler.prepare(
                build(changed=False),
                settings=compiler_settings,
                context=compiler_context,
            ),
            target=targets.numpy,
            options=compiler_options,
            context=compiler_context,
        )
    )
    same = execution.bind(
        core.compiler.compile(
            core.compiler.prepare(
                build(changed=False),
                settings=compiler_settings,
                context=compiler_context,
            ),
            target=targets.numpy,
            options=compiler_options,
            context=compiler_context,
        )
    )
    changed = execution.bind(
        core.compiler.compile(
            core.compiler.prepare(
                build(changed=True),
                settings=compiler_settings,
                context=compiler_context,
            ),
            target=targets.numpy,
            options=compiler_options,
            context=compiler_context,
        )
    )
    assert first.artifact is not None and same.artifact is not None
    assert changed.artifact is not None
    assert same.artifact.cache_hit and same.artifact.key == first.artifact.key
    assert not changed.artifact.cache_hit
    assert changed.artifact.key != first.artifact.key
    assert changed.program.system_ir != first.program.system_ir
    _, _, y, _ = changed.continuous_fn(
        0.0,
        changed.x.build(),
        changed.xd.build(),
        changed.u.build({"Root::q": [0.5]}),
        changed.p.default(),
    )
    np.testing.assert_allclose(y, [1.5 if change == "expression" else 1.0])


def test_readonly_miss_and_temporary_default_store(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="readonly.*cache miss"):
        core.compiler.prepare(
            ArtifactSystem.build("ArtifactSystem"),
            context=core.OperationContext(store=tmp_path, cache="readonly"),
        )
    program = core.compiler.prepare(ArtifactSystem.build("ArtifactSystem"))
    generated = core.compiler.compile(program, target=targets.numpy)
    assert generated.path.is_dir()
    assert not list(tmp_path.iterdir())
    restored = execution.bind(generated)
    np.testing.assert_allclose(
        restored.continuous_fn(0.0, [1.0], [], [2.0], []).xdot, [2.0]
    )


def test_readonly_hit_and_rebuild_policy(tmp_path: Path) -> None:
    first = execution.bind(
        core.compiler.compile(
            core.compiler.prepare(
                ArtifactSystem.build("ArtifactSystem"),
                context=core.OperationContext(store=tmp_path),
            ),
            context=core.OperationContext(store=tmp_path),
        )
    )
    readonly = execution.bind(
        core.compiler.compile(
            core.compiler.prepare(
                ArtifactSystem.build("ArtifactSystem"),
                context=core.OperationContext(store=tmp_path, cache="readonly"),
            ),
            context=core.OperationContext(store=tmp_path, cache="readonly"),
        )
    )
    rebuilt = execution.bind(
        core.compiler.compile(
            core.compiler.prepare(
                ArtifactSystem.build("ArtifactSystem"),
                context=core.OperationContext(store=tmp_path, cache="refresh"),
            ),
            context=core.OperationContext(store=tmp_path, cache="refresh"),
        )
    )
    assert first.artifact is not None
    assert readonly.artifact is not None
    assert rebuilt.artifact is not None
    assert readonly.artifact.cache_hit
    assert not rebuilt.artifact.cache_hit
    assert rebuilt.artifact.key == first.artifact.key


def test_concurrent_compiles_publish_one_valid_artifact(tmp_path: Path) -> None:
    def compile_once() -> runtime.RuntimeInstance[np.ndarray]:
        return execution.bind(
            core.compiler.compile(
                core.compiler.prepare(
                    ArtifactSystem.build("ArtifactSystem"),
                    context=core.OperationContext(store=tmp_path),
                ),
                target=targets.numpy,
                context=core.OperationContext(store=tmp_path),
            )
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
    restored = execution.bind(models[0].artifact.manifest_path)
    np.testing.assert_allclose(
        restored.u.build({"Root::u": [2.0]}),
        [2.0],
    )


def test_casadi_functions_restore_from_generated_artifact(tmp_path: Path) -> None:
    program = core.compiler.prepare(ArtifactSystem.build("ArtifactSystem"))
    generated = core.compiler.compile(program, target=targets.casadi)
    saved = core.artifacts.save(generated, output_dir=tmp_path / "saved")
    restored = execution.bind(saved)
    assert tuple(
        fn.name()
        for fn in (
            restored.function_set.continuous,
            restored.function_set.constrain,
            restored.function_set.discrete,
        )
    ) == ("continuous_fn", "constrain_fn", "discrete_fn")
    np.testing.assert_allclose(
        restored.to_numpy(
            restored.discrete_fn(0.0, [1.0], [], [2.0], []).x_next
        ).reshape(-1),
        [1.02],
    )


def test_jax_backend_artifact_round_trip(tmp_path: Path) -> None:
    jax = pytest.importorskip("jax")
    jax.config.update("jax_enable_x64", True)
    model = execution.bind(
        core.compiler.compile(
            core.compiler.prepare(
                ArtifactSystem.build("ArtifactSystem"),
                context=core.OperationContext(store=tmp_path),
            ),
            target=targets.jax,
            context=core.OperationContext(store=tmp_path),
        )
    )
    assert model.artifact is not None
    restored = execution.bind(model.artifact.manifest_path)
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

    model = execution.bind(
        core.compiler.compile(
            core.compiler.prepare(
                LargeParameterSystem.build("LargeParameterSystem"),
                context=core.OperationContext(store=tmp_path),
            ),
            target=targets.numpy,
            context=core.OperationContext(store=tmp_path),
        )
    )
    assert model.artifact is not None
    warm = execution.bind(
        core.compiler.compile(
            core.compiler.prepare(
                LargeParameterSystem.build("LargeParameterSystem"),
                context=core.OperationContext(store=tmp_path),
            ),
            target=targets.numpy,
            context=core.OperationContext(store=tmp_path),
        )
    )
    assert warm.artifact is not None and warm.artifact.cache_hit
    script = """from fly_ruler_core import runtime as execution, targets

import sys
import fly_ruler_core as core
from fly_ruler_core import api as fr

model = execution.bind(sys.argv[1])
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


def test_one_prepared_program_generates_multiple_backends(tmp_path: Path) -> None:
    program = core.compiler.prepare(ArtifactSystem.build("ArtifactSystem"))
    for target in (targets.numpy, targets.casadi):
        generated = core.compiler.compile(program, target=target)
        saved = core.artifacts.save(generated, output_dir=tmp_path / target.name)
        restored = execution.bind(saved)
        np.testing.assert_allclose(
            restored.to_numpy(
                restored.continuous_fn(0.0, [1.0], [], [2.0], []).xdot
            ).reshape(-1),
            [2.0],
        )


def test_artifact_keys_change_with_backend_configuration(tmp_path: Path) -> None:
    euler = execution.bind(
        core.compiler.compile(
            core.compiler.prepare(
                ArtifactSystem.build("ArtifactSystem"),
                settings=core.ModelSettings(integrator="euler", dt=0.01),
                context=core.OperationContext(store=tmp_path),
            ),
            context=core.OperationContext(store=tmp_path),
        )
    )
    rk4 = execution.bind(
        core.compiler.compile(
            core.compiler.prepare(
                ArtifactSystem.build("ArtifactSystem"),
                settings=core.ModelSettings(integrator="rk4", dt=0.01),
                context=core.OperationContext(store=tmp_path),
            ),
            context=core.OperationContext(store=tmp_path),
        )
    )
    slower = execution.bind(
        core.compiler.compile(
            core.compiler.prepare(
                ArtifactSystem.build("ArtifactSystem"),
                settings=core.ModelSettings(integrator="euler", dt=0.02),
                context=core.OperationContext(store=tmp_path),
            ),
            context=core.OperationContext(store=tmp_path),
        )
    )
    assert euler.artifact is not None
    assert rk4.artifact is not None
    assert slower.artifact is not None
    assert len({euler.artifact.key, rk4.artifact.key, slower.artifact.key}) == 3


def test_corrupt_artifact_is_rejected(tmp_path: Path) -> None:
    model = execution.bind(
        core.compiler.compile(
            core.compiler.prepare(
                ArtifactSystem.build("ArtifactSystem"),
                context=core.OperationContext(store=tmp_path),
            ),
            context=core.OperationContext(store=tmp_path),
        )
    )
    assert model.artifact is not None
    source = model.artifact.file(artifacts.ArtifactFile.BACKEND_SOURCE)
    source.write_text("corrupt", encoding="utf-8")
    with pytest.raises(ValueError, match="checksum mismatch"):
        execution.bind(model.artifact.path)
    repaired = core.compiler.compile(
        model.program, context=core.OperationContext(store=tmp_path)
    )
    assert repaired.artifact.key == model.artifact.key
    restored = execution.bind(repaired)
    assert restored.n_x == model.n_x


def test_missing_artifact_file_is_rejected(tmp_path: Path) -> None:
    model = execution.bind(
        core.compiler.compile(
            core.compiler.prepare(
                ArtifactSystem.build("ArtifactSystem"),
                context=core.OperationContext(store=tmp_path),
            ),
            context=core.OperationContext(store=tmp_path),
        )
    )
    assert model.artifact is not None
    model.artifact.file(artifacts.ArtifactFile.BACKEND_SOURCE).unlink()
    with pytest.raises(ValueError, match="file is missing"):
        execution.bind(model.artifact.path)


def test_artifact_dependency_cycle_is_rejected(tmp_path: Path) -> None:
    store = _ArtifactStore(tmp_path)
    first = tmp_path / "first"
    second = tmp_path / "second"
    store.write_json(
        first / "manifest.json",
        {
            "schema_version": _SCHEMA_VERSION,
            "layout_version": _LAYOUT_VERSION,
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
            "schema_version": _SCHEMA_VERSION,
            "layout_version": _LAYOUT_VERSION,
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
            "schema_version": _SCHEMA_VERSION,
            "layout_version": _LAYOUT_VERSION,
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
        files={artifacts.ArtifactFile.SYSTEM_IR: first_file},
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
            files={artifacts.ArtifactFile.SYSTEM_IR: conflicting_file},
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

    model = execution.bind(
        core.compiler.compile(
            core.compiler.prepare(
                DeepSystem.build("DeepSystem"),
                context=core.OperationContext(store=tmp_path),
            ),
            target=targets.numpy,
            context=core.OperationContext(store=tmp_path),
        )
    )
    assert model.artifact is not None
    restored = execution.bind(model.artifact.manifest_path)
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

    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(),
        core.CompileOptions(),
        core.OperationContext(store=tmp_path / "cache"),
    )
    model = execution.bind(
        core.compiler.compile(
            core.compiler.prepare(
                Root.build("Root"), settings=compiler_settings, context=compiler_context
            ),
            target=targets.numpy,
            options=compiler_options,
            context=compiler_context,
        )
    )
    assert model.artifact is not None
    stored = json.loads(
        model.artifact.file(artifacts.ArtifactFile.SYSTEM_IR).read_text()
    )
    assert stored["description"] == Root.description
    assert stored["subsystems"][0]["description"] == Child.description
    assert (
        stored["subsystems"][0]["blocks"]["Root.child.plant"]["description"]
        == Plant.description
    )
    cached = execution.bind(
        core.compiler.compile(
            core.compiler.prepare(
                Root.build("Root"), settings=compiler_settings, context=compiler_context
            ),
            target=targets.numpy,
            options=compiler_options,
            context=compiler_context,
        )
    )
    assert cached.artifact is not None and cached.artifact.cache_hit
    assert dict(cached.program.system_ir) == dict(model.program.system_ir)
    loaded = execution.bind(model.artifact.path)
    bundle = core.artifacts.save(model.target_program, output_dir=tmp_path / "bundle")
    restored = execution.bind(bundle)
    for inspected in (model, cached, loaded, restored):
        system = dict(inspected.program.system_ir)
        assert system["description"] == Root.description
        child = system["subsystems"][0]
        assert child["description"] == Child.description
        assert child["blocks"]["Root.child.plant"]["description"] == Plant.description


@pytest.mark.parametrize("target", [targets.CppTarget(), targets.Px4Target()])
def test_project_identity_is_independent_of_delivery_directory(
    tmp_path: Path, target
) -> None:
    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(),
        core.CompileOptions(),
        core.OperationContext(store=tmp_path / "cache"),
    )
    model = execution.bind(
        core.compiler.compile(
            core.compiler.prepare(
                ArtifactSystem.build("Root"),
                settings=compiler_settings,
                context=compiler_context,
            ),
            options=compiler_options,
            context=compiler_context,
        )
    )
    first = core.projects.export(
        model.target_program,
        target=target,
        output_dir=tmp_path / "first",
        context=compiler_context,
    )
    second = core.projects.export(
        model.target_program,
        target=target,
        output_dir=tmp_path / "second",
        context=compiler_context,
    )
    assert first.artifact.key == second.artifact.key
    assert not first.artifact.cache_hit
    assert second.artifact.cache_hit
    for project in (first, second):
        program = core.artifacts.read_program(project.output_dir)
        runtime = execution.bind(core.compiler.compile(program, target=targets.numpy))
        result = runtime.discrete_fn(
            0.0,
            runtime.x.build(),
            runtime.xd.build(),
            runtime.u.build({"Root::u": [2.0]}),
            runtime.p.default(),
        )
        np.testing.assert_allclose(result.x_next, [0.02])
    if isinstance(target, targets.Px4Target):
        assert str(second.output_dir) in second.build_hint


@pytest.mark.parametrize("legacy_target", ["python", "python_batch"])
def test_withdrawn_target_stays_inspectable_without_binding(
    tmp_path: Path, legacy_target: str
) -> None:
    """A withdrawn execution target still carries portable model facts."""
    program = core.compiler.prepare(ArtifactSystem.build("Root"))
    target = core.compiler.compile(program, target=targets.numpy)
    saved = core.artifacts.save(target, output_dir=tmp_path / "legacy")
    manifest = saved / "manifest.json"
    content = json.loads(manifest.read_text())
    content["metadata"].update(
        backend="torch",
        target=legacy_target,
        backend_options={"device": "cpu", "dtype": "float64"},
    )
    manifest.write_text(json.dumps(content))
    reader = core.artifacts.open(saved)
    assert reader.describe()["name"] == program.name
    assert reader.topology() == program.system_ir
    recovered = core.artifacts.read_program(saved)
    assert recovered.settings == program.settings
    with pytest.raises(ValueError, match="Torch support has been withdrawn"):
        execution.bind(saved)
