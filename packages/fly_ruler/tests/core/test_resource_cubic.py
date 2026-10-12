"""公开 cubic 资源：解析基准、C²、嵌套 AD 与产物恢复。"""

from itertools import permutations, product
from math import prod

import casadi as ca
import fly_ruler_core as fr
import numpy as np
import pytest
from scipy.interpolate import CubicSpline


def definition(grids, values, *, gain=True):
    @fr.block
    def Lookup():
        z = fr.input("z", len(grids))
        table = fr.resource.interpolator("table", grids, values, method="cubic")
        fr.output("value", table(*[z[i] for i in range(len(grids))]))

    @fr.system
    def System():
        z = fr.input("z", len(grids))
        lookup = Lookup("lookup")
        z >> lookup.z
        fr.export(value=lookup.value)
        if gain:
            fr.export(gain=fr.jacobian(output=lookup.value, wrt=lookup.z))

    return System.build("Root")


def grids_for(dimension):
    nodes = [
        [-0.9, -0.35, 0.1, 0.6, 1.25],
        [-0.9, -0.6, -0.35, 0.1, 0.6, 1.25],
        [-0.9, -0.35, 0.6, 1.25],
        [-0.9, -0.55, -0.35, 0.1, 0.3, 0.6, 1.25],
    ]
    return [np.asarray(nodes[axis]) + axis * 0.13 for axis in range(dimension)]


def polynomial(z):
    a = np.asarray(z)
    weights = np.arange(1, a.size + 1)
    v = np.array(
        [
            np.sum(weights * a**3) + np.prod(a),
            np.sum((weights + 1) * a**2) + 2 * np.prod(a),
        ]
    )
    if a.size >= 2:
        v[0] += a[0] ** 2 * a[1] + 2 * a[0] * a[1] ** 2
    return v


def analytic(z):
    z = np.asarray(z)
    d = z.size
    value = polynomial(z)
    gradient = np.empty((2, d))
    hessian = np.empty((2, d, d))
    for i in range(d):
        other = prod(z[k] for k in range(d) if k != i)
        gradient[:, i] = [
            3 * (i + 1) * z[i] ** 2 + other,
            2 * (i + 2) * z[i] + 2 * other,
        ]
        for j in range(d):
            hessian[:, i, j] = (
                [6 * (i + 1) * z[i], 2 * (i + 2)]
                if i == j
                else [
                    prod(z[k] for k in range(d) if k not in (i, j)),
                    2 * prod(z[k] for k in range(d) if k not in (i, j)),
                ]
            )
    if d >= 2:
        x, y = z[:2]
        gradient[0, :2] += [2 * x * y + 2 * y * y, x * x + 4 * x * y]
        hessian[0, :2, :2] += np.array([[2 * y, 2 * x + 4 * y], [2 * x + 4 * y, 4 * x]])
    return value, gradient, hessian


def values_for(grids):
    mesh = np.stack(np.meshgrid(*grids, indexing="ij"), axis=-1)
    weights = np.arange(1, len(grids) + 1)
    first = np.sum(mesh**3 * weights, axis=-1) + np.prod(mesh, axis=-1)
    if len(grids) >= 2:
        first += mesh[..., 0] ** 2 * mesh[..., 1] + 2 * mesh[..., 0] * mesh[..., 1] ** 2
    return np.stack(
        [first, np.sum(mesh**2 * (weights + 1), axis=-1) + 2 * np.prod(mesh, axis=-1)],
        axis=-1,
    )


def casadi_evaluator(model, d, symbol="SX"):
    z = ca.SX.sym("z", d) if symbol == "SX" else ca.MX.sym("z", d)
    view = model if symbol == "SX" else model.mx
    named = view.y.read(view.continuous_fn(0.0, [], [], z, []).y, by="path")
    jac = named["Root::gain"]
    return ca.Function(
        "evaluate", [z], [named["Root::value"], jac, ca.jacobian(ca.vec(jac), z)]
    )


