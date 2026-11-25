"""Compare control and diagnostic kernels with and without effect declarations."""

import ast
import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from fly_ruler_core import (
    CompileOptions,
    OperationContext,
    artifacts,
    compiler,
    runtime,
    targets,
)
from fly_ruler_core import api as fr
from fly_ruler_core._core import PySystemIr
from fly_ruler_core.artifacts import ArtifactFile

_DAMPING = 0.2
_STEP = 0.25
_LIMIT = 0.8


@fr.block
def AngularControlLaw() -> None:
    gain = fr.input("gain", (2, 2))
    demand = fr.input("demand", (2,))
    measured = fr.input("measured", (2,))
    position = fr.input("position", (2,))

    residual = demand - measured
    transpose = fr.math.transpose(gain)
    projected = transpose @ residual
    # The bounded correction does not depend on the diagnostic solve.
    command = fr.math.clip(position + _STEP * projected, -_LIMIT, _LIMIT)
    fr.output("u", command)

    increment = fr.math.solve(
        transpose @ gain + _DAMPING**2 * fr.math.eye(2), projected
    )
    fr.effect("E1", position + increment, group="solve")
    fr.effect("E2", gain @ (command - position) - residual, group="residual")


@fr.system
def ControlSystem() -> None:
    gain = fr.input("gain", (2, 2))
    demand = fr.input("demand", (2,))
    measured = fr.input("measured", (2,))
    position = fr.input("position", (2,))
    law = AngularControlLaw("law")
    gain >> law.gain
    demand >> law.demand
    measured >> law.measured
    position >> law.position
    fr.export(u=law.u)
    fr.effect("requested", demand)


def test_excluding_effects_removes_diagnostic_computation_not_control(
    tmp_path: Path,
) -> None:
    context = OperationContext(store=tmp_path / "cache")
    baseline_commands: list[np.ndarray] = []
    for selection, keep_solve, keep_residual, keep_requested in (
        (True, True, True, True),
        (False, False, False, False),
        (frozenset({"residual"}), False, True, False),
        (frozenset({"default"}), False, False, True),
    ):
        with fr.build_options(fr.BuildOptions(include_effects=selection)):
            declaration = ControlSystem.build("Control")
        program = compiler.prepare(declaration, context=context)
        target = compiler.compile(
            program,
            target=targets.numpy,
            options=CompileOptions(prune_unused=False),
            context=context,
        )
        if selection is not True:
            path = artifacts.save(target, output_dir=tmp_path / program.program_key)
            assert artifacts.read_program(path).effect_catalog == program.effect_catalog
            target = artifacts.read_target(path)

        assert program.effect_catalog == {
            "Root.law::E1": "solve",
            "Root.law::E2": "residual",
            "Root::requested": "default",
        }
        assert program.effect_groups == ("default", "residual", "solve")
        expected_paths = {
            path
            for path, keep in (
                ("Root.law::E1", keep_solve),
                ("Root.law::E2", keep_residual),
                ("Root::requested", keep_requested),
            )
            if keep
        }
        model = runtime.bind(target)
        source = target.artifact.file(ArtifactFile.BACKEND_SOURCE).read_text(
            encoding="utf-8"
        )
        functions = {
            function.name: function
            for function in ast.parse(source).body
            if isinstance(function, ast.FunctionDef)
        }
        control_kernel = functions["_block_Root_law__phase2"]
        assert any(
            isinstance(node, ast.Name) and node.id == control_kernel.name
            for node in ast.walk(functions["continuous_fn"])
        )
        # The shared projection and residual remain. E1 adds one product and
        # a solve; E2 adds the other product and two subtractions.
        nodes = list(ast.walk(control_kernel))
        assert sum(isinstance(node, ast.MatMult) for node in nodes) == (
            1 + keep_solve + keep_residual
        )
        assert sum(isinstance(node, ast.Sub) for node in nodes) == (
            1 + 2 * keep_residual
        )
        assert sum(
            isinstance(node, ast.Call) and ast.unparse(node.func) == "np.linalg.solve"
            for node in nodes
        ) == int(keep_solve)
        assert any(
            isinstance(node, ast.Call) and ast.unparse(node.func) == "np.clip"
            for node in nodes
        )

        for case, (gain, demand, measured, position) in enumerate(
            (
                ([[1.2, -0.4], [0.5, 1.6]], [0.7, 0.3], [0.2, 0.1], [-0.2, 0.1]),
                ([[0.9, 0.7], [-0.4, 1.2]], [3.0, -5.0], [0.2, 0.1], [0.5, -0.4]),
                ([[1.5, 0.2], [0.3, 0.04]], [-0.4, 2.2], [0.6, 0.1], [-0.7, 0.3]),
            )
        ):
            gain, demand, measured, position = map(
                np.asarray, (gain, demand, measured, position)
            )
            residual = demand - measured
            projected = gain.T @ residual
            command = np.clip(position + _STEP * projected, -_LIMIT, _LIMIT)
            result = model.continuous_fn(
                0.0,
                model.x.build(),
                model.xd.build(),
                model.u.build(
                    {
                        "Root::gain": gain,
                        "Root::demand": demand,
                        "Root::measured": measured,
                        "Root::position": position,
                    }
                ),
                model.p.default(),
            )
            np.testing.assert_allclose(result.y, command)
            effects = model.effects.read(result.effects, by="path")
            assert effects.keys() == expected_paths
            assert result.effects.shape == (2 * len(expected_paths),)
            if selection is True:
                baseline_commands.append(model.to_numpy(result.y))
            else:
                np.testing.assert_array_equal(result.y, baseline_commands[case])
            if keep_solve:
                np.testing.assert_allclose(
                    effects["Root.law::E1"],
                    position
                    + np.linalg.solve(
                        gain.T @ gain + _DAMPING**2 * np.eye(2), projected
                    ),
                )
            if keep_residual:
                np.testing.assert_allclose(
                    effects["Root.law::E2"], gain @ (command - position) - residual
                )
            if keep_requested:
                np.testing.assert_allclose(effects["Root::requested"], demand)


