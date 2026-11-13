"""依赖裁切保持公开状态/effects ABI，并仅移除未达执行根的计算。"""

from __future__ import annotations

import warnings
from typing import Literal, cast

import fly_ruler_core as core
import numpy as np
import pytest
from fly_ruler_core import api as fr
from fly_ruler_core import runtime, targets
from fly_ruler_core.artifacts import ArtifactFile
from fly_ruler_core.codegen import BackendCapabilityError
from fly_ruler_core.model.declaration import ModelDeclaration
from fly_ruler_core.runtime.instance import CasadiModel, RuntimeInstance
from fly_ruler_core.targets import _BuiltinTarget

type BuiltinTarget = (
    _BuiltinTarget[Literal["numpy"]]
    | _BuiltinTarget[Literal["casadi"]]
    | _BuiltinTarget[Literal["jax"]]
)
type RuntimeModel = (
    RuntimeInstance[runtime.NumpyArray]
    | CasadiModel
    | RuntimeInstance[runtime.JaxArray]
)


@fr.block
def RootedPlant() -> None:
    """有状态根输出、更新、约束、effects 和一个未导出的昂贵支路。"""
    command = fr.input("command", (1,))
    probe = fr.input("probe", (2,))
    position = fr.state("position", (1,))
    hidden = fr.state("hidden", (1,))
    ticks = fr.dstate("ticks", (1,))

    fr.dynamics({position: -position + command, hidden: hidden * 0.0 + 2.0})
    fr.constrain({position: fr.math.clip(position, -2.0, 2.0)})
    fr.next_step({ticks: ticks + 1.0})
    fr.effect("hidden_probe", hidden + command)
    fr.output("response", position)

    # 该输出没有被系统导出；较长的算子链用来让裁切带来的源码差异可观察。
    branch = probe
    for _ in range(8):
        branch = fr.math.exp(fr.math.sin(branch))
    fr.output("dead_branch", fr.math.sum(branch))


@fr.system
def RootedSystem() -> None:
    command = fr.input("command", (1,))
    probe = fr.input("probe", (2,))
    plant = RootedPlant("plant")
    command >> plant.command
    probe >> plant.probe
    fr.export(response=plant.response)


@fr.block
def ArgmaxPlant() -> None:
    value = fr.input("value", (3,))
    fr.output("response", value[0])
    # CasADi SX 不支持 NumPy argmax 语义；仅当此输出成为依赖根时才应报错。
    fr.output("unsupported_dead", fr.math.argmax(value))


@fr.system
def DeadUnsupportedSystem() -> None:
    value = fr.input("value", (3,))
    plant = ArgmaxPlant("plant")
    value >> plant.value
    fr.export(response=plant.response)


@fr.system
def LiveUnsupportedSystem() -> None:
    value = fr.input("value", (3,))
    plant = ArgmaxPlant("plant")
    value >> plant.value
    fr.export(response=plant.unsupported_dead)


@fr.block
def InvalidDeadBranch() -> None:
    state = fr.state("state", (1,))
    wrong_shape = fr.input("wrong_shape", (2,))
    fr.dynamics({state: wrong_shape})
    fr.output("unused", state)


@fr.system
def InvalidStructureSystem() -> None:
    InvalidDeadBranch("invalid")


def _compile_with_pruning(
    builder: ModelDeclaration, target: BuiltinTarget, prune_unused: bool
) -> RuntimeModel:
    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(dt=0.1),
        core.CompileOptions(prune_unused=prune_unused),
        core.OperationContext(),
    )
    with warnings.catch_warnings(record=True) as captured:
        warnings.simplefilter("always")
        model = cast(
            RuntimeModel,
            runtime.bind(
                core.compiler.compile(
                    core.compiler.prepare(
                        builder, settings=compiler_settings, context=compiler_context
                    ),
                    target=target,
                    options=compiler_options,
                    context=compiler_context,
                )
            ),
        )
    should_warn = prune_unused and any(
        entry.retained < entry.total for entry in model.optimization.entries
    )
    pruning_warnings = [
        warning
        for warning in captured
        if issubclass(warning.category, RuntimeWarning)
        and "prun" in str(warning.message).lower()
    ]
    assert bool(pruning_warnings) is should_warn
    return model


