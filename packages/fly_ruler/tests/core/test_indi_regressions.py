"""End-to-end regressions extracted from the GTM INDI controller workload."""

from __future__ import annotations

from collections.abc import Callable
from importlib.util import find_spec
from typing import Literal, cast

import fly_ruler_core as core
import numpy as np
import pytest
from fly_ruler_core import api as fr
from fly_ruler_core import runtime, targets
from fly_ruler_core.codegen import BackendCapabilityError
from fly_ruler_core.targets import _BuiltinTarget

type BuiltinTarget = (
    _BuiltinTarget[Literal["numpy"]]
    | _BuiltinTarget[Literal["casadi"]]
    | _BuiltinTarget[Literal["jax"]]
)


@fr.block
def IndiOperations():
    effectiveness = fr.input("effectiveness", (3, 3))
    demand = fr.input("demand", (3,))
    gain = fr.input("gain", (3,))
    allocation = fr.math.solve(effectiveness, demand)
    matrix = fr.math.stack([demand, gain, allocation], axis=1)
    fr.output("allocation", allocation)
    fr.output("matrix", matrix)
    fr.output("matrix_element", matrix[1, 2])
    fr.output("scaled", fr.math.hadamard(allocation, gain))


@fr.system
def IndiSystem():
    effectiveness = fr.input("effectiveness", (3, 3))
    demand = fr.input("demand", (3,))
    gain = fr.input("gain", (3,))
    operations = IndiOperations("operations")
    effectiveness >> operations.effectiveness
    demand >> operations.demand
    gain >> operations.gain
    fr.export(
        allocation=operations.allocation,
        matrix=operations.matrix,
        matrix_element=operations.matrix_element,
        scaled=operations.scaled,
    )


def _evaluate(
    backend: BuiltinTarget,
) -> tuple[runtime.RuntimeInstance[object], dict[str, np.ndarray]]:
    model = cast(
        runtime.RuntimeInstance[object],
        runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(IndiSystem.build("Root")),
                target=backend,
            )
        ),
    )
    values = {
        "effectiveness": np.array(
            [[2.0, -0.2, 0.1], [0.3, 1.5, -0.1], [0.0, 0.4, 1.2]]
        ),
        "demand": np.array([0.5, -0.3, 0.8]),
        "gain": np.array([2.0, 3.0, 4.0]),
    }
    _, _, flat_y, _ = model.continuous_fn(
        0.0,
        model.x.build({}),
        model.xd.build({}),
        model.u.build(values),
        model.p.build({}),
    )
    return model, {
        name: np.asarray(value, dtype=float).reshape(model.y.info(name).dim)
        for name, value in model.y.read(flat_y).items()
    }


@pytest.mark.parametrize(
    "backend",
    [targets.numpy, targets.casadi, targets.jax],
    ids=lambda backend: backend.name,
)
def test_indi_operations_have_consistent_values_and_layout(
    backend: BuiltinTarget,
) -> None:
    if backend.name == "jax" and find_spec("jax") is None:
        pytest.skip("JAX extra is not installed")
    model, result = _evaluate(backend)
    effectiveness = np.array([[2.0, -0.2, 0.1], [0.3, 1.5, -0.1], [0.0, 0.4, 1.2]])
    demand = np.array([0.5, -0.3, 0.8])
    gain = np.array([2.0, 3.0, 4.0])
    allocation = np.linalg.solve(effectiveness, demand)
    matrix = np.stack([demand, gain, allocation], axis=1)

    assert model.n_y == 16
    assert model.y.info("allocation").dim == (3,)
    assert model.y.info("matrix").dim == (3, 3)
    assert model.y.info("matrix_element").dim == (1,)
    np.testing.assert_allclose(result["allocation"], allocation, rtol=1e-12, atol=1e-12)
    np.testing.assert_allclose(result["matrix"], matrix, rtol=1e-12, atol=1e-12)
    np.testing.assert_allclose(
        result["matrix_element"], matrix[1, 2], rtol=1e-12, atol=1e-12
    )
    np.testing.assert_allclose(
        result["scaled"], allocation * gain, rtol=1e-12, atol=1e-12
    )


