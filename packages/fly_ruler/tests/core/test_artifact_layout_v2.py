"""模型分组内各阶段并列；只接受新清单，支持新产物搬迁。"""

import shutil

import fly_ruler_core as core
import numpy as np
import pytest
from fly_ruler_core import api as fr
from fly_ruler_core import artifacts, targets
from fly_ruler_core import runtime as execution
from fly_ruler_core.artifacts.store import _ArtifactStore


@fr.system
def LayoutSystem():
    u = fr.input("u", 1)
    fr.export(y=u)


def test_model_settings_change_target_identity(tmp_path):
    program = core.compiler.prepare(LayoutSystem.build("Grouped model"))
    context = core.OperationContext(store=tmp_path)
    first = core.compiler.compile(program, target=targets.numpy, context=context)
    changed = core.compiler.prepare(
        LayoutSystem.build("Grouped model"), settings=core.ModelSettings(dt=0.02)
    )
    second = core.compiler.compile(changed, target=targets.numpy, context=context)
    assert first.artifact.key != second.artifact.key
    assert core.artifacts.read_program(first.path).settings.dt == 0.01
    assert core.artifacts.read_program(second.path).settings.dt == 0.02


def test_failed_publication_preserves_existing_artifact_and_logs(tmp_path):
    import pytest

    store = _ArtifactStore(tmp_path)
    target = store.locate("Model", "plan", "a" * 64)
    original = target / "system_ir.json"
    store.write_json(original, {"version": "original"})
    store.publish(
        target,
        kind="plan",
        key="a" * 64,
        metadata={},
        dependencies={},
        files={artifacts.ArtifactFile.SYSTEM_IR: original},
    )
    with (
        pytest.raises(RuntimeError, match="build failed") as error,
        store.building(target) as stage,
    ):
        store.write_bytes(stage / "build.log", b"failure details")
        raise RuntimeError("build failed")
    assert (
        store.open(target).file(artifacts.ArtifactFile.SYSTEM_IR).read_text()
        == '{\n  "version": "original"\n}'
    )
    assert any("logs retained" in note for note in error.value.__notes__)
    assert len(list(target.parent.glob(".stage-*/build.log"))) == 1


def test_successful_stage_preserves_relative_dependency_graph(tmp_path):
    store = _ArtifactStore(tmp_path)
    upstream = store.locate("Model", "plan", "a" * 64)
    data = upstream / "system_ir.json"
    store.write_json(data, {"name": "Model"})
    system = store.publish(
        upstream,
        kind="plan",
        key="a" * 64,
        metadata={},
        dependencies={},
        files={artifacts.ArtifactFile.SYSTEM_IR: data},
    )
    target = store.locate("Model", "plan", "b" * 64)
    with store.building(target) as stage:
        store.publish(
            stage,
            kind="plan",
            key="b" * 64,
            metadata={},
            dependencies={"plan": system},
            files={},
        )
    assert store.open(target).dependency("plan").path == upstream


def test_same_name_models_coexist_and_restore_correct_outputs(tmp_path):
    @fr.system
    def Double():
        u = fr.input("u", 1)
        fr.export(y=2.0 * u)

    context = core.OperationContext(store=tmp_path)
    generated = [
        core.compiler.compile(
            core.compiler.prepare(source), target=targets.numpy, context=context
        )
        for source in (
            LayoutSystem.build("Same"),
            Double.build("Same"),
            LayoutSystem.build("Other"),
        )
    ]
    assert generated[0].path != generated[1].path
    assert generated[0].path != generated[2].path
    for target, expected in zip(generated, (2.0, 4.0, 2.0), strict=True):
        runtime = execution.bind(target)
        result = runtime.continuous_fn(
            0.0, np.zeros(0), np.zeros(0), np.array([2.0]), np.zeros(0)
        )
        np.testing.assert_allclose(result.y, [expected])