@pytest.mark.parametrize("d", [1, 2, 3, 4])
@pytest.mark.parametrize("symbol", ["SX", "MX"])
def test_analytic_polynomial_public_nested_ad(d, symbol):
    grids = grids_for(d)
    model = fr.Compiler(fr.CompilerSpec(cache_policy="off")).compile(
        definition(grids, values_for(grids))
    )
    evaluate = casadi_evaluator(model, d, symbol)
    points = [
        np.arange(d) * 0.13 + 0.3,
        np.arange(d) * 0.13 - 1.1,
        np.arange(d) * 0.13 + 1.5,
        np.array([g[2] for g in grids]),
    ]
    for point in points:
        value, jac, hess = evaluate(point)
        v, j, h = analytic(point)
        np.testing.assert_allclose(np.asarray(value).ravel(), v, rtol=1e-10, atol=1e-10)
        np.testing.assert_allclose(jac, j, rtol=1e-10, atol=1e-10)
        np.testing.assert_allclose(
            hess, h.reshape(2 * d, d, order="F"), rtol=1e-9, atol=1e-9
        )


@pytest.mark.parametrize("backend", ["numpy", "casadi", "jax", "torch"])
def test_four_node_quadratic_all_backends(backend):
    if backend in ("jax", "torch"):
        pytest.importorskip(backend)
    grids = [np.arange(4, dtype=float)]
    target = (
        fr.targets.TorchTarget(dtype="float64")
        if backend == "torch"
        else {
            "numpy": fr.targets.numpy,
            "casadi": fr.targets.casadi,
            "jax": fr.targets.jax,
        }[backend]
    )
    model = fr.Compiler(fr.CompilerSpec(cache_policy="off")).compile(
        definition(grids, np.arange(4, dtype=float) ** 2, gain=backend != "numpy"),
        target=target,
    )
    if backend == "jax":
        import jax
        import jax.numpy as jnp

        def evaluate(z):
            y = model.continuous_fn(0.0, jnp.zeros(0), jnp.zeros(0), z, jnp.zeros(0)).y
            return model.y.read(y, by="path")["Root::gain"]

        np.testing.assert_allclose(jax.jit(jax.jacfwd(evaluate))(jnp.array([0.5])), 2.0)
    elif backend == "torch":
        import torch

        def evaluate(z):
            e = torch.zeros(0, dtype=torch.float64)
            y = model.continuous_fn(0.0, e, e, z, e).y
            return model.y.read(y, by="path")["Root::gain"]

        np.testing.assert_allclose(
            torch.func.jacrev(evaluate)(
                torch.tensor([0.5], dtype=torch.float64)
            ).detach(),
            2.0,
        )
    elif backend == "casadi":
        z = ca.SX.sym("z")
        gain = model.y.read(model.continuous_fn(0.0, [], [], z, []).y, by="path")[
            "Root::gain"
        ]
        np.testing.assert_allclose(
            ca.Function("second", [z], [ca.jacobian(gain, z)])(0.5), 2.0
        )
    result = model.continuous_fn(
        0.0,
        model.x.build(),
        model.xd.build(),
        model.u.build({"Root::z": [0.5]}),
        model.p.build(),
    )
    named = model.y.read(result.y, by="path")
    np.testing.assert_allclose(model.to_numpy(named["Root::value"]), 0.25, atol=1e-12)
    if backend != "numpy":
        np.testing.assert_allclose(model.to_numpy(named["Root::gain"]), 1.0, atol=1e-12)


