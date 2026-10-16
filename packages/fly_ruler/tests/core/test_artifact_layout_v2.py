"""模型分组内各阶段并列；只接受新清单，支持新产物搬迁。"""

import fly_ruler_core as fr
from fly_ruler_core.artifacts.store import _ArtifactStore


@fr.system
def LayoutSystem():
    u = fr.input("u", 1)
    fr.export(y=u)


def test_layout_v2_groups_parallel_stages_and_shares_upstream(tmp_path):
    system = LayoutSystem.build("Grouped model")
    first = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path, dt=0.01)).compile(
        system, target=fr.targets.numpy
    )
    second = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path, dt=0.02)).compile(
        system, target=fr.targets.numpy
    )
    a, b = first.artifact, second.artifact
    assert a is not None and b is not None
    group = tmp_path / "v2" / "Grouped_model"
    for artifact in (a, b, a.dependency("plan"), a.dependency("system")):
        assert artifact.path == group / artifact.kind / artifact.key
        assert len(artifact.key) == 64
    assert a.key != b.key
    assert a.dependency("system").path == b.dependency("system").path
    assert a.dependency("plan").path == b.dependency("plan").path
    assert _ArtifactStore(tmp_path).open(a.path).key == a.key


def test_legacy_manifest_is_rejected_even_when_selected_explicitly(tmp_path):
    import pytest

    store = _ArtifactStore(tmp_path)
    old = tmp_path / "old_model" / ("a" * 64) / "system"
    store.write_json(old / "manifest.json", {"schema_version": 5, "kind": "system"})
    with pytest.raises(ValueError, match="schema/layout.*recompile"):
        store.open(old)


def test_model_groups_are_local_and_keys_are_not_shortened(tmp_path):
    store = _ArtifactStore(tmp_path)
    assert store.locate("First", "native", "a" * 64) == tmp_path / "v2/First/native" / (
        "a" * 64
    )
    assert store.locate("Second", "native", "a" * 64) != store.locate(
        "First", "native", "a" * 64
    )


def test_failed_publication_preserves_existing_artifact_and_logs(tmp_path):
    import pytest

    store = _ArtifactStore(tmp_path)
    target = store.locate("Model", "system", "a" * 64)
    original = target / "system_ir.json"
    store.write_json(original, {"version": "original"})
    store.publish(
        target,
        kind="system",
        key="a" * 64,
        metadata={},
        dependencies={},
        files={fr.ArtifactFile.SYSTEM_IR: original},
    )
    with (
        pytest.raises(RuntimeError, match="build failed") as error,
        store.building(target) as stage,
    ):
        store.write_bytes(stage / "build.log", b"failure details")
        raise RuntimeError("build failed")
    assert (
        store.open(target).file(fr.ArtifactFile.SYSTEM_IR).read_text()
        == '{\n  "version": "original"\n}'
    )
    assert any("logs retained" in note for note in error.value.__notes__)
    assert len(list(target.parent.glob(".stage-*/build.log"))) == 1


def test_successful_stage_preserves_relative_dependency_graph(tmp_path):
    store = _ArtifactStore(tmp_path)
    upstream = store.locate("Model", "system", "a" * 64)
    data = upstream / "system_ir.json"
    store.write_json(data, {"name": "Model"})
    system = store.publish(
        upstream,
        kind="system",
        key="a" * 64,
        metadata={},
        dependencies={},
        files={fr.ArtifactFile.SYSTEM_IR: data},
    )
    target = store.locate("Model", "plan", "b" * 64)
    with store.building(target) as stage:
        store.publish(
            stage,
            kind="plan",
            key="b" * 64,
            metadata={},
            dependencies={"system": system},
            files={},
        )
    assert store.open(target).dependency("system").path == upstream


def test_same_name_structure_changes_and_different_groups_coexist(tmp_path):
    @fr.system
    def Double():
        u = fr.input("u", 1)
        fr.export(y=2 * u)

    spec = fr.CompilerSpec(artifact_dir=tmp_path)
    a = (
        fr.Compiler(spec)
        .compile(LayoutSystem.build("Same"), target=fr.targets.numpy)
        .artifact
    )
    b = (
        fr.Compiler(spec)
        .compile(Double.build("Same"), target=fr.targets.numpy)
        .artifact
    )
    other = (
        fr.Compiler(spec)
        .compile(LayoutSystem.build("Other"), target=fr.targets.numpy)
        .artifact
    )
    assert a is not None and b is not None and other is not None
    assert a.path.parent == b.path.parent
    assert a.dependency("system").key != b.dependency("system").key
    assert a.path.parent.parent != other.path.parent.parent
    assert all(
        _ArtifactStore(tmp_path).open(item.path).key == item.key
        for item in (a, b, other)
    )


