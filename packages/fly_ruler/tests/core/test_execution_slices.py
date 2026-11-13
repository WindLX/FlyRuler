"""Regression tests for dependency-sliced generated execution kernels."""

from __future__ import annotations

from typing import cast

import fly_ruler_core as core
import numpy as np
from fly_ruler_core import api as fr
from fly_ruler_core import runtime, targets
from fly_ruler_core.artifacts import ArtifactFile
from fly_ruler_core.model.declaration import ModelDeclaration


@fr.block
def DynamicPlant() -> None:
    command = fr.input("command", (1,))
    state = fr.state("state", (1,))
    fr.output("state_out", state)
    fr.dynamics({state: command})


@fr.block
def PureObservation() -> None:
    state = fr.input("state", (1,))
    telemetry = fr.math.sin(state) + state * state
    fr.output("telemetry", telemetry)
    fr.effect("audit", telemetry)


@fr.system
def SlicedSystem() -> None:
    command = fr.input("command", (1,))
    plant = DynamicPlant("plant")
    observer = PureObservation("observer")
    command >> plant.command
    plant.state_out >> observer.state
    fr.export(telemetry=observer.telemetry)


def test_rust_plan_slices_observation_from_rk_dynamics() -> None:
    builder = cast(ModelDeclaration, SlicedSystem.build("Root"))
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                builder, settings=core.ModelSettings(integrator="rk4", dt=0.1)
            ),
            target=targets.jax,
        )
    )

    dynamics = {
        block.block_path: block for block in model.program.plan.dynamics_slice.blocks
    }
    observation = {
        block.block_path: block for block in model.program.plan.observation_slice.blocks
    }
    assert set(dynamics) == {"Root.plant"}
    assert dynamics["Root.plant"].dynamics == ["state"]
    assert dynamics["Root.plant"].state_outputs == []
    assert observation["Root.plant"].state_outputs == ["state_out"]
    assert observation["Root.observer"].input_outputs == ["telemetry"]
    assert observation["Root.observer"].effects == ["audit"]

    source = model.artifact.file(ArtifactFile.BACKEND_SOURCE).read_text(
        encoding="utf-8"
    )
    dynamics_source = source.split("def _dynamics_fn", 1)[1].split(
        "def _finalize_fn", 1
    )[0]
    assert "Root_observer" not in dynamics_source
    assert "effects_bus" not in dynamics_source
    assert "y_parts" not in dynamics_source

    x_next, xd_next, y, effects = model.discrete_fn(
        0.0,
        model.x.build({"Root.plant::state": [2.0]}),
        model.xd.build(),
        model.u.build({"Root::command": [3.0]}),
        model.p.build(),
    )
    np.testing.assert_allclose(x_next, [2.3])
    assert xd_next.size == 0
    np.testing.assert_allclose(y, [np.sin(2.3) + 2.3**2])
    np.testing.assert_allclose(effects, [np.sin(2.3) + 2.3**2])