@pytest.mark.parametrize(
    "target",
    (targets.numpy, targets.casadi, targets.jax),
    ids=("numpy", "casadi", "jax"),
)
def test_pruning_keeps_state_update_constraint_effect_and_output_roots(
    target: BuiltinTarget,
) -> None:
    source = cast(ModelDeclaration, RootedSystem.build("Root"))
    full = _compile_with_pruning(source, target, prune_unused=False)
    pruned = _compile_with_pruning(source, target, prune_unused=True)

    assert pruned.optimization.enabled
    assert any(
        item.path.endswith("::dead_branch")
        for item in pruned.optimization.removed_branches
    )
    assert not full.optimization.enabled
    assert not full.optimization.removed_branches
    assert (
        full.x.keys
        == pruned.x.keys
        == [
            "Root.plant::hidden",
            "Root.plant::position",
        ]
    )
    assert full.xdot.keys == pruned.xdot.keys == full.x.keys
    assert full.xd.keys == pruned.xd.keys == ["Root.plant::ticks"]
    assert full.effects.keys == pruned.effects.keys == ["Root.plant::hidden_probe"]
    assert full.y.keys == pruned.y.keys == ["Root::response"]
    assert full.u.keys == ["Root::command", "Root::probe"]
    assert full.optimization.entries
    assert all(
        entry.retained == entry.total
        for entry in full.optimization.entries
        if entry.entry != "observe"
    )
    assert "dead_branch" in full.artifact.file(ArtifactFile.BACKEND_SOURCE).read_text(
        encoding="utf-8"
    )

    def run(model: RuntimeModel) -> tuple[np.ndarray, ...]:
        x = model.x.build({"Root.plant::position": [1.0], "Root.plant::hidden": [-0.5]})
        xd = model.xd.build({"Root.plant::ticks": [2.0]})
        u = model.u.build({"Root::command": [0.25]})
        p = model.p.default()
        initial = model.continuous_fn(0.0, x, xd, u, p)
        constrained = model.constrain_fn(0.0, x, xd, u, p)
        values: list[np.ndarray] = [
            model.to_numpy(initial.xdot),
            model.to_numpy(initial.xd_next),
            model.to_numpy(initial.y),
            model.to_numpy(initial.effects),
            model.to_numpy(constrained),
        ]
        for step_index in range(10):
            result = model.discrete_fn(step_index * 0.1, x, xd, u, p)
            x, xd = result.x_next, result.xd_next
            values.extend(
                (
                    model.to_numpy(x),
                    model.to_numpy(xd),
                    model.to_numpy(result.y),
                    model.to_numpy(result.effects),
                )
            )
        return tuple(values)

    for full_value, pruned_value in zip(run(full), run(pruned), strict=True):
        np.testing.assert_allclose(pruned_value, full_value, rtol=1.0e-6, atol=1.0e-7)

    backend_source = pruned.artifact.file(ArtifactFile.BACKEND_SOURCE).read_text(
        encoding="utf-8"
    )
    assert "dead_branch" not in backend_source
    # Function scaffolding and policy diagnostics are not arithmetic work.
    assert sum(e.retained for e in pruned.optimization.entries) < sum(
        e.retained for e in full.optimization.entries
    )
    assert pruned.optimization.removed_branches
    assert all(entry.retained <= entry.total for entry in pruned.optimization.entries)


def test_dead_backend_unsupported_branch_is_skipped_but_live_branch_errors() -> None:
    # The entire IR is checked before capability pruning; an invalid disconnected
    # component remains a structural compiler error while pruning is enabled.
    with pytest.raises(ValueError, match="Dynamics.*tangent"):
        runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(
                    cast(ModelDeclaration, InvalidStructureSystem.build("Root"))
                ),
                target=targets.casadi,
                options=core.CompileOptions(prune_unused=True),
            )
        )

    pruned = _compile_with_pruning(
        cast(ModelDeclaration, DeadUnsupportedSystem.build("Root")),
        targets.casadi,
        prune_unused=True,
    )
    assert any(
        item.path.endswith("::unsupported_dead")
        for item in pruned.optimization.removed_branches
    )

    with pytest.raises(BackendCapabilityError) as full_captured:
        runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(
                    cast(ModelDeclaration, DeadUnsupportedSystem.build("Root"))
                ),
                target=targets.casadi,
                options=core.CompileOptions(prune_unused=False),
            )
        )
    assert full_captured.value.operation == "argmax"

    with pytest.raises(BackendCapabilityError) as captured:
        runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(
                    cast(ModelDeclaration, LiveUnsupportedSystem.build("Root"))
                ),
                target=targets.casadi,
                options=core.CompileOptions(prune_unused=True),
            )
        )
    assert captured.value.operation == "argmax"
    assert captured.value.path == "Root.plant::unsupported_dead"


def test_unused_jacobian_is_pruned_but_live_jacobian_remains_a_root() -> None:
    @fr.block
    def Quadratic() -> None:
        command = fr.input("command", (1,))
        fr.output("response", command * command)

    @fr.system
    def UnusedQuery() -> None:
        command = fr.input("command", (1,))
        plant = Quadratic("plant")
        command >> plant.command
        fr.jacobian(output=plant.response, wrt=plant.command, name="unused_query")
        fr.export(response=plant.response)

    @fr.system
    def UsedQuery() -> None:
        command = fr.input("command", (1,))
        plant = Quadratic("plant")
        command >> plant.command
        derivative = fr.jacobian(
            output=plant.response, wrt=plant.command, name="used_query"
        )
        fr.export(response=plant.response, derivative=derivative)

    unused = _compile_with_pruning(
        cast(ModelDeclaration, UnusedQuery.build("Root")),
        targets.casadi,
        prune_unused=True,
    )
    assert len(unused.program.plan.jacobian_plans) == 1
    assert any(
        "unused_query" in item.path for item in unused.optimization.removed_branches
    )
    assert "_block_Root_unused_query" not in unused.artifact.file(
        ArtifactFile.BACKEND_SOURCE
    ).read_text(encoding="utf-8")
    unused_full = _compile_with_pruning(
        cast(ModelDeclaration, UnusedQuery.build("Root")),
        targets.casadi,
        prune_unused=False,
    )
    assert unused_full.optimization.entries
    assert all(
        entry.retained == entry.total
        for entry in unused_full.optimization.entries
        if entry.entry != "observe"
    )
    assert "_block_Root_unused_query" in unused_full.artifact.file(
        ArtifactFile.BACKEND_SOURCE
    ).read_text(encoding="utf-8")
    used = _compile_with_pruning(
        cast(ModelDeclaration, UsedQuery.build("Root")),
        targets.casadi,
        prune_unused=True,
    )
    assert len(used.program.plan.jacobian_plans) == 1
    assert "Root::derivative" in used.y.keys
    values = used.y.read(
        used.continuous_fn(
            0.0,
            used.x.build(),
            used.xd.build(),
            used.u.build({"Root::command": [3.0]}),
            used.p.default(),
        ).y,
        by="path",
    )
    np.testing.assert_allclose(used.to_numpy(values["Root::derivative"]), [[6.0]])
