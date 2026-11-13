"""依赖裁切策略跨缓存、保存恢复、转换、导出和 native batch 的契约。"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import warnings
from dataclasses import FrozenInstanceError
from pathlib import Path

import fly_ruler_core as core
import numpy as np
import pytest
from fly_ruler_core import api as fr
from fly_ruler_core import runtime, targets
from fly_ruler_core.artifacts import ArtifactFile
from fly_ruler_core.codegen.options import CompileOptions


@fr.block
def LifecyclePlant() -> None:
    command = fr.input("command", (1,))
    probe = fr.input("probe", (2,))
    state = fr.state("state", (1,))
    fr.dynamics({state: -state + command})
    fr.output("response", state)
    branch = fr.math.exp(fr.math.sin(probe))
    fr.output("unused_diagnostic", fr.math.sum(branch))


@fr.system
def LifecycleSystem() -> None:
    command = fr.input("command", (1,))
    probe = fr.input("probe", (2,))
    plant = LifecyclePlant("plant")
    command >> plant.command
    probe >> plant.probe
    fr.export(response=plant.response)


@fr.system
def PhaseRootsSystem() -> None:
    """所有声明支路都成为顶层输出，因此只发生入口级裁切。"""
    command = fr.input("command", (1,))
    probe = fr.input("probe", (2,))
    plant = LifecyclePlant("plant")
    command >> plant.command
    probe >> plant.probe
    fr.export(response=plant.response, diagnostic=plant.unused_diagnostic)


def test_pruning_cache_policy_key_warnings_and_readonly_hits(tmp_path: Path) -> None:
    source = LifecycleSystem.build("Root")
    shared_cache = tmp_path / "cache"

    with pytest.warns(RuntimeWarning, match="prun"):
        pruned = runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(
                    source,
                    context=core.OperationContext(store=shared_cache, cache="reuse"),
                ),
                options=core.CompileOptions(prune_unused=True),
                context=core.OperationContext(store=shared_cache, cache="reuse"),
            )
        )
    assert pruned.artifact is not None
    assert pruned.optimization.enabled
    assert not pruned.artifact.cache_hit

    with warnings.catch_warnings(record=True) as captured:
        warnings.simplefilter("always")
        cached = runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(
                    LifecycleSystem.build("Root"),
                    context=core.OperationContext(store=shared_cache, cache="reuse"),
                ),
                options=core.CompileOptions(prune_unused=True),
                context=core.OperationContext(store=shared_cache, cache="reuse"),
            )
        )
    assert not captured
    assert cached.artifact is not None and cached.artifact.cache_hit
    assert cached.optimization == pruned.optimization

    # The policy enters the artifact key; false keeps the complete kernel.
    full = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                LifecycleSystem.build("Root"),
                context=core.OperationContext(store=shared_cache, cache="reuse"),
            ),
            options=core.CompileOptions(prune_unused=False),
            context=core.OperationContext(store=shared_cache, cache="reuse"),
        )
    )
    assert full.artifact is not None
    assert full.artifact.key != pruned.artifact.key
    assert not full.optimization.enabled

    # readonly consumes the exact policy key and reports a cache hit without re-warning.
    with warnings.catch_warnings(record=True) as captured:
        warnings.simplefilter("always")
        readonly = runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(
                    LifecycleSystem.build("Root"),
                    context=core.OperationContext(store=shared_cache, cache="readonly"),
                ),
                options=core.CompileOptions(prune_unused=True),
                context=core.OperationContext(store=shared_cache, cache="readonly"),
            )
        )
    assert not captured
    assert readonly.artifact is not None and readonly.artifact.cache_hit
    assert readonly.optimization == pruned.optimization

    with pytest.warns(RuntimeWarning, match="prun"):
        rebuilt = runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(
                    LifecycleSystem.build("Root"),
                    context=core.OperationContext(store=shared_cache, cache="refresh"),
                ),
                options=core.CompileOptions(prune_unused=True),
                context=core.OperationContext(store=shared_cache, cache="refresh"),
            )
        )
    assert rebuilt.artifact is not None and not rebuilt.artifact.cache_hit
    assert rebuilt.optimization == pruned.optimization

    # A temporary operation compiles independently and reports actual removals.
    with pytest.warns(RuntimeWarning, match="prun"):
        uncached = runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(LifecycleSystem.build("Root")),
                options=core.CompileOptions(prune_unused=True),
            )
        )
    assert uncached.target_program.path.is_dir()
    assert uncached.optimization.removed_branches


@pytest.mark.parametrize("prune_unused", [False, True])
def test_cache_off_bundle_move_and_fresh_process_preserve_pruning_policy(
    tmp_path: Path, prune_unused: bool
) -> None:
    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(),
        core.CompileOptions(prune_unused=prune_unused),
        core.OperationContext(),
    )
    if prune_unused:
        with pytest.warns(RuntimeWarning, match="prun"):
            model = runtime.bind(
                core.compiler.compile(
                    core.compiler.prepare(
                        LifecycleSystem.build("Root"),
                        settings=compiler_settings,
                        context=compiler_context,
                    ),
                    target=targets.numpy,
                    options=compiler_options,
                    context=compiler_context,
                )
            )
    else:
        model = runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(
                    LifecycleSystem.build("Root"),
                    settings=compiler_settings,
                    context=compiler_context,
                ),
                target=targets.numpy,
                options=compiler_options,
                context=compiler_context,
            )
        )
    assert model.target_program.description.prune_unused is prune_unused
    assert model.optimization.enabled is prune_unused
    if prune_unused:
        assert model.optimization.removed_branches
    else:
        assert model.optimization.removed_branches == ()
    assert model.optimization.entries
    if prune_unused:
        assert any(entry.retained < entry.total for entry in model.optimization.entries)
    else:
        assert all(
            entry.retained == entry.total
            for entry in model.optimization.entries
            if entry.entry != "observe"
        )
    assert (
        "unused_diagnostic"
        in model.artifact.file(ArtifactFile.BACKEND_SOURCE).read_text(encoding="utf-8")
    ) is (not prune_unused)
    with pytest.raises(FrozenInstanceError):
        model.optimization.enabled = True  # type: ignore[misc]

    saved = tmp_path / "bundle"
    core.artifacts.save(model.target_program, output_dir=saved)
    moved = tmp_path / "moved-bundle"
    shutil.move(saved, moved)
    restored = runtime.bind(moved)
    assert restored.target_program.description.prune_unused is prune_unused
    assert restored.optimization == model.optimization
    assert (
        "unused_diagnostic"
        in restored.artifact.file(ArtifactFile.BACKEND_SOURCE).read_text(
            encoding="utf-8"
        )
    ) is (not prune_unused)

    child = subprocess.run(
        [
            sys.executable,
            "-c",
            """from fly_ruler_core import artifacts, runtime
