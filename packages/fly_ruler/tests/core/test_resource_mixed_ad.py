"""Public table -> system Jacobian -> outer AD regressions, including C codegen."""

from __future__ import annotations

from itertools import permutations

import casadi as ca
import fly_ruler_core as core
import numpy as np
import pytest
from fly_ruler_core import api as fr
from fly_ruler_core import runtime, targets
from fly_ruler_core.model.declaration import ModelDeclaration


def _definition(grids: list[np.ndarray], values: np.ndarray) -> ModelDeclaration:
    @fr.block
    def Lookup():
        coords = fr.input("coords", len(grids))
        table = fr.resource.interpolator("loads", grids, values)
        fr.output("load", table(*[coords[i] for i in range(len(grids))]))

    @fr.system
    def System():
        coords = fr.input("coords", len(grids))
        lookup = Lookup("lookup")
        coords >> lookup.coords
        gain = fr.jacobian(output=lookup.load, wrt=lookup.coords)
        fr.export(load=lookup.load, gain=gain)

    return System.build("Root")


def _table():
    grids = [
        np.array([-1.0, -0.1, 1.3]),
        np.array([-0.8, 0.2, 1.1]),
        np.array([-2.0, 0.1, 0.9]),
    ]
    a, b, c = np.meshgrid(*grids, indexing="ij")
    # Deliberately non-global-multilinear data: adjacent cells have different slopes.
    values = np.stack(
        [a * a * b + b * c * c + a * b * c, 2 * a * c + a * b * b * c], axis=-1
    )
    return grids, values


def _reference(grids, values):
    z = ca.MX.sym("z", len(grids))
    outputs = [
        ca.interpolant(f"ref_{i}", "linear", grids, values[..., i].flatten(order="F"))(
            z
        )
        for i in range(values.shape[-1])
    ]
    value = ca.vertcat(*outputs)
    return ca.Function("reference", [z], [value, ca.jacobian(value, z)])


@pytest.mark.parametrize("order", list(permutations(range(3))))
@pytest.mark.parametrize("symbol", ["SX", "MX"])
def test_public_nested_ad_matches_independent_cell_derivative(order, symbol):
    grids, values = _table()
    grids = [grids[i] for i in order]
    values = np.transpose(values, (*order, 3))
    model = runtime.bind(
        core.compiler.compile(core.compiler.prepare(_definition(grids, values)))
    )
    z = ca.SX.sym("z", 3) if symbol == "SX" else ca.MX.sym("z", 3)
    result = (
        model.continuous_fn(0.0, np.zeros(0), np.zeros(0), z, np.zeros(0))
        if symbol == "SX"
        else model.mx.continuous_fn(0.0, np.zeros(0), np.zeros(0), z, np.zeros(0))
    )
    named = model.y.read(result.y, by="path")
    gain = named["Root::gain"]
    evaluate = ca.Function(
        "evaluate", [z], [named["Root::load"], gain, ca.jacobian(ca.vec(gain), z)]
    )
    reference = _reference(grids, values)
    # Interior, both sides of a knot, exact knots (right cell), and extrapolation.
    points = [
        [0.3, 0.4, 0.5],
        [-0.10001, 0.19999, 0.09999],
        [-0.09999, 0.20001, 0.10001],
        [-0.1, 0.2, 0.1],
        [-1.4, 1.5, 1.3],
    ]
    for original in points:
        point = np.array(original)[list(order)]
        load, jac, mixed = evaluate(point)
        old_load, old_jac = reference(point)
        np.testing.assert_allclose(load, old_load, rtol=1e-12, atol=1e-12)
        np.testing.assert_allclose(jac, old_jac, rtol=1e-12, atol=1e-12)
        h = 1e-6
        expected = np.empty((6, 3))
        for axis in range(3):
            step = np.eye(3)[axis] * h
            # Forward at a knot, central otherwise; never cross a cell boundary.
            if any(point[axis] == node for node in grids[axis][1:-1]):
                difference = (reference(point + step)[1] - old_jac) / h
            else:
                difference = (
                    reference(point + step)[1] - reference(point - step)[1]
                ) / (2 * h)
            expected[:, axis] = np.asarray(difference).reshape(-1, order="F")
        np.testing.assert_allclose(mixed, expected, rtol=1e-7, atol=2e-9)


def test_bilinear_minimum_has_nonzero_mixed_derivative():
    grids = [np.array([-1.0, 1.0])] * 2
    values = np.array([[1.0, -1.0], [-1.0, 1.0]])[..., None]
    model = runtime.bind(
        core.compiler.compile(core.compiler.prepare(_definition(grids, values)))
    )
    z = ca.MX.sym("z", 2)
    result = model.mx.continuous_fn(0.0, [], [], z, [])
    gain = model.y.read(result.y, by="path")["Root::gain"]
    f = ca.Function("mixed", [z], [ca.jacobian(ca.vec(gain), z)])
    np.testing.assert_allclose(f([0.2, 0.3]), [[0.0, 1.0], [1.0, 0.0]], atol=1e-12)


