"""Regression tests for block-local expression sharing in generated modules."""

from __future__ import annotations

from typing import Literal

import casadi as ca
import fly_ruler_core as core
import jax
import jax.numpy as jnp
import numpy as np
from fly_ruler_core import api as fr
from fly_ruler_core import runtime, targets
from fly_ruler_core.artifacts import ArtifactFile
from fly_ruler_core.targets import _BuiltinTarget

type BuiltinTarget = (
    _BuiltinTarget[Literal["numpy"]]
    | _BuiltinTarget[Literal["casadi"]]
    | _BuiltinTarget[Literal["jax"]]
)


@fr.block
def SharedExpressionBlock() -> None:
    value = fr.input("value", (1,))
    shared = fr.math.sin(value) + value * value
    # Rebuilding the same expression deliberately gives it different authoring
    # IDs. Stable semantic CSE must still share it with ``shared``.
    rebuilt = fr.math.sin(value) + value * value
    fr.output("shared", shared)
    fr.output("squared", shared * shared)
    fr.output("rebuilt", rebuilt)


@fr.system
def SharedExpressionSystem() -> None:
    value = fr.input("value", (1,))
    block = SharedExpressionBlock("shared")
    value >> block.value
    fr.export(shared=block.shared, squared=block.squared, rebuilt=block.rebuilt)


def compile_shared(backend: BuiltinTarget) -> runtime.RuntimeInstance[object]:
    program = core.compiler.prepare(SharedExpressionSystem.build("Root"))
    return runtime.bind(core.compiler.compile(program, target=backend))


def test_cse_preserves_numpy_casadi_and_jax_values_and_derivatives() -> None:
    value = np.array([0.3], dtype=np.float64)
    expected_shared = np.sin(value[0]) + value[0] ** 2
    # Root outputs are packed by complete path: rebuilt, shared, squared.
    expected = np.array([expected_shared, expected_shared, expected_shared**2])

    models = {
        name: compile_shared(backend)
        for name, backend in (
            ("numpy", targets.numpy),
            ("casadi", targets.casadi),
            ("jax", targets.jax),
        )
    }
    for model in models.values():
        output = model.continuous_fn(
            0.0,
            model.x.build(),
            model.xd.build(),
            model.u.build({"Root::value": value}),
            model.p.build(),
        )[2]
        np.testing.assert_allclose(
            np.asarray(output, dtype=float).reshape(-1), expected
        )

    jax_model = models["jax"]
    jax_input = jnp.asarray(value)

    def jax_output(u: jax.Array) -> jax.Array:
        return jax_model.continuous_fn(
            0.0,
            jax_model.x.build(),
            jax_model.xd.build(),
            u,
            jax_model.p.build(),
        )[2]

    jax_jacobian = np.asarray(jax.jacfwd(jax_output)(jax_input), dtype=float)
    jax_hessian = np.asarray(
        jax.hessian(lambda u: jax_output(u)[2])(jax_input), dtype=float
    )

    casadi_model = models["casadi"]
    symbolic_u = ca.SX.sym("u", 1)
    symbolic_y = casadi_model.continuous_fn(
        ca.SX(0.0),
        casadi_model.x.build(),
        casadi_model.xd.build(),
        symbolic_u,
        casadi_model.p.build(),
    )[2]
    casadi_derivatives = ca.Function(
        "shared_expression_derivatives",
        [symbolic_u],
        [ca.jacobian(symbolic_y, symbolic_u), ca.hessian(symbolic_y[2], symbolic_u)[0]],
    )
    casadi_jacobian, casadi_hessian = casadi_derivatives(value)
    np.testing.assert_allclose(jax_jacobian, np.asarray(casadi_jacobian), atol=1e-12)
    np.testing.assert_allclose(jax_hessian, np.asarray(casadi_hessian), atol=1e-12)


def test_cse_does_not_merge_different_signal_paths() -> None:
    @fr.block
    def DistinctInputs() -> None:
        left = fr.input("left", (1,))
        right = fr.input("right", (1,))
        fr.output("left_sin", fr.math.sin(left))
        fr.output("right_sin", fr.math.sin(right))

    @fr.system
    def DistinctSystem() -> None:
        left = fr.input("left", (1,))
        right = fr.input("right", (1,))
        block = DistinctInputs("distinct")
        left >> block.left
        right >> block.right
        fr.export(left_sin=block.left_sin, right_sin=block.right_sin)

    builder = DistinctSystem.build("Root")
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(builder),
            target=targets.jax,
        )
    )
    source = model.artifact.file(ArtifactFile.BACKEND_SOURCE).read_text(
        encoding="utf-8"
    )
    full_block = source.split("def _block_Root_distinct__phase2", 1)[1].split(
        "def _block_Root_distinct_final__phase2", 1
    )[0]
    assert full_block.count("jnp.sin(") == 2