def test_readonly_store_miss_does_not_prevent_explicit_relocation(tmp_path):
    store = tmp_path / "store"
    context = core.OperationContext(store=store)
    program = core.compiler.prepare(LayoutSystem.build("Moved"), context=context)
    target = core.compiler.compile(program, target=targets.numpy, context=context)
    relative = target.path.relative_to(store)
    moved = tmp_path / "moved"
    store.rename(moved)
    with pytest.raises(FileNotFoundError, match="readonly.*cache miss"):
        core.compiler.prepare(
            LayoutSystem.build("Moved"),
            context=core.OperationContext(store=store, cache="readonly"),
        )
    restored = execution.bind(moved / relative)
    np.testing.assert_allclose(
        restored.continuous_fn(
            0.0, np.zeros(0), np.zeros(0), np.array([2.0]), np.zeros(0)
        ).y,
        [2.0],
    )


def test_casadi_restore_requires_shared_function_graph(tmp_path):
    import pytest
    from fly_ruler_core.artifacts.casadi import _read_graph

    model = execution.bind(
        core.compiler.compile(
            core.compiler.prepare(
                LayoutSystem.build("Casadi"),
                context=core.OperationContext(store=tmp_path),
            ),
            target=targets.casadi,
            context=core.OperationContext(store=tmp_path),
        )
    )
    assert model.artifact is not None
    files = dict(model.artifact.files)
    del files[artifacts.ArtifactFile.CASADI_FUNCTION_GRAPH]
    with pytest.raises(ValueError, match="shared function graph.*recompile"):
        _read_graph(files)