from fly_ruler_core.artifacts import ArtifactFile
import sys

m = runtime.bind(sys.argv[1])
assert m.target_program.description.prune_unused is (sys.argv[2] == "true")
assert m.optimization.enabled is (sys.argv[2] == "true")
assert bool(m.optimization.removed_branches) is (sys.argv[2] == "true")
source = m.artifact.file(ArtifactFile.BACKEND_SOURCE).read_text()
assert ("unused_diagnostic" in source) is (
    sys.argv[2] != "true"
)
""",
            str(moved),
            str(prune_unused).lower(),
        ],
        cwd=tmp_path,
        env=os.environ.copy(),
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert child.returncode == 0, child.stdout + child.stderr


def test_phase_entry_pruning_warns_without_global_dead_branches() -> None:
    with pytest.warns(RuntimeWarning, match="entry expression roots"):
        model = runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(PhaseRootsSystem.build("Root")),
                options=core.CompileOptions(prune_unused=True),
            )
        )
    assert model.optimization.removed_branches == ()
    assert model.optimization.entries
    assert any(entry.retained < entry.total for entry in model.optimization.entries)


def test_pruned_cache_rejects_previous_artifact_schema(tmp_path: Path) -> None:
    with pytest.warns(RuntimeWarning, match="prun"):
        model = runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(
                    LifecycleSystem.build("Root"),
                    context=core.OperationContext(store=tmp_path),
                ),
                options=core.CompileOptions(prune_unused=True),
                context=core.OperationContext(store=tmp_path),
            )
        )
    assert model.artifact is not None
    manifest_path = model.artifact.manifest_path
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["schema_version"] -= 1
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match="Unsupported FlyRuler artifact schema"):
        runtime.bind(model.artifact.path)


def test_native_convert_batch_sizes_and_cpp_export_inherit_pruned_plan(
    tmp_path: Path,
) -> None:
    with pytest.warns(RuntimeWarning, match="prun"):
        casadi_model = runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(
                    LifecycleSystem.build("Root"), settings=core.ModelSettings(dt=0.1)
                ),
                target=targets.casadi,
                options=core.CompileOptions(prune_unused=True),
            )
        )
    assert casadi_model.optimization.removed_branches

    exporter_context = core.OperationContext(
        cache="reuse", store=tmp_path / "export-cache"
    )
    project = core.projects.export(
        casadi_model.target_program,
        target=targets.CppTarget(project_name="pruned_model"),
        output_dir=tmp_path / "cpp",
        context=exporter_context,
    )
    assert project.artifact is not None

    converter_context = core.OperationContext()
    for batch_size in (1, 4):
        batch = runtime.bind(
            core.compiler.compile(
                casadi_model.program,
                target=targets.NativeBatchTarget(batch_size=batch_size),
                context=converter_context,
                options=CompileOptions(
                    prune_unused=casadi_model.target_program.description.prune_unused
                ),
            )
        )
        assert batch.batch_size == batch_size
        assert batch.target_program.description.prune_unused is True
        assert batch.optimization == casadi_model.optimization
        x = batch.x.build(
            {"Root.plant::state": np.full((batch_size, 1), 1.0, dtype=float)}
        )
        xd = batch.xd.build()
        u = batch.u.build(
            {
                "Root::command": np.full((batch_size, 1), 0.5, dtype=float),
                "Root::probe": np.zeros((batch_size, 2), dtype=float),
            }
        )
        result = batch.discrete_fn(0.0, x, xd, u, batch.p.default())
        np.testing.assert_allclose(result.x_next, np.full((batch_size, 1), 0.95))
        np.testing.assert_allclose(result.y, np.full((batch_size, 1), 0.95))


def _native_observables(
    model: runtime.NativeModel | runtime.BatchModel, batch_size: int | None
) -> tuple[np.ndarray, ...]:
    size = 1 if batch_size is None else batch_size
    x_values = np.ones((1,)) if batch_size is None else np.ones((size, 1))
    command = np.full((1,), 0.5) if batch_size is None else np.full((size, 1), 0.5)
    probe = np.zeros((2,)) if batch_size is None else np.zeros((size, 2))
    x = model.x.build({"Root.plant::state": x_values})
    xd = model.xd.build()
    u = model.u.build({"Root::command": command, "Root::probe": probe})
    p = model.p.default()
    continuous = model.continuous_fn(0.0, x, xd, u, p)
    discrete = model.discrete_fn(0.0, x, xd, u, p)
    constrained = model.constrain_fn(0.0, x, xd, u, p)
    return tuple(
        np.asarray(value)
        for value in (
            continuous.xdot,
            continuous.xd_next,
            continuous.y,
            continuous.effects,
            discrete.x_next,
            discrete.xd_next,
            discrete.y,
            discrete.effects,
            constrained,
        )
    )


def test_native_scalar_and_batches_match_both_pruning_policies_and_restore(
    tmp_path: Path,
) -> None:
    compiled: dict[bool, runtime.CasadiModel] = {}
    for prune_unused in (False, True):
        with warnings.catch_warnings(record=True) as captured:
            warnings.simplefilter("always")
            model = runtime.bind(
                core.compiler.compile(
                    core.compiler.prepare(
                        LifecycleSystem.build("Root"),
                        settings=core.ModelSettings(dt=0.01),
                        context=core.OperationContext(
                            store=tmp_path / "casadi-cache", cache="reuse"
                        ),
                    ),
                    target=targets.casadi,
                    options=core.CompileOptions(prune_unused=prune_unused),
                    context=core.OperationContext(
                        store=tmp_path / "casadi-cache", cache="reuse"
                    ),
                )
            )
        assert (
            any(
                issubclass(item.category, RuntimeWarning)
                and "prun" in str(item.message).lower()
                for item in captured
            )
            is prune_unused
        )
        assert model.target_program.description.prune_unused is prune_unused
        compiled[prune_unused] = model

    native_models: dict[
        tuple[bool, int | None], runtime.NativeModel | runtime.BatchModel
    ] = {}
    for prune_unused in (False, True):
        model = compiled[prune_unused]
        converter_context = core.OperationContext(
            store=tmp_path / "native-cache", cache="reuse"
        )
        for batch_size in (None, 1, 4):
            target = (
                targets.NativeTarget()
                if batch_size is None
                else targets.NativeBatchTarget(batch_size=batch_size)
            )
            native = runtime.bind(
                core.compiler.compile(
                    model.program,
                    target=target,
                    context=converter_context,
                    options=CompileOptions(
                        prune_unused=model.target_program.description.prune_unused
                    ),
                )
            )
            assert native.target_program.description.prune_unused is prune_unused
            assert native.optimization == model.optimization
            native_models[prune_unused, batch_size] = native

            saved = tmp_path / f"bundle-{prune_unused}-{batch_size}"
            core.artifacts.save(native.target_program, output_dir=saved)
            moved = tmp_path / f"moved-{prune_unused}-{batch_size}"
            shutil.move(saved, moved)
            restored = runtime.bind(moved)
            assert restored.target_program.description.prune_unused is prune_unused
            assert restored.optimization == native.optimization
            for expected, actual in zip(
                _native_observables(native, batch_size),
                _native_observables(restored, batch_size),
                strict=True,
            ):
                np.testing.assert_allclose(actual, expected)

    for batch_size in (None, 1, 4):
        full_values = _native_observables(native_models[False, batch_size], batch_size)
        pruned_values = _native_observables(native_models[True, batch_size], batch_size)
        for full_value, pruned_value in zip(full_values, pruned_values, strict=True):
            np.testing.assert_allclose(pruned_value, full_value)


def test_cpp_build_smoke_and_px4_metadata_keep_both_pruning_policies(
    tmp_path: Path,
) -> None:
    for prune_unused in (False, True):
        compiler_context = core.OperationContext()
        cpp_dir = tmp_path / f"cpp-{prune_unused}"
        with warnings.catch_warnings(record=True) as captured:
            warnings.simplefilter("always")
            cpp_project = core.projects.export(
                core.compiler.compile(
                    core.compiler.prepare(LifecycleSystem.build("Root")),
                    options=core.CompileOptions(prune_unused=prune_unused),
                ),
                target=targets.CppTarget(project_name="pruning_smoke"),
                output_dir=cpp_dir,
                context=compiler_context,
            )
        assert (
            any(
                issubclass(item.category, RuntimeWarning)
                and "prun" in str(item.message).lower()
                for item in captured
            )
            is prune_unused
        )
        cpp_info = json.loads((cpp_dir / "metadata" / "model_info.json").read_text())
        assert cpp_info["prune_unused"] is prune_unused
        assert cpp_project.target == "cpp_project"
        build_dir = tmp_path / f"cpp-build-{prune_unused}"
        subprocess.run(
            ["cmake", "-S", str(cpp_dir), "-B", str(build_dir)],
            check=True,
            capture_output=True,
            text=True,
        )
        subprocess.run(
            ["cmake", "--build", str(build_dir), "--target", "pruning_smoke_smoke"],
            check=True,
            capture_output=True,
            text=True,
        )
        smoke = subprocess.run(
            [str(build_dir / "pruning_smoke_smoke")],
            check=True,
            capture_output=True,
            text=True,
        )
        assert "x_next" in smoke.stdout

        px4_dir = tmp_path / f"px4-{prune_unused}"
        with warnings.catch_warnings(record=True) as captured:
            warnings.simplefilter("always")
            px4_project = core.projects.export(
                core.compiler.compile(
                    core.compiler.prepare(LifecycleSystem.build("Root")),
                    options=core.CompileOptions(prune_unused=prune_unused),
                ),
                target=targets.Px4Target(module_name="pruning_module"),
                output_dir=px4_dir,
                context=compiler_context,
            )
        assert (
            any(
                issubclass(item.category, RuntimeWarning)
                and "prun" in str(item.message).lower()
                for item in captured
            )
            is prune_unused
        )
        px4_info = json.loads(
            (
                px4_dir
                / "src"
                / "modules"
                / "pruning_module"
                / "metadata"
                / "model_info.json"
            ).read_text()
        )
        assert px4_project.target == "px4_module"
        assert px4_info["prune_unused"] is prune_unused