@pytest.mark.parametrize("d", [2, 3, 4])
@pytest.mark.parametrize("backend", ["numpy", "jax", "torch", "torch_cuda"])
def test_array_backends_multioutput_and_nested_ad(d, backend):
    if backend == "jax":
        pytest.importorskip("jax")
    elif backend.startswith("torch"):
        torch = pytest.importorskip("torch")
        if backend == "torch_cuda" and not torch.cuda.is_available():
            pytest.skip("CUDA is not available")
    grids = grids_for(d)
    target = (
        fr.targets.TorchTarget(
            dtype="float64", device="cuda" if backend == "torch_cuda" else "cpu"
        )
        if backend.startswith("torch")
        else {
            "numpy": fr.targets.numpy,
            "jax": fr.targets.jax,
        }[backend]
    )
    model = fr.Compiler(fr.CompilerSpec(cache_policy="off")).compile(
        definition(grids, values_for(grids), gain=backend != "numpy"), target=target
    )
    point = np.arange(d) * 0.13 + 0.3
    v, j, h = analytic(point)
    if backend == "jax":
        import jax
        import jax.numpy as jnp

        def evaluate(z):
            e = jnp.zeros(0)
            y = model.continuous_fn(0.0, e, e, z, e).y
            return model.y.read(y, by="path")["Root::gain"]

        z = jnp.array(point)
        np.testing.assert_allclose(jax.jit(jax.jacfwd(evaluate))(z), h, atol=1e-9)
        direction = jnp.arange(1.0, d + 1.0)
        np.testing.assert_allclose(
            jax.jvp(evaluate, (z,), (direction,))[1],
            h @ np.asarray(direction),
            atol=1e-9,
        )
        np.testing.assert_allclose(
            jax.jit(jax.vmap(evaluate))(jnp.stack([z, z])), np.stack([j, j]), atol=1e-10
        )
        cotangent = jnp.ones((2, d))
        np.testing.assert_allclose(
            jax.vjp(evaluate, z)[1](cotangent)[0], h.sum(axis=(0, 1)), atol=1e-9
        )
    elif backend.startswith("torch"):
        import torch

        def evaluate(z):
            e = torch.zeros(
                0,
                dtype=torch.float64,
                device="cuda" if backend == "torch_cuda" else "cpu",
            )
            y = model.continuous_fn(0.0, e, e, z, e).y
            return model.y.read(y, by="path")["Root::gain"]

        np.testing.assert_allclose(
            torch.func.jacrev(evaluate)(
                torch.tensor(point, device="cuda" if backend == "torch_cuda" else "cpu")
            )
            .detach()
            .cpu(),
            h,
            atol=1e-9,
        )
    result = model.continuous_fn(
        0.0,
        model.x.build(),
        model.xd.build(),
        model.u.build({"Root::z": point}),
        model.p.build(),
    )
    named = model.y.read(result.y, by="path")
    np.testing.assert_allclose(
        model.to_numpy(named["Root::value"]).ravel(), v, atol=1e-10
    )


def smooth_reference(grids, values, point, orders):
    result = values
    for grid, x, order in zip(grids, point, orders, strict=True):
        result = CubicSpline(
            grid, result, axis=0, bc_type="not-a-knot", extrapolate=True
        )(x, nu=order)
    return result


@pytest.mark.parametrize("d", [1, 2, 3, 4])
def test_nonpolynomial_reference_c2_faces_intersections_and_boundaries(d):
    grids = grids_for(d)
    mesh = np.stack(np.meshgrid(*grids, indexing="ij"), axis=-1)
    values = np.stack(
        [
            np.sin(np.sum(mesh * np.arange(1, d + 1), axis=-1)),
            np.cos(np.prod(mesh, axis=-1)) + mesh[..., 0] * mesh[..., -1] ** 2,
        ],
        axis=-1,
    )
    model = fr.Compiler(fr.CompilerSpec(cache_policy="off")).compile(
        definition(grids, values)
    )
    evaluate = casadi_evaluator(model, d)
    # 全部原节点核对插值；胞内及多轴域外另核对独立 PPoly 参考的导数。
    for indices in product(*[range(len(grid)) for grid in grids]):
        point = np.array([grids[a][index] for a, index in enumerate(indices)])
        np.testing.assert_allclose(
            np.asarray(evaluate(point)[0]).ravel(), values[indices], atol=1e-10
        )
    points = [
        np.arange(d) * 0.13 + 0.3,
        np.array([grid[2] for grid in grids]),
        np.array(
            [
                grid[0] - 0.2 if a % 2 == 0 else grid[-1] + 0.2
                for a, grid in enumerate(grids)
            ]
        ),
    ]
    for point in points:
        v, j, h = evaluate(point)
        np.testing.assert_allclose(
            np.asarray(v).ravel(),
            smooth_reference(grids, values, point, [0] * d),
            atol=1e-10,
        )
        expected_j = np.column_stack(
            [
                smooth_reference(grids, values, point, [int(i == a) for i in range(d)])
                for a in range(d)
            ]
        )
        expected_h = np.stack(
            [
                np.column_stack(
                    [
                        smooth_reference(
                            grids,
                            values,
                            point,
                            [int(i == a) + int(i == b) for i in range(d)],
                        )
                        for b in range(d)
                    ]
                )
                for a in range(d)
            ],
            axis=1,
        )
        np.testing.assert_allclose(j, expected_j, atol=1e-10)
        np.testing.assert_allclose(
            h, expected_h.reshape(2 * d, d, order="F"), atol=1e-9
        )
    for point in product(*grids):
        exact = evaluate(point)
        for direction in [*np.eye(d), np.ones(d), (-1.0) ** np.arange(d)]:
            differences = []
            for epsilon in [1e-4, 1e-6, 1e-8]:
                left = evaluate(np.asarray(point) - epsilon * direction)
                right = evaluate(np.asarray(point) + epsilon * direction)
                differences.append(
                    max(
                        np.max(np.abs(np.asarray(a) - np.asarray(b)))
                        for a, b in [
                            *zip(left, exact, strict=True),
                            *zip(exact, right, strict=True),
                        ]
                    )
                )
            assert differences[-1] < differences[0] * 1e-3
            assert differences[-1] < 1e-5