def test_trilinear_third_derivative_and_generated_c(tmp_path):
    grids = [np.array([-1.0, 1.0])] * 3
    a, b, c = np.meshgrid(*grids, indexing="ij")
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(_definition(grids, (a * b * c)[..., None]))
        )
    )
    z = ca.MX.sym("z", 3)
    gain = model.y.read(model.mx.continuous_fn(0.0, [], [], z, []).y, by="path")[
        "Root::gain"
    ]
    hessian = ca.jacobian(ca.vec(gain), z)
    third = ca.jacobian(ca.vec(hessian), z)
    f = ca.Function("third", [z], [hessian, third])
    # The derivatives themselves must survive native C generation, not merely
    # a numerical perturbation of a native model's first derivative output.
    # jit compiles the exact outer-AD graph to C using CasADi's shell compiler.
    native = ca.Function(
        "third_native",
        [z],
        [hessian, third],
        {"jit": True, "jit_options": {"directory": str(tmp_path) + "/"}},
    )
    expected_hessian = [[0.0, 0.4, 0.3], [0.4, 0.0, 0.2], [0.3, 0.2, 0.0]]
    expected_third = np.zeros((9, 3))
    for i, j, k in permutations(range(3)):
        expected_third[i + 3 * j, k] = 1.0
    for evaluate in (f, native, ca.Function.deserialize(f.serialize())):
        h, t = evaluate([0.2, 0.3, 0.4])
        np.testing.assert_allclose(h, expected_hessian, atol=1e-12)
        np.testing.assert_allclose(t, expected_third, atol=1e-12)


def test_native_scalar_and_batch_preserve_values_and_first_effectiveness(tmp_path):
    grids, values = _table()
    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(),
        core.CompileOptions(),
        core.OperationContext(),
    )
    scalar = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                _definition(grids, values),
                settings=compiler_settings,
                context=compiler_context,
            ),
            target=targets.NativeTarget(),
            options=compiler_options,
            context=compiler_context,
        )
    )
    batch = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                _definition(grids, values),
                settings=compiler_settings,
                context=compiler_context,
            ),
            target=targets.NativeBatchTarget(batch_size=4, num_threads=1),
            options=compiler_options,
            context=compiler_context,
        )
    )
    points = np.array(
        [
            [0.3, 0.4, 0.5],
            [-0.1, 0.2, 0.1],
            [-1.4, 1.5, 1.3],
            [-0.10001, 0.19999, 0.09999],
        ]
    )
    reference = _reference(grids, values)
    result = batch.continuous_fn(
        0.0, batch.x.build(), batch.xd.build(), points, batch.p.build()
    )
    named = batch.y.read(result.y, by="path")
    for row, point in enumerate(points):
        expected_value, expected_gain = reference(point)
        actual = scalar.y.read(
            scalar.continuous_fn(0.0, [], [], point, []).y, by="path"
        )
        for key, expected in [("load", expected_value), ("gain", expected_gain)]:
            np.testing.assert_allclose(
                actual["Root::" + key].reshape(expected.shape), expected, atol=1e-12
            )
            np.testing.assert_allclose(
                named["Root::" + key][row].reshape(expected.shape), expected, atol=1e-12
            )


@pytest.mark.parametrize("backend", ["jax"])
def test_other_ad_backends_share_mixed_derivative_semantics(backend):
    grids = [np.array([-1.0, 1.0])] * 2
    values = np.array([[1.0, -1.0], [-1.0, 1.0]])[..., None]
    if backend == "jax":
        jax = pytest.importorskip("jax")
        import jax.numpy as jnp

        model = runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(_definition(grids, values)),
                target=targets.jax,
            )
        )

        def evaluate(z):
            return model.y.read(
                model.continuous_fn(0.0, jnp.zeros(0), jnp.zeros(0), z, jnp.zeros(0)).y,
                by="path",
            )["Root::gain"].reshape(-1)

        mixed = jax.jacfwd(evaluate)(jnp.array([0.2, 0.3]))
    np.testing.assert_allclose(mixed, [[0.0, 1.0], [1.0, 0.0]], atol=1e-12)


def test_cached_resource_model_restores_mixed_ad(tmp_path):
    grids = [np.array([-1.0, 1.0])] * 2
    values = np.array([[1.0, -1.0], [-1.0, 1.0]])[..., None]
    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(),
        core.CompileOptions(),
        core.OperationContext(store=tmp_path),
    )
    first = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                _definition(grids, values),
                settings=compiler_settings,
                context=compiler_context,
            ),
            options=compiler_options,
            context=compiler_context,
        )
    )
    hit = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                _definition(grids, values),
                settings=compiler_settings,
                context=compiler_context,
            ),
            options=compiler_options,
            context=compiler_context,
        )
    )
    assert hit.artifact is not None and hit.artifact.cache_hit
    assert first.artifact is not None
    restored = runtime.bind(first.artifact.path)
    for model in (hit, restored):
        z = ca.MX.sym("z", 2)
        result = model.mx.continuous_fn(0.0, [], [], z, [])
        gain = model.y.read(result.y, by="path")["Root::gain"]
        mixed = ca.Function("cached_mixed", [z], [ca.jacobian(ca.vec(gain), z)])
        np.testing.assert_allclose(
            mixed([0.2, 0.3]), [[0.0, 1.0], [1.0, 0.0]], atol=1e-12
        )
