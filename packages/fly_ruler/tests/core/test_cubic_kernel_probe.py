"""融合 C 降低：精确高阶 AD、多方向及自包含 C。"""

from math import prod

import casadi as ca
import numpy as np
import pytest
from fly_ruler_core.codegen.casadi.cubic_kernel import _build_cubic_interpolant
from fly_ruler_core.compiler._prepare._interpolation import _prepare_cubic


@pytest.mark.parametrize("dimension", [1, 2, 3, 4])
@pytest.mark.parametrize("symbol", ["SX", "MX"])
def test_fused_probe_exact_nested_ad_and_standalone_c(dimension, symbol, tmp_path):
    grids = [
        -0.9 + 2.1 * np.linspace(0, 1, n) ** 1.15 for n in (5, 6, 4, 7)[:dimension]
    ]
    mesh = np.stack(np.meshgrid(*grids, indexing="ij"), axis=-1)
    values = np.stack(
        [np.sum(mesh**3, axis=-1) + np.prod(mesh, axis=-1), 2 * np.prod(mesh, axis=-1)],
        axis=-1,
    )
    data = _prepare_cubic(grids, values)
    f = _build_cubic_interpolant(
        "fused", data.breaks, data.basis, data.coefficients, [len(g) for g in grids], 2
    )
    q = ca.SX.sym("q", dimension) if symbol == "SX" else ca.MX.sym("q", dimension)
    analytic = ca.vertcat(
        ca.sum1(q**3) + prod(q[i] for i in range(dimension)),
        2 * prod(q[i] for i in range(dimension)),
    )
    y = f(q)
    jets = [y]
    references = [analytic]
    # Mixed fourth derivatives are nonzero for 4D; no fixed order-2 cutoff.
    for axis in range(dimension):
        jets.append(ca.jacobian(jets[-1], q)[:, axis])
        references.append(ca.jacobian(references[-1], q)[:, axis])
    gain = ca.jacobian(y, q)
    jvp = ca.jtimes(gain, q, ca.DM.ones(dimension))
    vjp = ca.jtimes(y, q, ca.DM([1.0, 2.0]), True)
    jets.extend([gain, jvp, vjp])
    analytic_gain = ca.jacobian(analytic, q)
    references.extend(
        [
            analytic_gain,
            ca.jtimes(analytic_gain, q, ca.DM.ones(dimension)),
            ca.jtimes(analytic, q, ca.DM([1.0, 2.0]), True),
        ]
    )
    evaluate = ca.Function("probe_eval", [q], jets)
    assert all(
        function.class_name() not in {"CentralDiff", "ForwardDiff", "BackwardDiff"}
        for function in evaluate.find_functions(-1)
    )
    reference = ca.Function("probe_ref", [q], references)
    points = [
        np.arange(dimension) * 0.1 + 0.31,
        np.array([g[2] for g in grids]),
        np.array([-1.2 if i % 2 else 1.2 for i in range(dimension)]),
    ]
    for point in points:
        for actual, expected in zip(evaluate(point), reference(point), strict=True):
            np.testing.assert_allclose(actual, expected, rtol=1e-9, atol=1e-9)
    generator = ca.CodeGenerator("standalone.c")
    generator.add(ca.Function("probe_eval", [q], [y, gain, jvp, vjp]))
    generator.generate(str(tmp_path) + "/")
    independent = ca.external(
        "probe_eval",
        ca.Importer(str(tmp_path / "standalone.c"), "shell", {"flags": ["-O3"]}),
    )
    for actual, expected in zip(
        independent(points[0]),
        [reference(points[0])[i] for i in (0, -3, -2, -1)],
        strict=True,
    ):
        np.testing.assert_allclose(actual, expected, rtol=1e-9, atol=1e-9)
    # Multiple directions also use exact rules; enable_fd is false.
    seed = np.arange(1, 2 * dimension + 1.0).reshape(dimension, 2)
    forward = f.forward(2)
    np.testing.assert_allclose(
        forward(points[0], f(points[0]), seed),
        reference(points[0])[-3] @ seed,
        rtol=1e-9,
        atol=1e-9,
    )


