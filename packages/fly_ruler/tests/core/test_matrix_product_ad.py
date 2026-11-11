"""矩阵表达、查询依赖 AD 与可搬迁持久化的端到端回归。"""

from __future__ import annotations

import json
import os
import subprocess
import sys

import casadi as ca
import fly_ruler_core as core
import jax
import jax.numpy as jnp
import numpy as np
import pytest
from fly_ruler_core import api as fr
from fly_ruler_core import runtime, targets

from .codegen.compiler_support import compile_c
from .scenarios import (
    make_matrix_product_system,
    matrix_product_formula,
    matrix_product_reference,
)


@pytest.mark.parametrize("table", [False, True])
@pytest.mark.parametrize("symbol", ["SX", "MX"])
def test_values_jacobian_jvp_vjp_hvp_and_native_c(table, symbol, tmp_path):
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(make_matrix_product_system(table)),
            target=targets.casadi,
        )
    )
    z = ca.SX.sym("z", model.n_u) if symbol == "SX" else ca.MX.sym("z", model.n_u)
    y = model.continuous_fn(0.0, [], [], z, []).y
    v = ca.DM(np.linspace(-0.3, 0.5, model.n_u))
    w = ca.DM([0.2, -0.5, 0.7, -0.1])
    outputs = [
        y,
        ca.jacobian(y, z),
        ca.jtimes(y, z, v),
        ca.jtimes(y, z, w, True),
        ca.jtimes(ca.gradient(ca.dot(y, y) / 2, z), z, v),
    ]
    evaluate = ca.Function("evaluate", [z], outputs)
    evaluate.save(str(tmp_path / "function.casadi"))
    restored = ca.Function.load(str(tmp_path / "function.casadi"))
    generator = ca.CodeGenerator("derivatives.c")
    generator.add(evaluate)
    generator.generate(str(tmp_path) + "/")
    library = compile_c(
        tmp_path, [tmp_path / "derivatives.c"], name="derivatives"
    ).library
    native = ca.external("evaluate", str(library))
    points = (
        [
            [q, r, 0.4, -0.2, 0.7]
            for q, r in (
                (-1.4, 1.8),
                (0.2 - 1e-6, 0.7 - 1e-6),
                (0.2, 0.7),
                (0.2 + 1e-6, 0.7 + 1e-6),
                (0.8, 1.1),
            )
        ]
        if table
        else [[0, 1e-20, -0.5, 2.0, 0.7, 0.4, -0.2, 0.7]]
    )
    for point in points:
        s = ca.SX.sym("reference", model.n_u)
        ref_y = matrix_product_reference(s, table, point)
        reference = ca.Function(
            "reference",
            [s],
            [
                ref_y,
                ca.jacobian(ref_y, s),
                ca.jtimes(ref_y, s, v),
                ca.jtimes(ref_y, s, w, True),
                ca.jtimes(ca.gradient(ca.dot(ref_y, ref_y) / 2, s), s, v),
            ],
        )
        for actual in (evaluate, restored, native):
            for a, b in zip(actual(point), reference(point), strict=True):
                np.testing.assert_allclose(a, b, rtol=2e-11, atol=2e-11)


def test_jax_transformations_preserve_values_and_x_derivatives():
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(make_matrix_product_system()),
            target=targets.jax,
        )
    )

    def value(z):
        return model.continuous_fn(0.0, jnp.zeros(0), jnp.zeros(0), z, jnp.zeros(0)).y

    def reference(z):
        return matrix_product_formula(z[:5], z[5:], lambda *args: jnp.stack(args))

    point = jnp.array([0, 1e-20, -0.5, 2.0, 0.7, 0.4, -0.2, 0.7])
    v = jnp.linspace(-0.3, 0.5, 8)
    for fn in (
        jax.jit,
        jax.jacfwd,
        jax.jacrev,
        lambda f: jax.hessian(lambda z: jnp.sum(f(z) ** 2)),
    ):
        np.testing.assert_allclose(fn(value)(point), fn(reference)(point), atol=1e-12)
    np.testing.assert_allclose(
        jax.jvp(value, (point,), (v,))[1], jax.jvp(reference, (point,), (v,))[1]
    )
    np.testing.assert_allclose(
        jax.vjp(value, point)[1](jnp.ones(4))[0],
        jax.vjp(reference, point)[1](jnp.ones(4))[0],
    )