@fr.block
def MixedPlant() -> None:
    u = fr.input("u", 1)
    x = fr.state("x", 1, default=[1.0])
    xd = fr.dstate("history", 1, default=[2.0])
    fr.dynamics({x: xd + u})
    fr.next_step({xd: x}, sample_at="start")
    fr.output("y", x + xd)
    fr.effect("probe", x + xd, group="telemetry")


@fr.system
def MixedBranch() -> None:
    u = fr.input("u", 1)
    plant = MixedPlant("plant")
    u >> plant.u
    fr.export(y=plant.y)
    fr.effect("probe", plant.y, group="telemetry")


@fr.system
def MixedSystem(debug_group: str = "debug") -> None:
    u = fr.input("u", 1)
    branch = MixedBranch("branch")
    u >> branch.u
    fr.export(y=branch.y)
    fr.effect("probe", u, group=debug_group)


def test_group_scope_catalog_cache_and_mixed_step(tmp_path: Path) -> None:
    context = OperationContext(store=tmp_path / "cache")
    full = compiler.prepare(MixedSystem.build("Root"), context=context)
    with fr.build_options(fr.BuildOptions(include_effects=frozenset({"telemetry"}))):
        selected = compiler.prepare(MixedSystem.build("Root"), context=context)
        renamed = compiler.prepare(MixedSystem.build("Root", "other"), context=context)
        cached = compiler.prepare(MixedSystem.build("Root"), context=context)

    assert selected.layout == renamed.layout
    assert selected.program_key != renamed.program_key
    assert cached.program_key == selected.program_key
    assert (
        selected.effect_catalog
        == cached.effect_catalog
        == {
            "Root.branch.plant::probe": "telemetry",
            "Root.branch::probe": "telemetry",
            "Root::probe": "debug",
        }
    )
    assert renamed.effect_groups == ("other", "telemetry")
    assert selected.effect_groups == ("debug", "telemetry")

    before = runtime.bind(compiler.compile(full, target=targets.numpy, context=context))
    after = runtime.bind(
        compiler.compile(selected, target=targets.numpy, context=context)
    )
    x, xd = before.x.build(), before.xd.build()
    p = before.p.default()
    for k in range(4):
        u = before.u.build({"Root::u": [float(k)]})
        t = k * full.settings.dt
        a = before.discrete_fn(t, x, xd, u, p)
        b = after.discrete_fn(t, x, xd, u, p)
        np.testing.assert_array_equal(a.x_next, b.x_next)
        np.testing.assert_array_equal(a.xd_next, b.xd_next)
        np.testing.assert_array_equal(a.y, b.y)
        expected = before.effects.read(a.effects, by="path")
        retained = after.effects.read(b.effects, by="path")
        assert set(retained) == {"Root.branch.plant::probe", "Root.branch::probe"}
        for path, value in retained.items():
            np.testing.assert_array_equal(value, expected[path])
        x, xd = a.x_next, a.xd_next


