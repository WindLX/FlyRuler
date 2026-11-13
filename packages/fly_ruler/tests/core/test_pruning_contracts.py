"""where 分支与自定义 Python backend 的依赖裁切契约。"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

import fly_ruler_core as core
import numpy as np
import pytest
from fly_ruler_core import api as fr
from fly_ruler_core import runtime, targets
from fly_ruler_core.artifacts import ArtifactFile

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from examples.core.extensions import NumpyGeneratorAdapter, numpy_adapter_backend


@fr.block
def SharedSignal() -> None:
    command = fr.input("command", (1,))
    fr.output("shared_value", fr.math.sin(command))


@fr.block
def FirstProducer() -> None:
    shared = fr.input("shared", (1,))
    fr.output("produced", 2.0 * shared + 1.0)


@fr.block
def SecondProducer() -> None:
    shared = fr.input("shared", (1,))
    fr.output("produced", -3.0 * shared - 2.0)


@fr.system
def WhereSystem() -> None:
    command = fr.input("command", (1,))
    choose_first = fr.input("choose_first", (1,))
    shared = SharedSignal("shared")
    first = FirstProducer("first")
    second = SecondProducer("second")
    command >> shared.command
    shared.shared_value >> first.shared
    shared.shared_value >> second.shared
    fr.export(
        selected=fr.math.where(choose_first > 0.0, first.produced, second.produced)
    )


@fr.block
def AdapterPlant() -> None:
    command = fr.input("command", (1,))
    probe = fr.input("probe", (2,))
    state = fr.state("state", (1,))
    fr.dynamics({state: command - state})
    fr.output("response", state + command)
    diagnostic = fr.math.exp(fr.math.sin(probe))
    fr.output("unused_diagnostic", fr.math.sum(diagnostic))


@fr.system
def AdapterSystem() -> None:
    command = fr.input("command", (1,))
    probe = fr.input("probe", (2,))
    plant = AdapterPlant("plant")
    command >> plant.command
    probe >> plant.probe
    fr.export(response=plant.response)


def _where_value(
    model: runtime.RuntimeInstance[runtime.NumpyArray], selector: float
) -> float:
    inputs = model.u.build({"Root::command": [0.5], "Root::choose_first": [selector]})
    result = model.continuous_fn(
        0.0, model.x.build(), model.xd.build(), inputs, model.p.default()
    )
    return float(model.y.read(result.y, by="path")["Root::selected"][0])


def test_where_retains_both_producers_and_shared_upstream_for_both_inputs() -> None:
    with pytest.warns(RuntimeWarning, match="0 unused branches"):
        model = runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(WhereSystem.build("Root")),
                options=core.CompileOptions(prune_unused=True),
            )
        )

    source = model.artifact.file(ArtifactFile.BACKEND_SOURCE).read_text(
        encoding="utf-8"
    )
    assert "def _block_Root_shared__phase2" in source
    assert "def _block_Root_first__phase2" in source
    assert "def _block_Root_second__phase2" in source
    assert not any(
        path.endswith("::shared_value") or path.endswith("::produced")
        for path in (branch.path for branch in model.optimization.removed_branches)
    )
    shared = np.sin(0.5)
    assert _where_value(model, 1.0) == pytest.approx(2.0 * shared + 1.0)
    assert _where_value(model, -1.0) == pytest.approx(-3.0 * shared - 2.0)


@pytest.mark.parametrize("prune_unused", [False, True])
def test_custom_numpy_target_compiles_saves_and_restores_pruning_contract(
    tmp_path: Path, prune_unused: bool
) -> None:
    backend = numpy_adapter_backend()
    assert isinstance(backend.create_codegen(), NumpyGeneratorAdapter)
    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(dt=0.1),
        core.CompileOptions(prune_unused=prune_unused),
        core.OperationContext(store=tmp_path / "cache", cache="reuse"),
    )
    if prune_unused:
        with pytest.warns(RuntimeWarning, match="prun"):
            model = runtime.bind(
                core.compiler.compile(
                    core.compiler.prepare(
                        AdapterSystem.build("Root"),
                        settings=compiler_settings,
                        context=compiler_context,
                    ),
                    target=targets.PythonTarget(backend),
                    options=compiler_options,
                    context=compiler_context,
                ),
                backend=backend.runtime_factory(),
            )
    else:
        model = runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(
                    AdapterSystem.build("Root"),
                    settings=compiler_settings,
                    context=compiler_context,
                ),
                target=targets.PythonTarget(backend),
                options=compiler_options,
                context=compiler_context,
            ),
            backend=backend.runtime_factory(),
        )

    assert model.backend.name == "numpy-adapter"
    assert model.artifact is not None
    assert model.target_program.description.prune_unused is prune_unused
    assert model.optimization.enabled is prune_unused
    source = model.artifact.file(ArtifactFile.BACKEND_SOURCE).read_text(
        encoding="utf-8"
    )
    assert ("unused_diagnostic" in source) is (not prune_unused)
    if prune_unused:
        assert model.optimization.removed_branches
    else:
        assert model.optimization.removed_branches == ()
        assert all(
            entry.retained == entry.total
            for entry in model.optimization.entries
            if entry.entry != "observe"
        )

    output = tmp_path / "saved"
    core.artifacts.save(model.target_program, output_dir=output)
    moved = tmp_path / "moved"
    shutil.move(output, moved)
    restored = runtime.bind(moved, backend=backend.runtime_factory())
    assert restored.target_program.description.prune_unused is prune_unused
    assert restored.optimization == model.optimization
    assert (
        "unused_diagnostic"
        in restored.artifact.file(ArtifactFile.BACKEND_SOURCE).read_text(
            encoding="utf-8"
        )
    ) is (not prune_unused)
    result = restored.continuous_fn(
        0.0,
        restored.x.build({"Root.plant::state": [1.0]}),
        restored.xd.build(),
        restored.u.build({"Root::command": [0.25], "Root::probe": [0.0, 0.0]}),
        restored.p.default(),
    )
    np.testing.assert_allclose(
        restored.y.read(result.y, by="path")["Root::response"], [1.25]
    )