def test_concurrent_native_publication_builds_once(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    store = _ArtifactStore(tmp_path)
    key = "a" * 64
    target = store.locate("Concurrent", "target-program", key)
    builds = []

    def publish():
        with store.lock(target.parent / f".{key}.lock"):
            if not (target / "manifest.json").is_file():
                with store.building(target) as stage:
                    module = stage / "module.so"
                    store.write_bytes(module, b"complete module")
                    store.publish(
                        stage,
                        kind="target-program",
                        key=key,
                        metadata={},
                        dependencies={},
                        files={artifacts.ArtifactFile.NATIVE_MODULE: module},
                    )
                    builds.append(key)
            return (
                store.open(target)
                .file(artifacts.ArtifactFile.NATIVE_MODULE)
                .read_bytes()
            )

    with ThreadPoolExecutor(max_workers=2) as executor:
        outputs = list(executor.map(lambda _: publish(), range(2)))
    assert outputs == [b"complete module", b"complete module"]
    assert builds == [key]


def test_native_and_project_operations_use_explicit_current_context(tmp_path):
    context = core.OperationContext(store=tmp_path / "current-store")
    outputs = []
    for name in ("first", "second"):
        source = tmp_path / name
        program = core.compiler.prepare(
            LayoutSystem.build("Converted"), context=core.OperationContext(store=source)
        )
        native = core.compiler.compile(
            program, target=targets.NativeTarget(), context=context
        )
        assert native.path.is_relative_to(context.store)
        model = execution.bind(native)
        np.testing.assert_allclose(model.observe_fn(0.0, [], [], [2.0], []), [2.0])
        project = core.projects.export(
            program,
            target=targets.CppTarget(),
            output_dir=tmp_path / f"export-{name}",
            context=context,
        )
        shutil.rmtree(source)
        restored = core.artifacts.read_program(project.output_dir)
        assert restored.name == "Converted"
        outputs.append(native)
    assert outputs[0].artifact.key == outputs[1].artifact.key
    assert outputs[1].artifact.cache_hit


def test_missing_or_wrong_layout_version_is_rejected(tmp_path):
    import json

    import pytest

    model = execution.bind(
        core.compiler.compile(
            core.compiler.prepare(
                LayoutSystem.build("Versioned"),
                context=core.OperationContext(store=tmp_path),
            ),
            target=targets.numpy,
            context=core.OperationContext(store=tmp_path),
        )
    )
    assert model.artifact is not None
    path = model.artifact.manifest_path
    manifest = json.loads(path.read_text())
    for layout in (None, 1):
        if layout is None:
            manifest.pop("layout_version")
        else:
            manifest["layout_version"] = layout
        path.write_text(json.dumps(manifest))
        with pytest.raises(ValueError, match="schema/layout.*recompile"):
            execution.bind(path)


def test_snapshot_and_integrity_scopes_on_moved_target(tmp_path):
    import json

    program = core.compiler.prepare(LayoutSystem.build("Snapshot"))
    target = core.compiler.compile(program, target=targets.numpy)
    saved = artifacts.save(target, output_dir=tmp_path / "saved")
    moved = saved.rename(tmp_path / "moved")
    reader = artifacts.open(moved)
    manifest = reader.path
    original = manifest.read_bytes()
    raw = json.loads(original)
    raw["kind"] = "model-program"
    manifest.write_text(json.dumps(raw))
    assert artifacts.open(moved).kind == "model-program"
    assert reader.kind == "target-program"
    assert reader.topology()["name"] == "Snapshot"
    manifest.write_bytes(original)

    source = reader.file("backend_source")
    source.write_text("# damaged source")
    assert reader.topology()["name"] == "Snapshot"
    with pytest.raises(ValueError, match="checksum"):
        artifacts.read_target(moved)
    reader.file("system_ir").write_text("{}")
    with pytest.raises(ValueError, match="checksum"):
        reader.topology()


def test_diamond_and_local_file_escape_on_saved_model(tmp_path):
    import json
    import os

    tree = tmp_path / "tree"
    program = core.compiler.prepare(LayoutSystem.build("Diamond"))
    saved = artifacts.save(program, output_dir=tree / "model")
    store = _ArtifactStore(tree)
    base = store.open(saved)
    edges = {
        name: store.publish(
            tree / name,
            kind="plan",
            key=name,
            metadata={},
            dependencies={"model": base},
            files={},
        )
        for name in ("left", "right")
    }
    store.publish(
        tree / "root",
        kind="plan",
        key="root",
        metadata={},
        dependencies=edges,
        files={},
    )
    moved = tree.rename(tmp_path / "moved")
    root = moved / "root"
    assert artifacts.open(root).topology()["name"] == "Diamond"
    reopened = store.open(root)
    assert (
        reopened.dependencies["left"].dependencies["model"]
        is reopened.dependencies["right"].dependencies["model"]
    )

    # A dependency may point to a sibling; a file entry must not escape its owner.
    manifest = moved / "model" / "manifest.json"
    data = json.loads(manifest.read_bytes())
    entry = data["files"]["system_ir"]
    topology = reopened.file(artifacts.ArtifactFile.SYSTEM_IR)
    (moved / "outside.json").write_bytes(topology.read_bytes())
    if os.name == "posix":  # Windows 创建符号链接可能需要额外权限。
        reader = artifacts.open(root)
        assert reader.has_file("system_ir")
        topology.unlink()
        topology.symlink_to(moved / "outside.json")
        with pytest.raises(ValueError, match="system_ir"):
            reader.topology()
    entry["path"] = "../outside.json"
    manifest.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="must be relative"):
        artifacts.open(root).topology()
    with pytest.raises(ValueError, match="must be relative"):
        store.open(root)


def test_invalid_file_record_is_diagnosed_at_its_consumption_boundary(tmp_path):
    import json

    target = core.compiler.compile(
        core.compiler.prepare(LayoutSystem.build("BadRecord")), target=targets.numpy
    )
    saved = artifacts.save(target, output_dir=tmp_path / "saved")
    manifest = saved / "manifest.json"
    raw = json.loads(manifest.read_bytes())
    raw["files"]["backend_source"]["size"] = True
    manifest.write_text(json.dumps(raw))

    reader = artifacts.open(saved)
    assert reader.topology()["name"] == "BadRecord"
    assert artifacts.read_program(saved).program_key == target.program.program_key
    with pytest.raises(ValueError, match="backend_source") as failure:
        reader.file("backend_source")
    assert "size" in str(failure.value)
    with pytest.raises(ValueError, match="backend_source"):
        artifacts.read_target(saved)
