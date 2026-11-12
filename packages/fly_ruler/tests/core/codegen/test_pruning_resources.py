"""资源与系统 Jacobian 查询遵循活根闭包裁切。"""

from __future__ import annotations

from typing import Literal

import fly_ruler_core as core
import numpy as np
import pytest
from fly_ruler_core import api as fr
from fly_ruler_core import runtime, targets
from fly_ruler_core.artifacts import ArtifactFile
from fly_ruler_core.codegen import BackendCapabilityError
from fly_ruler_core.model.declaration import ModelDeclaration
from fly_ruler_core.targets import _BuiltinTarget


@fr.block
def ResourcePlant() -> None:
    command = fr.input("command", (1,))
    live_table = fr.resource.interpolator(
        "live_table", [np.array([0.0, 1.0])], np.array([0.0, 2.0])
    )
    dead_table = fr.resource.interpolator(
        "dead_table", [np.array([0.0, 1.0])], np.array([5.0, 8.0])
    )
    fr.output("response", live_table(command))
    fr.output("unexported", dead_table(command))


@fr.system
def ResourceSystem() -> None:
    command = fr.input("command", (1,))
    plant = ResourcePlant("plant")
    command >> plant.command
    fr.export(response=plant.response)


@fr.system
def JacobianResourceSystem() -> None:
    command = fr.input("command", (1,))
    plant = ResourcePlant("plant")
    command >> plant.command
    sensitivity = fr.jacobian(
        output=plant.unexported,
        wrt=plant.command,
        name="unexported_sensitivity",
    )
    fr.export(sensitivity=sensitivity)


@fr.block
def QuadraticPlant() -> None:
    command = fr.input("command", (1,))
    fr.output("response", command * command)


@fr.block
def ConstrainedState() -> None:
    sensitivity = fr.input("sensitivity", (1, 1))
    state = fr.state("state", (1,))
    fr.dynamics({state: state * 0.0})
    fr.constrain({state: fr.math.flatten(sensitivity)[0]})


@fr.system
def ConstraintJacobianSystem() -> None:
    command = fr.input("command", (1,))
    plant = QuadraticPlant("plant")
    constrained = ConstrainedState("constrained")
    command >> plant.command
    derivative = fr.jacobian(
        output=plant.response, wrt=plant.command, name="constraint_sensitivity"
    )
    derivative >> constrained.sensitivity
    fr.export(response=plant.response)


def _source(builder: ModelDeclaration, *, prune_unused: bool) -> str:
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(builder),
            target=targets.numpy,
            options=core.CompileOptions(prune_unused=prune_unused),
        )
    )
    return model.artifact.file(ArtifactFile.BACKEND_SOURCE).read_text(encoding="utf-8")


def test_pruning_removes_unreferenced_resource_initializer() -> None:
    builder = ResourceSystem.build("Root")
    pruned = _source(builder, prune_unused=True)
    full = _source(builder, prune_unused=False)

    assert "Root.plant::live_table" in pruned
    assert "Root.plant::dead_table" not in pruned
    assert "Root.plant::dead_table" in full


def test_live_jacobian_keeps_resource_from_unexported_source_output() -> None:
    import pytest

    pytest.importorskip("jax")
    builder = JacobianResourceSystem.build("Root")
    jax_target: _BuiltinTarget[Literal["jax"]] = targets.jax
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(builder),
            target=jax_target,
            options=core.CompileOptions(prune_unused=True),
        )
    )
    source = model.artifact.file(ArtifactFile.BACKEND_SOURCE).read_text(
        encoding="utf-8"
    )

    assert "Root.plant::dead_table" in source
    assert "unexported_sensitivity" in source
    assert "Root.plant::live_table" not in source
    continuous = model.continuous_fn(
        0.0,
        model.x.build(),
        model.xd.build(),
        model.u.build({"Root::command": [0.5]}),
        model.p.build(),
    )
    continuous_values = model.y.read(continuous.y, by="path")
    np.testing.assert_allclose(
        model.to_numpy(continuous_values["Root::sensitivity"]), [[3.0]]
    )
    discrete = model.discrete_fn(
        0.0,
        model.x.build(),
        model.xd.build(),
        model.u.build({"Root::command": [0.5]}),
        model.p.build(),
    )
    discrete_values = model.y.read(discrete.y, by="path")
    np.testing.assert_allclose(
        model.to_numpy(discrete_values["Root::sensitivity"]), [[3.0]]
    )


def test_casadi_jacobian_used_only_by_constraint_generates_constraint_kernel() -> None:
    builder = ConstraintJacobianSystem.build("Root")
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(builder),
            target=targets.casadi,
            options=core.CompileOptions(prune_unused=True),
        )
    )
    raw_plan = model.program.plan
    assert "Root.constraint_sensitivity" not in {
        block.block_path for block in raw_plan.continuous_slice.blocks
    }
    assert "Root.constraint_sensitivity" in {
        block.block_path for block in raw_plan.constraint_slice.blocks
    }
    source = model.artifact.file(ArtifactFile.BACKEND_SOURCE).read_text(
        encoding="utf-8"
    )
    assert "_block_Root_constraint_sensitivity_constraint__phase2" in source
    assert "_block_Root_constraint_sensitivity__phase2" not in source

    constrained = model.constrain_fn(
        0.0,
        model.x.build({"Root.constrained::state": [1.0]}),
        model.xd.build(),
        model.u.build({"Root::command": [3.0]}),
        model.p.build(),
    )
    state = model.x.read(constrained, by="path")["Root.constrained::state"]
    np.testing.assert_allclose(model.to_numpy(state).reshape(-1), [6.0])


def test_jax_jacobian_used_only_by_constraint_executes() -> None:
    pytest.importorskip("jax")
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(ConstraintJacobianSystem.build("Root")),
            target=targets.jax,
            options=core.CompileOptions(prune_unused=True),
        )
    )
    raw_plan = model.program.plan
    assert "Root.constraint_sensitivity" not in {
        block.block_path for block in raw_plan.continuous_slice.blocks
    }
    assert "Root.constraint_sensitivity" in {
        block.block_path for block in raw_plan.constraint_slice.blocks
    }
    constrained = model.constrain_fn(
        0.0,
        model.x.build({"Root.constrained::state": [1.0]}),
        model.xd.build(),
        model.u.build({"Root::command": [3.0]}),
        model.p.build(),
    )
    state = model.x.read(constrained, by="path")["Root.constrained::state"]
    np.testing.assert_allclose(model.to_numpy(state).reshape(-1), [6.0])


def test_numpy_rejects_jacobian_used_only_by_constraint() -> None:
    with pytest.raises(BackendCapabilityError, match="system-level Jacobians"):
        runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(ConstraintJacobianSystem.build("Root")),
                target=targets.numpy,
                options=core.CompileOptions(prune_unused=True),
            )
        )
