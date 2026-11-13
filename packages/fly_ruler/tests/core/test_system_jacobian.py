"""End-to-end tests for system-level Euclidean and SO3 Jacobian queries."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Literal, cast

import fly_ruler_core as core
import numpy as np
import pytest
from fly_ruler_core import _core, artifacts, runtime, targets
from fly_ruler_core import api as fr
from fly_ruler_core.codegen import BackendCapabilityError
from fly_ruler_core.codegen.options import CompileOptions
from fly_ruler_core.model.declaration import ModelDeclaration
from fly_ruler_core.targets import _BuiltinTarget

type BuiltinTarget = _BuiltinTarget[Literal["casadi"]] | _BuiltinTarget[Literal["jax"]]


def _numeric(value: object) -> np.ndarray:
    """Evaluate a constant CasADi SX result or copy a backend array to NumPy."""
    try:
        import casadi as ca

        if isinstance(value, ca.SX):
            value = ca.Function("evaluate_system_jacobian", [], [value])()["o0"]
    except ImportError:
        pass
    return np.asarray(value, dtype=float).reshape(-1)


@fr.block
def _QuadraticPlant() -> None:
    command = fr.input("command", (2,))
    fr.output("response", command * command)


@fr.system
def _EuclideanQuerySystem() -> None:
    command = fr.input("command", (2,))
    plant = _QuadraticPlant("plant")
    command >> plant.command
    effectiveness = fr.jacobian(
        output=plant.response,
        wrt=plant.command,
        name="control_effectiveness",
    )
    fr.export(effectiveness=effectiveness, response=plant.response)


@pytest.mark.parametrize("backend", [targets.casadi, targets.jax])
def test_euclidean_query_executes_and_uses_matrix_layout(
    backend: BuiltinTarget,
) -> None:
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                cast(
                    ModelDeclaration,
                    _EuclideanQuerySystem.build("_EuclideanQuerySystem"),
                )
            ),
            target=backend,
        )
    )
    _, _, y, _ = model.continuous_fn(
        0.0,
        np.zeros(0),
        np.zeros(0),
        np.array([2.0, 3.0]),
        np.zeros(0),
    )
    values = model.y.read(y, by="path")
    np.testing.assert_allclose(
        _numeric(values["Root::effectiveness"]),
        np.diag([4.0, 6.0]).reshape(-1),
        rtol=1e-12,
        atol=1e-12,
    )

    if backend.name == "jax":
        import jax

        jitted = jax.jit(model.continuous_fn)
        jitted_y = jitted(
            0.0,
            np.zeros(0),
            np.zeros(0),
            np.array([2.0, 3.0]),
            np.zeros(0),
        )[2]
        np.testing.assert_allclose(_numeric(jitted_y), _numeric(y), atol=1e-12)


def test_numpy_reports_automatic_differentiation_capability_error() -> None:
    with pytest.raises(BackendCapabilityError, match="system-level Jacobians"):
        runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(
                    cast(
                        ModelDeclaration,
                        _EuclideanQuerySystem.build("_EuclideanQuerySystem"),
                    )
                ),
                target=targets.numpy,
            )
        )


@pytest.mark.parametrize("backend", [targets.casadi, targets.jax])
def test_direct_export_is_a_derivative_cut_at_the_consumed_output(
    backend: BuiltinTarget,
) -> None:
    @fr.system
    def Plant() -> None:
        command = fr.input("command", (2,))
        source = _QuadraticPlant("source")
        consumer = _QuadraticPlant("consumer")
        command >> source.command
        source.response >> consumer.command
        fr.export(surface=source.response, moment=consumer.response)

    @fr.system
    def Query() -> None:
        command = fr.input("command", (2,))
        plant = cast(_core.PySubsystemHandle, Plant("plant"))
        command >> plant.command
        effectiveness = fr.jacobian(output=plant.moment, wrt=plant.surface)
        input_gain = fr.jacobian(output=plant.moment, wrt=plant.command)
        fr.export(effectiveness=effectiveness, input_gain=input_gain)

    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(cast(ModelDeclaration, Query.build("Query"))),
            target=backend,
        )
    )
    y = model.continuous_fn(
        0.0,
        model.x.build(),
        model.xd.build(),
        model.u.build({"Root::command": [2.0, 3.0]}),
        model.p.build(),
    )[2]
    outputs = model.y.read(y, by="path")
    # The exported source is the independent cut: d(s²)/ds = 2s.
    np.testing.assert_allclose(
        _numeric(outputs["Root::effectiveness"]), np.diag([8.0, 18.0]).reshape(-1)
    )
    # A subsystem input is also a valid cut and includes the upstream square.
    np.testing.assert_allclose(
        _numeric(outputs["Root::input_gain"]), np.diag([32.0, 108.0]).reshape(-1)
    )


@pytest.mark.parametrize("consume_slice", [False, True])
def test_equal_valued_expression_export_is_not_a_shared_derivative_cut(
    consume_slice: bool,
) -> None:
    @fr.system
    def Plant() -> None:
        command = fr.input("command", (2,))
        source = _QuadraticPlant("source")
        consumer = _QuadraticPlant("consumer")
        command >> source.command
        combined = fr.math.concatenate([source.response, fr.math.vector([1.0])])
        selected = combined[:2]
        if consume_slice:
            selected >> consumer.command
        else:
            source.response >> consumer.command
        # A temporary expression is separately materialized for this export.
        fr.export(surface=selected, moment=consumer.response)

    @fr.system
    def Query() -> None:
        command = fr.input("command", (2,))
        plant = cast(_core.PySubsystemHandle, Plant("plant"))
        command >> plant.command
        effectiveness = fr.jacobian(output=plant.moment, wrt=plant.surface)
        fr.export(effectiveness=effectiveness)

    with pytest.raises(ValueError, match="jacobian_no_dependency"):
        runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(cast(ModelDeclaration, Query.build("Query"))),
                target=targets.casadi,
            )
        )


def test_query_rejects_block_scope_and_unrelated_signals() -> None:
    with pytest.raises(ValueError, match="only valid inside @fr.system"):

        @fr.block
        def InvalidBlock() -> None:
            value = fr.input("value", (1,))
            fr.jacobian(output=value, wrt=value)

        @fr.system
        def InvalidBlockSystem() -> None:
            InvalidBlock("invalid")

        InvalidBlockSystem.build("InvalidBlockSystem")

    @fr.block
    def Independent() -> None:
        left = fr.input("left", (1,))
        fr.input("right", (1,))
        fr.output("value", left * left)

    @fr.system
    def InvalidSystem() -> None:
        left = fr.input("left", (1,))
        right = fr.input("right", (1,))
        block = Independent("block")
        left >> block.left
        right >> block.right
        fr.jacobian(output=block.value, wrt=block.right)

    with pytest.raises(ValueError, match="does not depend"):
        runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(
                    cast(ModelDeclaration, InvalidSystem.build("InvalidSystem"))
                )
            )
        )

    @fr.system
    def BooleanSystem() -> None:
        flag = fr.input("flag", (1,), dtype="Bool")
        fr.jacobian(output=flag, wrt=flag)

    with pytest.raises(ValueError, match="must both have Float dtype"):
        BooleanSystem.build("BooleanSystem")


def test_query_resolves_signals_through_nested_subsystem_boundaries() -> None:
    @fr.system
    def PlantSubsystem() -> None:
        command = fr.input("command", (2,))
        plant = _QuadraticPlant("plant")
        command >> plant.command
        fr.export(response=plant.response)

    @fr.system
    def ClosedSystem() -> None:
        command = fr.input("command", (2,))
        plant = cast(_core.PySubsystemHandle, PlantSubsystem("plant_system"))
        command >> plant.command
        effectiveness = fr.jacobian(
            output=plant.response,
            wrt=plant.command,
            name="control_effectiveness",
        )
        fr.export(effectiveness=effectiveness)

    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                cast(ModelDeclaration, ClosedSystem.build("ClosedSystem"))
            ),
            target=targets.casadi,
        )
    )
    y = model.continuous_fn(
        0.0,
        model.x.build(),
        model.xd.build(),
        model.u.build({"Root::command": [2.0, 3.0]}),
        model.p.build(),
    )[2]
    np.testing.assert_allclose(
        _numeric(model.y.read(y, by="path")["Root::effectiveness"]),
        np.diag([4.0, 6.0]).reshape(-1),
    )


def test_query_declared_inside_subsystem_stops_at_its_public_input() -> None:
    @fr.system
    def DifferentiatedSubsystem() -> None:
        command = fr.input("command", (2,))
        plant = _QuadraticPlant("plant")
        command >> plant.command
        effectiveness = fr.jacobian(
            output=plant.response,
            wrt=plant.command,
            name="control_effectiveness",
        )
        fr.export(effectiveness=effectiveness)

    @fr.system
    def OuterSystem() -> None:
        command = fr.input("command", (2,))
        subsystem = cast(
            _core.PySubsystemHandle,
            DifferentiatedSubsystem("differentiated"),
        )
        command >> subsystem.command
        fr.export(effectiveness=subsystem.effectiveness)

    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                cast(ModelDeclaration, OuterSystem.build("OuterSystem"))
            ),
            target=targets.casadi,
        )
    )
    y = model.continuous_fn(
        0.0,
        model.x.build(),
        model.xd.build(),
        model.u.build({"Root::command": [2.0, 3.0]}),
        model.p.build(),
    )[2]
    np.testing.assert_allclose(
        _numeric(model.y.read(y, by="path")["Root::effectiveness"]),
        np.diag([4.0, 6.0]).reshape(-1),
    )


@pytest.mark.parametrize("through_expression", [False, True])
def test_nested_query_uses_local_inputs_for_external_operating_point(
    through_expression: bool,
) -> None:
    @fr.block
    def Source() -> None:
        seed = fr.input("seed", (1,))
        fr.output("operating_point", 2.0 * seed)
        fr.output("actuator", seed)

    @fr.block
    def Plant() -> None:
        operating_point = fr.input("operating_point", (1,))
        actuator = fr.input("actuator", (1,))
        fr.output("moment", operating_point * actuator)

    @fr.system
    def NestedController() -> None:
        operating_point = fr.input("operating_point", (1,))
        actuator = fr.input("actuator", (1,))
        plant = Plant("plant")
        operating_point >> plant.operating_point
        actuator >> plant.actuator
        effectiveness = fr.jacobian(
            output=plant.moment,
            wrt=plant.actuator,
            name="effectiveness",
        )
        fr.export(effectiveness=effectiveness)

    @fr.system
    def RootSystem() -> None:
        seed = fr.input("seed", (1,))
        source = Source("source")
        controller = cast(
            _core.PySubsystemHandle,
            NestedController("controller"),
        )
        seed >> source.seed
        if through_expression:
            source.operating_point + 1.0 >> controller.operating_point
        else:
            source.operating_point >> controller.operating_point
        source.actuator >> controller.actuator
        fr.export(effectiveness=controller.effectiveness)

    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                cast(ModelDeclaration, RootSystem.build("RootSystem"))
            ),
            target=targets.casadi,
        )
    )
    y = model.continuous_fn(
        0.0,
        model.x.build(),
        model.xd.build(),
        model.u.build({"Root::seed": [3.0]}),
        model.p.build(),
    )[2]
    expected = 7.0 if through_expression else 6.0
    np.testing.assert_allclose(
        _numeric(model.y.read(y, by="path")["Root::effectiveness"]),
        [expected],
    )


def test_so3_subsystem_output_proxy_preserves_tangent_representation() -> None:
    @fr.block
    def AttitudeState() -> None:
        attitude = fr.state("attitude", (4,), manifold="SO3")
        fr.dynamics({attitude: fr.math.zeros((3,))})
        fr.output("attitude_out", attitude)

    @fr.system
    def AttitudeSubsystem() -> None:
        state = AttitudeState("state")
        fr.export(attitude=state.attitude_out)

    @fr.system
    def OuterSystem() -> None:
        subsystem = cast(
            _core.PySubsystemHandle,
            AttitudeSubsystem("attitude_system"),
        )
        derivative = fr.jacobian(
            output=subsystem.attitude,
            wrt=subsystem.attitude,
            name="attitude_derivative",
        )
        fr.export(derivative=derivative)

    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                cast(ModelDeclaration, OuterSystem.build("OuterSystem"))
            ),
            target=targets.casadi,
        )
    )
    y = model.continuous_fn(
        0.0,
        np.array([1.0, 0.0, 0.0, 0.0]),
        model.xd.build(),
        model.u.build(),
        model.p.build(),
    )[2]
    np.testing.assert_allclose(_numeric(y), np.eye(3).reshape(-1), atol=1e-12)


def test_query_preserves_real_operating_point_feedback_dependency() -> None:
    @fr.block
    def Controller() -> None:
        effectiveness = fr.input("effectiveness", (1, 1))
        fr.output("command", 1.0 / effectiveness[0, 0])

    @fr.block
    def Plant() -> None:
        command = fr.input("command", (1,))
        fr.output("response", command * command)

    @fr.system
    def FeedbackSystem() -> None:
        controller = Controller("controller")
        plant = Plant("plant")
        controller.command >> plant.command
        effectiveness = fr.jacobian(
            output=plant.response,
            wrt=plant.command,
            name="control_effectiveness",
        )
        effectiveness >> controller.effectiveness

    with pytest.raises(ValueError, match="Algebraic loop"):
        runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(
                    cast(ModelDeclaration, FeedbackSystem.build("FeedbackSystem"))
                ),
                target=targets.casadi,
            )
        )


def test_jacobian_artifact_round_trip(tmp_path: Path) -> None:
    spec_settings, spec_options, spec_context = (
        core.ModelSettings(),
        core.CompileOptions(),
        core.OperationContext(store=tmp_path, cache="reuse"),
    )
    cold = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                cast(
                    ModelDeclaration,
                    _EuclideanQuerySystem.build("_EuclideanQuerySystem"),
                ),
                settings=spec_settings,
                context=spec_context,
            ),
            target=targets.casadi,
            options=spec_options,
            context=spec_context,
        )
    )
    warm = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                cast(
                    ModelDeclaration,
                    _EuclideanQuerySystem.build("_EuclideanQuerySystem"),
                ),
                settings=spec_settings,
                context=spec_context,
            ),
            target=targets.casadi,
            options=spec_options,
            context=spec_context,
        )
    )
    assert cold.artifact is not None and not cold.artifact.cache_hit
    assert warm.artifact is not None and warm.artifact.cache_hit
    topology = json.loads(
        cold.artifact.file(artifacts.ArtifactFile.SYSTEM_IR).read_text(encoding="utf-8")
    )
    request = topology["blocks"]["Root.control_effectiveness"]["jacobian"]
    assert request["output_path"] == "Root.plant::response"
    assert request["wrt_path"] == "Root.plant::command"

    restored = runtime.bind(cold.artifact.path)
    y = restored.continuous_fn(
        0.0,
        restored.x.build(),
        restored.xd.build(),
        restored.u.build({"Root::command": [2.0, 3.0]}),
        restored.p.build(),
    )[2]
    np.testing.assert_allclose(
        _numeric(restored.y.read(y, by="path")["Root::effectiveness"]),
        np.diag([4.0, 6.0]).reshape(-1),
    )


@pytest.mark.skipif(shutil.which("cmake") is None, reason="cmake is not installed")
def test_jacobian_is_available_in_native_codegen(tmp_path: Path) -> None:
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                cast(
                    ModelDeclaration,
                    _EuclideanQuerySystem.build("_EuclideanQuerySystem"),
                ),
                context=core.OperationContext(store=tmp_path),
            ),
            target=targets.casadi,
            context=core.OperationContext(store=tmp_path),
        )
    )
    native = runtime.bind(
        core.compiler.compile(
            model.program,
            target=targets.NativeTarget(),
            options=CompileOptions(
                prune_unused=model.target_program.description.prune_unused
            ),
        )
    )
    y = native.continuous_fn(
        0.0,
        native.x.build(),
        native.xd.build(),
        native.u.build({"Root::command": [2.0, 3.0]}),
        native.p.build(),
    )[2]
    np.testing.assert_allclose(
        native.y.read(y, by="path")["Root::effectiveness"],
        np.diag([4.0, 6.0]),
    )


@pytest.mark.parametrize(
    ("representation", "initial", "expected_vector_jacobian"),
    [
        ("quaternion", np.array([1.0, 0.0, 0.0, 0.0]), np.eye(3)),
        (
            "matrix",
            np.eye(3).reshape(-1),
            np.array([[0.0, 0.0, 0.0], [0.0, 0.0, 1.0], [0.0, -1.0, 0.0]]),
        ),
    ],
)
@pytest.mark.parametrize("backend", [targets.casadi, targets.jax])
def test_so3_queries_use_right_tangent_coordinates(
    representation: str,
    initial: np.ndarray,
    expected_vector_jacobian: np.ndarray,
    backend: BuiltinTarget,
) -> None:
    @fr.block
    def Rotor() -> None:
        shape = (4,) if representation == "quaternion" else (3, 3)
        attitude = fr.state("attitude", shape, manifold="SO3")
        omega = fr.input("omega", (3,))
        fr.dynamics({attitude: omega})
        fr.output("attitude_out", attitude)
        if representation == "quaternion":
            fr.output("vector", 2.0 * attitude[1:4])
        else:
            fr.output("vector", attitude[:, 0])

    @fr.system
    def System() -> None:
        omega = fr.input("omega", (3,))
        rotor = Rotor("rotor")
        omega >> rotor.omega
        self_jacobian = fr.jacobian(
            output=rotor.attitude_out, wrt=rotor.attitude, name="self_jacobian"
        )
        vector_jacobian = fr.jacobian(
            output=rotor.vector, wrt=rotor.attitude, name="vector_jacobian"
        )
        fr.export(self_jacobian=self_jacobian, vector_jacobian=vector_jacobian)

    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(cast(ModelDeclaration, System.build("System"))),
            target=backend,
        )
    )
    _, _, y, _ = model.continuous_fn(
        0.0, initial, np.zeros(0), np.zeros(3), np.zeros(0)
    )
    values = model.y.read(y, by="path")
    np.testing.assert_allclose(
        _numeric(values["Root::self_jacobian"]),
        np.eye(3).reshape(-1),
        rtol=1e-10,
        atol=1e-10,
    )
    np.testing.assert_allclose(
        _numeric(values["Root::vector_jacobian"]),
        expected_vector_jacobian.reshape(-1),
        rtol=1e-10,
        atol=1e-10,
    )


def test_quaternion_sign_does_not_change_tangent_jacobian() -> None:
    import jax.numpy as jnp

    @fr.block
    def Attitude() -> None:
        quat = fr.state("quat", (4,), manifold="SO3")
        fr.dynamics({quat: fr.math.zeros((3,))})
        fr.output("quat_out", quat)

    @fr.system
    def System() -> None:
        attitude = Attitude("attitude")
        derivative = fr.jacobian(
            output=attitude.quat_out, wrt=attitude.quat, name="derivative"
        )
        fr.export(derivative=derivative)

    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(cast(ModelDeclaration, System.build("System"))),
            target=targets.jax,
        )
    )
    positive = model.continuous_fn(
        0.0,
        jnp.array([1.0, 0.0, 0.0, 0.0]),
        jnp.zeros(0),
        jnp.zeros(0),
        jnp.zeros(0),
    )[2]
    negative = model.continuous_fn(
        0.0,
        jnp.array([-1.0, 0.0, 0.0, 0.0]),
        jnp.zeros(0),
        jnp.zeros(0),
        jnp.zeros(0),
    )[2]
    np.testing.assert_allclose(_numeric(positive), _numeric(negative), atol=1e-12)
