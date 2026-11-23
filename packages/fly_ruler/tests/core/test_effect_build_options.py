"""Compare control and diagnostic kernels with and without effect declarations."""

import ast
from pathlib import Path

import numpy as np
from fly_ruler_core import (
    CompileOptions,
    OperationContext,
    artifacts,
    compiler,
    runtime,
    targets,
)
from fly_ruler_core import api as fr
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
    fr.effect("E1", position + increment)
    fr.effect("E2", gain @ (command - position) - residual)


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
    enabled = ControlSystem.build("Control")
    with fr.build_options(fr.BuildOptions(include_effects=False)):
        disabled = ControlSystem.build("Control")

    context = OperationContext(store=tmp_path / "cache")
    baseline_commands: list[np.ndarray] = []
    for declaration, include_effects in ((enabled, True), (disabled, False)):
        target = compiler.compile(
            compiler.prepare(declaration, context=context),
            target=targets.numpy,
            options=CompileOptions(prune_unused=False),
            context=context,
        )
        if not include_effects:
            path = artifacts.save(target, output_dir=tmp_path / "target")
            target = artifacts.read_target(path)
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
            3 if include_effects else 1
        )
        assert sum(isinstance(node, ast.Sub) for node in nodes) == (
            3 if include_effects else 1
        )
        assert sum(
            isinstance(node, ast.Call) and ast.unparse(node.func) == "np.linalg.solve"
            for node in nodes
        ) == int(include_effects)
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
            if include_effects:
                baseline_commands.append(model.to_numpy(result.y))
                assert set(effects) == {
                    "Root.law::E1",
                    "Root.law::E2",
                    "Root::requested",
                }
                np.testing.assert_allclose(
                    effects["Root.law::E1"],
                    position
                    + np.linalg.solve(
                        gain.T @ gain + _DAMPING**2 * np.eye(2), projected
                    ),
                )
                np.testing.assert_allclose(
                    effects["Root.law::E2"], gain @ (command - position) - residual
                )
                np.testing.assert_allclose(effects["Root::requested"], demand)
            else:
                np.testing.assert_array_equal(result.y, baseline_commands[case])
                assert not model.effects.infos
                assert result.effects.shape == (0,)
                assert effects == {}