@pytest.mark.parametrize(
    "grid",
    [
        [0.0, 1.0, 2.0],
        [0.0, 1.0, 1.0, 2.0],
        [3.0, 2.0, 1.0, 0.0],
        [0.0, 1.0, 2.0, np.inf],
        [[0.0, 1.0], [2.0, 3.0]],
    ],
)
def test_invalid_cubic_grid_rejected_at_declaration(grid):
    with pytest.raises(ValueError):
        definition([np.asarray(grid)], np.zeros(np.asarray(grid).size))


@pytest.mark.parametrize("order", list(permutations(range(3))))
def test_axis_permutation_and_matrix_output(order):
    grids = grids_for(3)
    values = values_for(grids)
    matrix = np.stack([values, 2 * values], axis=-1)
    permuted = [grids[a] for a in order]
    model = fr.Compiler(fr.CompilerSpec(cache_policy="off")).compile(
        definition(permuted, np.transpose(matrix, (*order, 3, 4)))
    )
    point = np.arange(3) * 0.13 + 0.3
    result = model.continuous_fn(0.0, [], [], point[list(order)], [])
    actual = model.y.read(result.y, by="path")["Root::value"]
    expected = np.stack([polynomial(point), 2 * polynomial(point)], axis=-1)
    np.testing.assert_allclose(np.asarray(actual).ravel(), expected.ravel(), atol=1e-10)


@pytest.mark.parametrize("symbol", ["SX", "MX"])
def test_public_cubic_keeps_third_and_fourth_mixed_derivatives(symbol):
    # 在胞内验证高阶 AD 可继续组合；这里不要求三阶导数跨 knot 连续。
    grids = grids_for(4)
    model = fr.Compiler(fr.CompilerSpec(cache_policy="off")).compile(
        definition(grids, values_for(grids))
    )
    z = ca.SX.sym("z", 4) if symbol == "SX" else ca.MX.sym("z", 4)
    view = model if symbol == "SX" else model.mx
    value = view.y.read(view.continuous_fn(0.0, [], [], z, []).y, by="path")[
        "Root::value"
    ]
    derivative = value
    for axis in range(3):
        derivative = ca.jtimes(derivative, z, ca.DM.eye(4)[:, axis])
    fourth = ca.jtimes(derivative, z, ca.DM.eye(4)[:, 3])
    # 第四阶混合导数只来自 prod(z)，两输出的系数分别为 1、2。
    reverse = ca.jtimes(derivative, z, ca.DM.ones(2), True)
    evaluate = ca.Function("higher", [z], [derivative, fourth, reverse])
    restored = ca.Function.deserialize(evaluate.serialize())
    for point in [np.array([0.3, 0.4, 0.5, 0.6]), np.array([-1.1, 1.5, 0.5, 0.6])]:
        for function in [evaluate, restored]:
            third, fourth_value, pullback = function(point)
            np.testing.assert_allclose(
                np.asarray(third).ravel(), [point[3], 2 * point[3]], atol=1e-9
            )
            np.testing.assert_allclose(
                np.asarray(fourth_value).ravel(), [1, 2], atol=1e-9
            )
            np.testing.assert_allclose(
                np.asarray(pullback).ravel(), [0, 0, 0, 3], atol=1e-9
            )


