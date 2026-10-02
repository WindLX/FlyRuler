"""Regression tests for block-local expression sharing in generated modules."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import casadi as ca
import fly_ruler_core as fr
import jax
import jax.numpy as jnp
import numpy as np
import pytest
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


def compile_shared(
    backend: BuiltinTarget,
    *,
    artifact_dir: Path | None = None,
) -> fr.CompiledModel[object]:
    builder = SharedExpressionSystem.build("Root")
    if not isinstance(builder, fr.PyIrBuilder):
        raise TypeError("expected top-level shared-expression builder")
    return fr.Compiler(
        fr.CompilerSpec(
            cache_policy="off" if artifact_dir is None else "reuse",
            artifact_dir=artifact_dir or Path("build/flyruler"),
        )
    ).compile(builder, target=backend)


@pytest.mark.parametrize(
    ("backend", "spelling"),
    (
        (fr.targets.numpy, "np.sin("),
        (fr.targets.casadi, "ca.sin("),
        (fr.targets.jax, "jnp.sin("),
    ),
)
def test_shared_expression_is_emitted_once_per_block_phase(
    backend: BuiltinTarget, spelling: str
) -> None:
    model = compile_shared(backend)
    source = model.inspect.sources[model.backend.name]
    full_block = source.split("def _block_Root_shared__phase2", 1)[1].split(
        "def _block_Root_shared_final__phase2", 1
    )[0]

    assert full_block.count(spelling) == 1
    assert max(map(len, source.splitlines())) < 500
    assert 'result["shared"] = _e' in source
    assert 'result["squared"] = _e' in source
    assert 'result["rebuilt"] = _e' in source


def test_expression_program_source_is_stable_across_artifact_restore(
    tmp_path: Path,
) -> None:
    cold = compile_shared(fr.targets.numpy, artifact_dir=tmp_path)
    warm = compile_shared(fr.targets.numpy, artifact_dir=tmp_path)

    assert cold.artifact is not None
    assert warm.artifact is not None
    assert not cold.artifact.cache_hit
    assert warm.artifact.cache_hit
    assert (
        cold.inspect.sources[cold.backend.name]
        == warm.inspect.sources[warm.backend.name]
    )


def test_cse_preserves_numpy_casadi_and_jax_values_and_derivatives() -> None:
    value = np.array([0.3], dtype=np.float64)
    expected_shared = np.sin(value[0]) + value[0] ** 2
    # Root outputs are packed by complete path: rebuilt, shared, squared.
    expected = np.array([expected_shared, expected_shared, expected_shared**2])

    models = {
        name: compile_shared(backend)
        for name, backend in (
            ("numpy", fr.targets.numpy),
            ("casadi", fr.targets.casadi),
            ("jax", fr.targets.jax),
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
    model = fr.Compiler(fr.CompilerSpec(cache_policy="off")).compile(
        builder, target=fr.targets.jax
    )
    source = model.inspect.sources[model.backend.name]
    full_block = source.split("def _block_Root_distinct__phase2", 1)[1].split(
        "def _block_Root_distinct_final__phase2", 1
    )[0]
    assert full_block.count("jnp.sin(") == 2