def test_hvp_template_differentiates_coordinate_and_direction(tmp_path):
    """检验第三阶方向递推，包括 direction 本身变化产生的 H·dv。"""
    from fly_ruler_core.codegen.casadi.cubic_kernel import _cubic_kernel_body

    grids = [np.linspace(-1.0, 1.2, n) for n in (5, 6, 4, 7)]
    mesh = np.stack(np.meshgrid(*grids, indexing="ij"), axis=-1)
    data = _prepare_cubic(grids, np.prod(mesh, axis=-1) + np.sum(mesh**3, axis=-1))
    kernel = ca.Function.jit(
        "third_order",
        _cubic_kernel_body(
            data.breaks, data.basis, data.coefficients, [5, 6, 4, 7], 1, "hvp_forward"
        ),
        ["q", "v", "q_dot", "v_dot"],
        ["out"],
        [ca.Sparsity.dense(4, 1)] * 4,
        [ca.Sparsity.dense(1, 4)],
        {"enable_fd": False, "jit_options": {"directory": str(tmp_path) + "/"}},
    )
    q, v, dq, dv = [ca.SX.sym(n, 4) for n in ("q", "v", "dq", "dv")]
    polynomial = prod(q[i] for i in range(4)) + ca.sum1(q**3)
    hvp = ca.jtimes(ca.jacobian(polynomial, q), q, v)
    reference = ca.Function(
        "third_reference",
        [q, v, dq, dv],
        [ca.jtimes(hvp, ca.vertcat(q, v), ca.vertcat(dq, dv))],
    )
    for point in ([0.31, 0.41, 0.51, 0.61], [-1.3, 0.1, 1.4, -1.2]):
        inputs = [point, [1, 2, 3, 4], [-0.3, 0.5, -0.1, 0.7], [0.1, -0.2, 0.3, 0.4]]
        np.testing.assert_allclose(
            kernel(*inputs), reference(*inputs), atol=1e-9, rtol=1e-9
        )


@pytest.mark.parametrize("dimension", [2, 4])
def test_fused_nonpolynomial_reference_and_c2(dimension):
    """独立稀疏张量样条检验片选择、非全局多项式及跨面/交点 C²。"""
    from scipy.interpolate import RegularGridInterpolator
    from scipy.sparse.linalg import spsolve

    grids = [
        -0.9 + 2.1 * np.linspace(0, 1, n) ** 1.15 for n in (5, 6, 4, 7)[:dimension]
    ]
    mesh = np.stack(np.meshgrid(*grids, indexing="ij"), axis=-1)
    values = np.stack(
        [
            np.sin(mesh[..., 0] + 2 * mesh[..., 1]) + np.prod(mesh, axis=-1),
            np.cos(np.sum(mesh, axis=-1)) * np.exp(0.1 * mesh[..., 1]),
        ],
        axis=-1,
    )
    reference = RegularGridInterpolator(
        grids,
        values,
        method="cubic",
        bounds_error=False,
        fill_value=None,
        solver=spsolve,
    )
    data = _prepare_cubic(grids, values)
    function = _build_cubic_interpolant(
        "nonpolynomial",
        data.breaks,
        data.basis,
        data.coefficients,
        [len(g) for g in grids],
        2,
    )
    q = ca.SX.sym("q", dimension)
    value = function(q)
    gradient = ca.jacobian(value, q)
    evaluate = ca.Function(
        "nonpolynomial_jet", [q], [value, gradient, ca.jacobian(ca.vec(gradient), q)]
    )
    intersection = np.array([g[2] for g in grids])
    points = [intersection, np.full(dimension, -1.2), np.full(dimension, 1.5)]
    for delta in (1e-3, 1e-4, 1e-5):
        points.extend([intersection - delta, intersection + delta])
    for point in points:
        v, g, h = evaluate(point)
        np.testing.assert_allclose(
            np.asarray(v).ravel(), reference(point[None])[0], atol=1e-10, rtol=1e-10
        )
        expected_g = np.empty((2, dimension))
        expected_h = np.empty((2, dimension, dimension))
        for i in range(dimension):
            nu = [0] * dimension
            nu[i] = 1
            expected_g[:, i] = reference(point[None], nu=tuple(nu))[0]
            for j in range(dimension):
                second = nu.copy()
                second[j] += 1
                expected_h[:, i, j] = reference(point[None], nu=tuple(second))[0]
        np.testing.assert_allclose(g, expected_g, atol=1e-10, rtol=1e-10)
        np.testing.assert_allclose(
            h,
            expected_h.reshape(2 * dimension, dimension, order="F"),
            atol=1e-9,
            rtol=1e-9,
        )
    for order in range(3):
        differences = [
            np.max(
                np.abs(
                    np.asarray(evaluate(intersection - delta)[order])
                    - np.asarray(evaluate(intersection + delta)[order])
                )
            )
            for delta in (1e-3, 1e-4, 1e-5)
        ]
        assert differences[-1] < differences[0] * 0.03