@pytest.mark.parametrize("d", [3, 4])
def test_jax_nonpolynomial_nested_ad_at_knots_and_extrapolation(d):
    jax = pytest.importorskip("jax")
    import jax.numpy as jnp

    grids = grids_for(d)
    mesh = np.stack(np.meshgrid(*grids, indexing="ij"), axis=-1)
    values = np.stack(
        [np.sin(mesh.sum(axis=-1)), np.cos(np.prod(mesh, axis=-1))], axis=-1
    )
    model = fr.Compiler(fr.CompilerSpec(cache_policy="off")).compile(
        definition(grids, values), target=fr.targets.jax
    )

    def evaluate(q):
        e = jnp.zeros(0)
        named = model.y.read(model.continuous_fn(0.0, e, e, q, e).y, by="path")
        return named["Root::value"], named["Root::gain"]

    def gain(q):
        return evaluate(q)[1]

    knot = np.array([grid[2] for grid in grids])
    points = np.stack(
        [
            knot - 1e-7,
            knot,
            knot + 1e-7,
            np.arange(d) * 0.13 + 0.3,
            np.array([grid[0] - 0.2 for grid in grids]),
        ]
    )
    value, jac = jax.jit(jax.vmap(evaluate))(jnp.asarray(points))
    hessian = jax.jit(jax.vmap(jax.jacfwd(gain)))(jnp.asarray(points))
    reverse = jax.jit(jax.vmap(jax.jacrev(gain)))(jnp.asarray(points))
    for row, point in enumerate(points):
        np.testing.assert_allclose(
            value[row],
            smooth_reference(grids, values, point, [0] * d),
            rtol=1e-10,
            atol=1e-10,
        )
        expected_j = np.stack(
            [
                smooth_reference(grids, values, point, [int(k == i) for k in range(d)])
                for i in range(d)
            ],
            axis=-1,
        )
        expected_h = np.stack(
            [
                np.stack(
                    [
                        smooth_reference(
                            grids,
                            values,
                            point,
                            [int(k == i) + int(k == j) for k in range(d)],
                        )
                        for j in range(d)
                    ],
                    axis=-1,
                )
                for i in range(d)
            ],
            axis=-2,
        )
        np.testing.assert_allclose(jac[row], expected_j, rtol=1e-10, atol=1e-9)
        np.testing.assert_allclose(hessian[row], expected_h, rtol=1e-9, atol=1e-8)
        np.testing.assert_allclose(reverse[row], expected_h, rtol=1e-9, atol=1e-8)


def test_jax_public_fourth_mixed_derivative_and_pullback():
    jax = pytest.importorskip("jax")
    import jax.numpy as jnp

    grids = grids_for(4)
    model = fr.Compiler(fr.CompilerSpec(cache_policy="off")).compile(
        definition(grids, values_for(grids)), target=fr.targets.jax
    )

    def value(q):
        e = jnp.zeros(0)
        return model.y.read(model.continuous_fn(0.0, e, e, q, e).y, by="path")[
            "Root::value"
        ]

    derivative = value
    for axis in range(3):
        previous = derivative

        def derivative(q, f=previous, a=axis):
            return jax.jvp(f, (q,), (jnp.eye(4)[a],))[1]

    q = jnp.array([0.3, 0.4, 0.5, 0.6])
    third, fourth = jax.jit(lambda q: jax.jvp(derivative, (q,), (jnp.eye(4)[3],)))(q)
    pullback = jax.jit(lambda q: jax.vjp(derivative, q)[1](jnp.ones(2))[0])(q)
    np.testing.assert_allclose(third, [0.6, 1.2], atol=1e-9)
    np.testing.assert_allclose(fourth, [1, 2], atol=1e-9)
    np.testing.assert_allclose(pullback, [0, 0, 0, 3], atol=1e-9)


@pytest.mark.parametrize("sizes", [(5, 6, 7, 8), (7, 6, 5, 8)])
@pytest.mark.parametrize("symbol", ["SX", "MX"])
def test_nonfour_node_axes_and_shifted_support_keep_nested_ad(sizes, symbol):
    """最短轴位于不同位置，且其局部支撑会移动，导数仍来自同一张表。"""
    grids = [
        -0.9 + 2.1 * np.linspace(0.0, 1.0, n) ** 1.15 + i * 0.13
        for i, n in enumerate(sizes)
    ]
    model = fr.Compiler(fr.CompilerSpec(cache_policy="off")).compile(
        definition(grids, values_for(grids))
    )
    evaluator = casadi_evaluator(model, 4, symbol)
    for point in (
        np.asarray([grid[-2] for grid in grids]),
        np.asarray(
            [grid[0] - 0.2 if i % 2 else grid[-1] + 0.2 for i, grid in enumerate(grids)]
        ),
    ):
        value, gradient, hessian = analytic(point)
        actual = evaluator(point)
        np.testing.assert_allclose(
            np.asarray(actual[0]).ravel(), value, rtol=1e-10, atol=1e-10
        )
        np.testing.assert_allclose(
            np.asarray(actual[1]), gradient, rtol=1e-10, atol=1e-10
        )
        np.testing.assert_allclose(
            np.asarray(actual[2]).reshape(2, 4, 4, order="F"),
            hessian,
            rtol=1e-9,
            atol=1e-9,
        )