def test_jax_indi_model_executes_under_jit() -> None:
    pytest.importorskip("jax")
    import jax
    import jax.numpy as jnp

    model, eager = _evaluate(targets.jax)
    compiled: Callable[..., tuple[object, object, object, object]] = jax.jit(
        model.continuous_fn
    )
    values = model.u.build(
        {
            "effectiveness": jnp.array(
                [[2.0, -0.2, 0.1], [0.3, 1.5, -0.1], [0.0, 0.4, 1.2]]
            ),
            "demand": jnp.array([0.5, -0.3, 0.8]),
            "gain": jnp.array([2.0, 3.0, 4.0]),
        }
    )
    _, _, flat_y, _ = compiled(
        0.0, model.x.build({}), model.xd.build({}), values, model.p.build({})
    )
    result = model.y.read(flat_y)
    for name, expected in eager.items():
        np.testing.assert_allclose(
            np.asarray(result[name]).reshape(expected.shape), expected
        )


def test_indi_solve_stack_and_hadamard_jacobians_match() -> None:
    """CasADi and JAX preserve the same derivatives for the INDI workload."""
    import casadi as ca
    import jax
    import jax.numpy as jnp

    casadi_model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(IndiSystem.build("Root")),
            target=targets.casadi,
        )
    )
    jax_model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(IndiSystem.build("Root")),
            target=targets.jax,
        )
    )
    values = {
        "Root::effectiveness": np.array(
            [[2.0, -0.2, 0.1], [0.3, 1.5, -0.1], [0.0, 0.4, 1.2]]
        ),
        "Root::demand": np.array([0.5, -0.3, 0.8]),
        "Root::gain": np.array([2.0, 3.0, 4.0]),
    }
    flat_u = np.asarray(casadi_model.u.build(values), dtype=np.float64).reshape(-1)

    symbolic_u = ca.SX.sym("u", casadi_model.n_u)
    symbolic_y = casadi_model.continuous_fn(
        0.0,
        casadi_model.x.build(),
        casadi_model.xd.build(),
        symbolic_u,
        casadi_model.p.build(),
    )[2]
    casadi_jacobian = ca.Function(
        "indi_jacobian",
        [symbolic_u],
        [ca.jacobian(symbolic_y, symbolic_u)],
    )(flat_u)

    def jax_output(input_vector: object) -> object:
        return jax_model.continuous_fn(
            0.0,
            jax_model.x.build(),
            jax_model.xd.build(),
            input_vector,
            jax_model.p.build(),
        )[2]

    jax_jacobian = jax.jacfwd(jax_output)(jnp.asarray(flat_u))
    np.testing.assert_allclose(
        np.asarray(casadi_jacobian),
        np.asarray(jax_jacobian),
        rtol=1e-10,
        atol=1e-11,
    )


def test_solve_rejects_invalid_shapes_during_declaration() -> None:
    @fr.block
    def InvalidSolve():
        matrix = fr.input("matrix", (2, 3))
        rhs = fr.input("rhs", (3,))
        fr.output("result", fr.math.solve(matrix, rhs))

    @fr.system
    def InvalidSystem():
        InvalidSolve("invalid")

    with pytest.raises(ValueError, match="A must be square"):
        InvalidSystem.build("Root")


def test_typed_matrix_index_shapes() -> None:
    @fr.block
    def Indexing():
        matrix = fr.input("matrix", (3, 4))
        fr.output("scalar", matrix[1, 2])
        fr.output("row", matrix[-1])
        fr.output("column", matrix[:, 1])
        fr.output("row_slice", matrix[1, 1:4:2])
        fr.output("matrix_slice", matrix[::-1, 1:])

    @fr.system
    def System():
        matrix = fr.input("matrix", (3, 4))
        block = Indexing("indexing")
        matrix >> block.matrix
        fr.export(
            scalar=block.scalar,
            row=block.row,
            column=block.column,
            row_slice=block.row_slice,
            matrix_slice=block.matrix_slice,
        )

    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(System.build("Root")),
            target=targets.numpy,
        )
    )
    assert model.y.info("scalar").dim == (1,)
    assert model.y.info("row").dim == (4,)
    assert model.y.info("column").dim == (3,)
    assert model.y.info("row_slice").dim == (2,)
    assert model.y.info("matrix_slice").dim == (3, 3)


def test_capability_error_reports_backend_operation_and_path() -> None:
    @fr.block
    def Unsupported():
        value = fr.input("value", (3,))
        fr.output("index", fr.math.argmax(value))

    @fr.system
    def System():
        value = fr.input("value", (3,))
        block = Unsupported("unsupported")
        value >> block.value
        fr.export(index=block.index)

    with pytest.raises(BackendCapabilityError) as captured:
        runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(System.build("Root")),
                target=targets.casadi,
            )
        )
    assert captured.value.code == "flyruler.codegen.backend_capability"
    assert captured.value.backend == "casadi"
    assert captured.value.operation == "argmax"
    assert captured.value.path == "Root.unsupported::index"