def test_readonly_misses_v2_but_explicit_moved_manifest_still_loads(tmp_path):
    import pytest

    model = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path)).compile(
        LayoutSystem.build("Moved"), target=fr.targets.numpy
    )
    assert model.artifact is not None
    key = model.artifact.key
    moved = tmp_path / "old-location"
    (tmp_path / "v2" / "Moved").rename(moved)
    with pytest.raises(FileNotFoundError, match="readonly.*cache miss"):
        fr.Compiler(
            fr.CompilerSpec(artifact_dir=tmp_path, cache_policy="readonly")
        ).compile(LayoutSystem.build("Moved"), target=fr.targets.numpy)
    loaded = fr.Compiler.load(moved / "program" / key, target=fr.targets.numpy)
    assert loaded.artifact is not None and loaded.artifact.key == key


def test_casadi_restore_requires_shared_function_graph(tmp_path):
    import pytest
    from fly_ruler_core.codegen.casadi.persistence import restore_casadi_function_set

    model = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path)).compile(
        LayoutSystem.build("Casadi"), target=fr.targets.casadi
    )
    assert model.artifact is not None
    files = dict(model.artifact.files)
    del files[fr.ArtifactFile.CASADI_FUNCTION_GRAPH]
    with pytest.raises(ValueError, match="shared function graph.*recompile"):
        restore_casadi_function_set(files, None)


def test_concurrent_native_publication_builds_once(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    store = _ArtifactStore(tmp_path)
    key = "a" * 64
    target = store.locate("Concurrent", "native", key)
    builds = []

    def publish():
        with store.lock(target.parent / f".{key}.lock"):
            if not (target / "manifest.json").is_file():
                with store.building(target) as stage:
                    module = stage / "module.so"
                    store.write_bytes(module, b"complete module")
                    store.publish(
                        stage,
                        kind="native",
                        key=key,
                        metadata={},
                        dependencies={},
                        files={fr.ArtifactFile.NATIVE_MODULE: module},
                    )
                    builds.append(key)
            return store.open(target).file(fr.ArtifactFile.NATIVE_MODULE).read_bytes()

    with ThreadPoolExecutor(max_workers=2) as executor:
        outputs = list(executor.map(lambda _: publish(), range(2)))
    assert outputs == [b"complete module", b"complete module"]
    assert builds == [key]


def test_native_conversion_follows_source_cache_not_converter_cache(tmp_path):
    import shutil

    import numpy as np

    converter_root = tmp_path / "converter"
    converter = fr.Compiler(fr.CompilerSpec(artifact_dir=converter_root))
    artifacts = []
    for name in ("first", "second"):
        source_root = tmp_path / name
        model = fr.Compiler(fr.CompilerSpec(artifact_dir=source_root)).compile(
            LayoutSystem.build("Converted"), target=fr.targets.casadi
        )
        native = converter.convert(model, target=fr.targets.NativeTarget())
        assert native.artifact is not None
        artifacts.append(native.artifact)
        assert native.artifact.path == (
            source_root / "v2/Converted/native" / native.artifact.key
        )
        np.testing.assert_allclose(native.observe_fn(0.0, [], [], [2.0], []), [2.0])
        project = converter.export(
            model, target=fr.targets.CppTarget(), output_dir=tmp_path / f"export-{name}"
        )
        assert project.artifact is not None
        assert project.artifact.path == (
            source_root / "v2/Converted/project" / project.artifact.key
        )
        # 上次来源 program 退出生命周期，不得污染另一同内容模型的缓存命中。
        if name == "first":
            assert model.artifact is not None
            shutil.rmtree(model.artifact.path)
    assert artifacts[0].key == artifacts[1].key
    assert not converter_root.exists()


def test_missing_or_wrong_layout_version_is_rejected(tmp_path):
    import json

    import pytest

    model = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path)).compile(
        LayoutSystem.build("Versioned"), target=fr.targets.numpy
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
            fr.Compiler.load(path, target=fr.targets.numpy)