@pytest.mark.parametrize(
    "target",
    [targets.numpy, targets.jax, targets.casadi, targets.NativeTarget()],
)
def test_matrix_table_values_and_save_load(target, tmp_path):
    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(),
        core.CompileOptions(),
        core.OperationContext(),
    )
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                make_matrix_product_system(True),
                settings=compiler_settings,
                context=compiler_context,
            ),
            target=target,
            options=compiler_options,
            context=compiler_context,
        )
    )
    saved = core.artifacts.save(model.target_program, output_dir=tmp_path / "bundle")
    restored = runtime.bind(saved)
    for point in ([0.2, 0.7, 0.4, -0.2, 0.7], [-2, 2, -0.1, 0.5, 0.9]):
        z = ca.SX.sym("z", 5)
        expected = ca.Function(
            "reference", [z], [matrix_product_reference(z, True, point)]
        )(point)
        for candidate in (model, restored):
            actual = candidate.continuous_fn(
                0.0,
                candidate.x.build(),
                candidate.xd.build(),
                np.array(point),
                candidate.p.default(),
            ).y
            np.testing.assert_allclose(
                candidate.to_numpy(actual).reshape(-1),
                np.asarray(expected).reshape(-1),
                atol=1e-12,
            )


def test_large_matrix_uses_payload_and_loads_in_new_process(tmp_path):
    n = 1500

    @fr.block
    def Large():
        x = fr.input("x", n)
        matrix = fr.math.matrix(np.eye(n), sparse=True)
        fr.output("value", matrix @ x)

    @fr.system
    def System():
        x = fr.input("x", n)
        block = Large("product")
        x >> block.x
        fr.export(value=block.value)

    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(),
        core.CompileOptions(),
        core.OperationContext(),
    )
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                System.build("Root"),
                settings=compiler_settings,
                context=compiler_context,
            ),
            target=targets.numpy,
            options=compiler_options,
            context=compiler_context,
        )
    )
    saved = core.artifacts.save(model.target_program, output_dir=tmp_path / "bundle")
    resources = model.program.plan.resources
    assert (
        next(iter(resources.values()))["data"]["columns"]["__flyruler_payload__"]
        == "external_array"
    )
    code = """
from fly_ruler_core import runtime
from fly_ruler_core import targets
import fly_ruler_core as core
from fly_ruler_core import api as fr
import numpy as np, sys

m = runtime.bind(sys.argv[1])
r = m.continuous_fn(
    0.0, m.x.build(), m.xd.build(), np.arange(m.n_u, dtype=float), m.p.default()
)
np.testing.assert_allclose(r.y, np.arange(m.n_u))
"""
    subprocess.run(
        [sys.executable, "-c", code, str(saved)],
        cwd=tmp_path,
        env=os.environ.copy(),
        check=True,
    )
    assert len(json.dumps(resources)) < 2000


def test_jax_table_query_dependency_and_hvp():
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(make_matrix_product_system(True)),
            target=targets.jax,
        )
    )

    def value(z):
        return model.continuous_fn(0.0, jnp.zeros(0), jnp.zeros(0), z, jnp.zeros(0)).y

    for point in (
        [0.4, 0.9, 0.4, -0.2, 0.7],
        [-1.4, 1.8, 0.4, -0.2, 0.7],
        [0.2, 0.7, 0.4, -0.2, 0.7],
    ):
        z = ca.SX.sym("z", 5)
        ref = matrix_product_reference(z, True, point)
        reference = ca.Function(
            "reference",
            [z],
            [ref, ca.jacobian(ref, z), ca.hessian(ca.dot(ref, ref) / 2, z)[0]],
        )
        expected = reference(point)
        q = jnp.array(point)
        np.testing.assert_allclose(
            jax.jit(value)(q), np.array(expected[0]).reshape(-1), atol=1e-12
        )
        np.testing.assert_allclose(jax.jacfwd(value)(q), expected[1], atol=1e-12)
        np.testing.assert_allclose(jax.jacrev(value)(q), expected[1], atol=1e-12)
        np.testing.assert_allclose(
            jax.hessian(lambda z: jnp.sum(value(z) ** 2) / 2)(q),
            expected[2],
            atol=1e-11,
        )


@pytest.mark.parametrize(
    "target", [targets.jax, targets.casadi, targets.NativeTarget()]
)
def test_public_system_jacobian_through_matrix_table(target):
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(make_matrix_product_system(True, query=True)),
            target=target,
        )
    )
    point = np.array([0.4, 0.9, 0.4, -0.2, 0.7])
    result = model.continuous_fn(
        0.0, model.x.build(), model.xd.build(), point, model.p.default()
    )
    observed = model.observe_fn(
        0.0, model.x.build(), model.xd.build(), point, model.p.default()
    )
    np.testing.assert_allclose(model.to_numpy(observed), model.to_numpy(result.y))
    gain = model.y.read(result.y, by="path")["Root::gain"]
    z = ca.SX.sym("z", 5)
    value = matrix_product_reference(z, True, point)
    reference = ca.Function("reference", [z], [ca.jacobian(value, z)])
    np.testing.assert_allclose(model.to_numpy(gain), reference(point), atol=1e-12)
