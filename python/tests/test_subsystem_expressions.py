from __future__ import annotations

from typing import cast

import fly_ruler_core as fr
import numpy as np
import pytest
from fly_ruler_core.payloads import PAYLOADS


def test_vector_subsystem_output_can_participate_in_parent_expression() -> None:
    @fr.block
    def Gain() -> None:
        value = fr.input("value", (3,))
        fr.output("result", value * 2.0, dim=(3,))

    @fr.system
    def Subsystem() -> None:
        value = fr.input("value", (3,))
        gain = Gain(name="gain")
        value >> gain.value
        fr.export(result=gain.result)

    @fr.system
    def RootSystem() -> None:
        value = fr.input("value", (3,))
        subsystem = cast(fr.SubsystemHandle, Subsystem(name="subsystem"))
        value >> subsystem.value
        fr.export(result=subsystem.result + fr.math.vector([1.0, 2.0, 3.0]))

    model: fr.CompiledModel[np.ndarray] = fr.Compiler(
        fr.CompilerSpec(integrator="euler", dt=0.01)
    ).compile(cast(fr.PyIrBuilder, RootSystem(name="Root")))
    _, _, y, _ = model.continuous_fn(
        0.0,
        model.x.build(),
        model.xd.build(),
        model.u.build({"Root::value": np.array([2.0, 3.0, 4.0])}),
        model.p.build(),
    )
    np.testing.assert_allclose(model.y.read(y)["result"], [5.0, 8.0, 11.0])


def test_nested_matrix_subsystem_expression_uses_scoped_synthetic_blocks() -> None:
    @fr.block
    def MatrixPass() -> None:
        value = fr.input("value", (2, 2))
        fr.output("result", value, dim=(2, 2))

    @fr.system
    def Inner() -> None:
        value = fr.input("value", (2, 2))
        passthrough = MatrixPass(name="passthrough")
        value >> passthrough.value
        fr.export(result=passthrough.result + np.ones((2, 2)))

    @fr.system
    def Outer() -> None:
        value = fr.input("value", (2, 2))
        inner = cast(fr.SubsystemHandle, Inner(name="inner"))
        value >> inner.value
        fr.export(result=inner.result * 2.0)

    @fr.system
    def RootSystem() -> None:
        value = fr.input("value", (2, 2))
        outer = cast(fr.SubsystemHandle, Outer(name="outer"))
        value >> outer.value
        fr.export(result=outer.result + np.eye(2))

    builder = cast(fr.PyIrBuilder, RootSystem(name="Root"))
    schema = PAYLOADS.for_json(builder._artifact_schema(include_exprs=False))
    outer_schema = next(
        item for item in schema["subsystems"] if item["name"] == "outer"
    )
    assert any(
        path.startswith("Root.outer._expr_result_") for path in outer_schema["blocks"]
    )
    inner_schema = next(
        item for item in outer_schema["subsystems"] if item["name"] == "inner"
    )
    assert any(
        path.startswith("Root.outer.inner._expr_result_")
        for path in inner_schema["blocks"]
    )

    model: fr.CompiledModel[np.ndarray] = fr.Compiler(
        fr.CompilerSpec(integrator="euler", dt=0.01)
    ).compile(builder)
    _, _, y, _ = model.continuous_fn(
        0.0,
        model.x.build(),
        model.xd.build(),
        model.u.build({"Root::value": np.array([[1.0, 2.0], [3.0, 4.0]])}),
        model.p.build(),
    )
    np.testing.assert_allclose(model.y.read(y)["result"], [[5.0, 6.0], [8.0, 11.0]])


def test_auto_expr_rejects_unknown_and_stale_signal_handles_during_authoring() -> None:
    captured: dict[str, fr.Signal] = {}

    @fr.system
    def Source() -> None:
        captured["signal"] = fr.input("source", ())

    Source(name="Root")

    @fr.system
    def UnknownReference() -> None:
        fr.export(result=captured["signal"] + 1.0)

    with pytest.raises(ValueError, match="unknown_expression_signal"):
        UnknownReference(name="Root")

    @fr.system
    def StaleMetadata() -> None:
        fr.input("source", (3,))
        fr.export(result=captured["signal"] + 1.0)

    with pytest.raises(ValueError, match="expression_signal_metadata_mismatch"):
        StaleMetadata(name="Root")


def test_identity_export_does_not_create_synthetic_block() -> None:
    @fr.system
    def RootSystem() -> None:
        value = fr.input("value", (3,))
        fr.export(result=value)

    schema = PAYLOADS.for_json(
        cast(fr.PyIrBuilder, RootSystem(name="Root"))._artifact_schema(
            include_exprs=False
        )
    )
    assert schema["blocks"] == {}