def test_empty_group_selection(tmp_path: Path) -> None:
    with fr.build_options(fr.BuildOptions(include_effects=frozenset())):
        source = MixedSystem.build("Root")
    program = compiler.prepare(source, context=OperationContext(store=tmp_path))
    assert program.effect_groups == ("debug", "telemetry")
    assert program.layout.spaces["effects"].total_size == 0

    @fr.system
    def NoDiagnostics() -> None:
        u = fr.input("u", 1)
        fr.export(y=u)

    empty = compiler.prepare(
        NoDiagnostics.build("Root"), context=OperationContext(store=tmp_path)
    )
    assert empty.effect_catalog == {}
    assert empty.effect_groups == ()


def test_unknown_effect_group_reports_available_groups() -> None:
    with (
        fr.build_options(fr.BuildOptions(include_effects=frozenset({"Telemetry"}))),
        pytest.raises(
            ValueError, match="unknown effect groups: .*Telemetry.*available.*telemetry"
        ),
    ):
        MixedSystem.build("Root")


@pytest.mark.parametrize("group", ["", "leading space", "bad.*", "bad..group", "1bad"])
def test_invalid_group_even_when_effect_is_disabled(group: str) -> None:
    with pytest.raises(ValueError, match="invalid effect group"):
        fr.BuildOptions(include_effects=frozenset({group}))
    with (
        fr.build_options(fr.BuildOptions(include_effects=False)),
        pytest.raises(ValueError, match="invalid effect group"),
    ):
        MixedSystem.build("Root", group)


@pytest.mark.parametrize(
    "selection", [True, False, frozenset({"keep"}), frozenset({"omit"})]
)
def test_duplicate_path_across_groups(selection: bool | frozenset[str]) -> None:
    @fr.system
    def Duplicate() -> None:
        u = fr.input("u", 1)
        fr.effect("same", u, group="omit")
        fr.effect("same", u, group="keep")

    with (
        fr.build_options(fr.BuildOptions(include_effects=selection)),
        pytest.raises(ValueError, match="Root::same.*already declared"),
    ):
        Duplicate.build("Root")


def test_restore_artifact_without_effect_catalog(tmp_path: Path) -> None:
    source = ControlSystem.build("Root")
    legacy_ir = json.loads(source.ir.to_json())
    del legacy_ir["effect_catalog"]
    source = replace(source, ir=PySystemIr.from_json(json.dumps(legacy_ir)))
    context = OperationContext(store=tmp_path / "cache")
    program = compiler.prepare(source, context=context)
    path = artifacts.save(program, output_dir=tmp_path / "legacy")
    restored = artifacts.read_program(path)
    assert restored.effect_catalog is None
    assert restored.effect_groups is None
    infos = restored.layout.spaces["effects"].infos
    assert {info.path for info in infos} == {
        "Root.law::E1",
        "Root.law::E2",
        "Root::requested",
    }
