from __future__ import annotations

from typing import Literal, cast

import casadi as ca
import fly_ruler_core as core
import numpy as np
import pytest
from fly_ruler_core import _core, runtime, targets
from fly_ruler_core import api as fr
from fly_ruler_core.model.assets import _PAYLOADS
from fly_ruler_core.model.declaration import ModelDeclaration
from fly_ruler_core.targets import _BuiltinTarget

type BuiltinTarget = (
    _BuiltinTarget[Literal["numpy"]]
    | _BuiltinTarget[Literal["casadi"]]
    | _BuiltinTarget[Literal["jax"]]
)


def test_vector_subsystem_output_can_participate_in_parent_expression() -> None:
    @fr.block
    def Gain() -> None:
        value = fr.input("value", (3,))
        fr.output("result", value * 2.0, dim=(3,))

    @fr.system
    def Subsystem() -> None:
        value = fr.input("value", (3,))
        gain = Gain("gain")
        value >> gain.value
        fr.export(result=gain.result)

    @fr.system
    def RootSystem() -> None:
        value = fr.input("value", (3,))
        subsystem = cast(_core.PySubsystemHandle, Subsystem("subsystem"))
        value >> subsystem.value
        fr.export(result=subsystem.result + fr.math.vector([1.0, 2.0, 3.0]))

    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                cast(ModelDeclaration, RootSystem.build("Root")),
                settings=core.ModelSettings(integrator="euler", dt=0.01),
            )
        )
    )
    _, _, y, _ = model.continuous_fn(
        0.0,
        model.x.build(),
        model.xd.build(),
        model.u.build({"Root::value": np.array([2.0, 3.0, 4.0])}),
        model.p.build(),
    )
    np.testing.assert_allclose(
        model.to_numpy(model.y.read(y)["result"]).reshape(-1), [5.0, 8.0, 11.0]
    )


def test_nested_matrix_subsystem_expression_uses_scoped_synthetic_blocks() -> None:
    @fr.block
    def MatrixPass() -> None:
        value = fr.input("value", (2, 2))
        fr.output("result", value, dim=(2, 2))

    @fr.system
    def Inner() -> None:
        value = fr.input("value", (2, 2))
        passthrough = MatrixPass("passthrough")
        value >> passthrough.value
        fr.export(result=passthrough.result + np.ones((2, 2)))

    @fr.system
    def Outer() -> None:
        value = fr.input("value", (2, 2))
        inner = cast(_core.PySubsystemHandle, Inner("inner"))
        value >> inner.value
        fr.export(result=inner.result * 2.0)

    @fr.system
    def RootSystem() -> None:
        value = fr.input("value", (2, 2))
        outer = cast(_core.PySubsystemHandle, Outer("outer"))
        value >> outer.value
        fr.export(result=outer.result + np.eye(2))

    builder = cast(ModelDeclaration, RootSystem.build("Root"))
    schema = _PAYLOADS.for_json(builder.ir._artifact_schema(include_exprs=False))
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

    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                builder, settings=core.ModelSettings(integrator="euler", dt=0.01)
            )
        )
    )
    _, _, y, _ = model.continuous_fn(
        0.0,
        model.x.build(),
        model.xd.build(),
        model.u.build({"Root::value": np.array([[1.0, 2.0], [3.0, 4.0]])}),
        model.p.build(),
    )
    np.testing.assert_allclose(model.y.read(y)["result"], [[5.0, 6.0], [8.0, 11.0]])


def test_auto_expr_rejects_unknown_and_stale_signal_handles_during_authoring() -> None:
    captured: dict[str, _core.PySignal] = {}

    @fr.system
    def Source() -> None:
        captured["signal"] = fr.input("source", ())

    Source.build("Root")

    @fr.system
    def UnknownReference() -> None:
        fr.export(result=captured["signal"] + 1.0)

    with pytest.raises(ValueError, match="unknown_expression_signal"):
        UnknownReference.build("Root")

    @fr.system
    def StaleMetadata() -> None:
        fr.input("source", (3,))
        fr.export(result=captured["signal"] + 1.0)

    with pytest.raises(ValueError, match="expression_signal_metadata_mismatch"):
        StaleMetadata.build("Root")


def test_identity_export_does_not_create_synthetic_block() -> None:
    @fr.system
    def RootSystem() -> None:
        value = fr.input("value", (3,))
        fr.export(result=value)

    schema = _PAYLOADS.for_json(
        cast(ModelDeclaration, RootSystem.build("Root")).ir._artifact_schema(
            include_exprs=False
        )
    )
    assert schema["blocks"] == {}


@pytest.mark.parametrize("backend", (targets.numpy, targets.casadi, targets.jax))
def test_nested_feedback_routes_are_available_to_constraints(
    backend: BuiltinTarget,
) -> None:
    """Constraint execution must replay plant-controller-plant signal routes."""

    @fr.block
    def Actuator() -> None:
        command = fr.input("command", (2,))
        position = fr.state("position", (2,))
        fr.output("position_out", position)
        fr.dynamics({position: command})
        fr.constrain({position: fr.math.clip(position + 0.25 * command, -1.0, 1.0)})

    @fr.system
    def Plant() -> None:
        command = fr.input("command", (2,))
        actuator = Actuator("actuator")
        fr.connect(command, actuator.command)
        fr.export(position=actuator.position_out)

    @fr.block
    def Controller() -> None:
        measurement = fr.input("measurement", (2,))
        fr.output("command", measurement + fr.math.vector([0.4, -0.2]))

    @fr.system
    def ClosedLoop() -> None:
        plant = cast(_core.PySubsystemHandle, Plant("plant"))
        controller = Controller("controller")
        fr.connect(plant.position, controller.measurement)
        fr.connect(controller.command, plant.command)
        fr.export(position=plant.position, command=controller.command)

    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                cast(ModelDeclaration, ClosedLoop.build("Root")),
                settings=core.ModelSettings(integrator="euler", dt=0.1),
            ),
            target=backend,
        )
    )
    x0 = model.x.build({"Root.plant.actuator::position": [0.0, 0.0]})
    xd = model.xd.build()
    u = model.u.build()
    p = model.p.build()

    def numeric(value: object) -> np.ndarray:
        if isinstance(value, ca.SX | ca.MX):
            value = ca.Function("evaluate_constraint_route", [], [value])()["o0"]
        return np.asarray(value, dtype=np.float64).reshape(-1)

    # continuous_fn already followed the nested feedback route; retain it as
    # the baseline and assert both constraint entry points use the same route.
    xdot = model.continuous_fn(0.0, x0, xd, u, p)[0]
    np.testing.assert_allclose(numeric(xdot), [0.4, -0.2])

    constrained = model.constrain_fn(0.0, x0, xd, u, p)
    np.testing.assert_allclose(numeric(constrained), [0.1, -0.05])

    x_next = model.discrete_fn(0.0, x0, xd, u, p)[0]
    np.testing.assert_allclose(numeric(x_next), [0.15, -0.075])
