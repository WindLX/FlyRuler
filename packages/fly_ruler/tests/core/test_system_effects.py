"""System-level effect lowering, paths, routing, and backend execution."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Literal, cast

import fly_ruler_core as core
import numpy as np
import pytest
from fly_ruler_core import _core, runtime, targets
from fly_ruler_core import api as fr
from fly_ruler_core.artifacts import ArtifactFile
from fly_ruler_core.codegen.options import CompileOptions
from fly_ruler_core.model.declaration import ModelDeclaration
from fly_ruler_core.targets import _BuiltinTarget

type BuiltinTarget = (
    _BuiltinTarget[Literal["numpy"]]
    | _BuiltinTarget[Literal["casadi"]]
    | _BuiltinTarget[Literal["jax"]]
)


@fr.block
def _EffectSource() -> None:
    value = fr.input("value", (2,))
    doubled = 2.0 * value
    fr.output("doubled", doubled)
    fr.effects(block_sum=fr.math.sum(doubled))


@fr.system
def _EffectSubsystem() -> None:
    value = fr.input("value", (2,))
    source = _EffectSource("source")
    value >> source.value
    fr.effects(inner_norm_squared=fr.math.dot(source.doubled, source.doubled))
    fr.export(doubled=source.doubled)


@fr.system
def _SystemEffectsModel() -> None:
    value = fr.input("value", (2,))
    subsystem = cast(
        _core.PySubsystemHandle,
        _EffectSubsystem("inner"),
    )
    value >> subsystem.value
    fr.effects(
        total=fr.math.sum(subsystem.doubled + value),
        vector=subsystem.doubled - value,
        constant=3.0,
    )
    fr.export(doubled=subsystem.doubled)


@pytest.mark.parametrize(
    "backend",
    [targets.numpy, targets.casadi, targets.jax],
)
def test_system_effects_execute_with_public_system_paths(
    backend: BuiltinTarget,
) -> None:
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                cast(ModelDeclaration, _SystemEffectsModel.build("_SystemEffectsModel"))
            ),
            target=backend,
        )
    )
    assert model.n_e == 6
    assert "_N_E = 6" in model.artifact.file(ArtifactFile.BACKEND_SOURCE).read_text(
        encoding="utf-8"
    )
    x = model.x.build()
    xd = model.xd.build()
    u = model.u.build({"Root::value": [1.0, 2.0]})
    p = model.p.build()
    effects = model.continuous_fn(
        0.0,
        x,
        xd,
        u,
        p,
    )[3]
    values = model.effects.read(effects, by="path")
    if model.backend.name == "casadi":
        import casadi as ca

        numeric_values = {
            path: np.asarray(ca.DM(value), dtype=float).reshape(-1)
            for path, value in values.items()
        }
    else:
        numeric_values = {
            path: np.asarray(value, dtype=float).reshape(-1)
            for path, value in values.items()
        }

    assert set(numeric_values) == {
        "Root.inner.source::block_sum",
        "Root.inner::inner_norm_squared",
        "Root::constant",
        "Root::total",
        "Root::vector",
    }
    np.testing.assert_allclose(numeric_values["Root.inner.source::block_sum"], [6.0])
    np.testing.assert_allclose(numeric_values["Root.inner::inner_norm_squared"], [20.0])
    np.testing.assert_allclose(numeric_values["Root::total"], [9.0])
    np.testing.assert_allclose(numeric_values["Root::vector"], [1.0, 2.0])
    np.testing.assert_allclose(numeric_values["Root::constant"], [3.0])

    discrete_effects = model.discrete_fn(0.0, x, xd, u, p)[3]
    if model.backend.name == "casadi":
        np.testing.assert_allclose(
            np.asarray(ca.DM(discrete_effects), dtype=float).reshape(-1),
            np.asarray(ca.DM(effects), dtype=float).reshape(-1),
        )
    else:
        np.testing.assert_allclose(discrete_effects, effects)

    effect_blocks = {
        path
        for path, program in model.program.plan.block_programs.items()
        if program.effect_output_paths
    }
    observation_blocks = {
        block.block_path for block in model.program.plan.observation_slice.blocks
    }
    dynamics_blocks = {
        block.block_path for block in model.program.plan.dynamics_slice.blocks
    }
    assert effect_blocks <= observation_blocks
    assert effect_blocks.isdisjoint(dynamics_blocks)


def test_system_effects_are_explicit_synthetic_blocks_in_artifact_schema() -> None:
    builder = cast(ModelDeclaration, _SystemEffectsModel.build("_SystemEffectsModel"))
    schema = builder.ir._artifact_schema()
    effect_blocks = [
        block for block in schema["blocks"].values() if block["type_id"] == "Effect"
    ]

    assert len(effect_blocks) == 3
    assert {
        path
        for block in effect_blocks
        for path in block["effect_output_paths"].values()
    } == {"Root::constant", "Root::total", "Root::vector"}
    assert all(not block["outputs"] for block in effect_blocks)


@pytest.mark.skipif(shutil.which("cmake") is None, reason="cmake is not installed")
def test_system_effects_are_preserved_by_native_codegen(tmp_path: Path) -> None:
    casadi_model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                cast(
                    ModelDeclaration, _SystemEffectsModel.build("_SystemEffectsModel")
                ),
                context=core.OperationContext(store=tmp_path / "artifacts"),
            ),
            target=targets.casadi,
            context=core.OperationContext(store=tmp_path / "artifacts"),
        )
    )
    assert casadi_model.artifact is not None
    assert (
        core.artifacts.open(casadi_model.target_program.path).describe()["spaces"][
            "effects"
        ]["total_size"]
        == 6
    )
    native_model = runtime.bind(
        core.compiler.compile(
            casadi_model.program,
            target=targets.NativeTarget(),
            options=CompileOptions(
                prune_unused=casadi_model.target_program.description.prune_unused
            ),
        )
    )
    assert casadi_model.n_e == 6
    assert native_model.n_e == 6
    effects = native_model.continuous_fn(
        0.0,
        native_model.x.build(),
        native_model.xd.build(),
        native_model.u.build({"Root::value": [1.0, 2.0]}),
        native_model.p.build(),
    )[3]

    values = native_model.effects.read(effects, by="path")
    assert set(values) == {
        "Root.inner.source::block_sum",
        "Root.inner::inner_norm_squared",
        "Root::constant",
        "Root::total",
        "Root::vector",
    }
    np.testing.assert_allclose(values["Root.inner.source::block_sum"], [6.0])
    np.testing.assert_allclose(values["Root.inner::inner_norm_squared"], [20.0])
    np.testing.assert_allclose(values["Root::total"], [9.0])
    np.testing.assert_allclose(values["Root::vector"], [1.0, 2.0])
    np.testing.assert_allclose(values["Root::constant"], [3.0])

    assert native_model.artifact is not None
    assert (
        core.artifacts.open(native_model.target_program.path).describe()["spaces"][
            "effects"
        ]["total_size"]
        == 6
    )


def test_system_effect_name_must_be_unique_within_declaring_scope() -> None:
    @fr.system
    def DuplicateEffects() -> None:
        value = fr.input("value", (1,))
        fr.effects(metric=value)
        fr.effects(metric=2.0 * value)

    with pytest.raises(ValueError, match="Root::metric.*already declared"):
        DuplicateEffects.build("DuplicateEffects")
