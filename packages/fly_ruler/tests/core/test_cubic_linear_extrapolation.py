"""三次表的逐轴线性延拓：独立SciPy参考、角点混合项与多后端AD。"""

from functools import lru_cache

import casadi as ca
import fly_ruler_core as core
import numpy as np
import pytest
from fly_ruler_core import api as fr
from fly_ruler_core import runtime, targets
from fly_ruler_core.compiler._prepare._interpolation import _prepare_cubic
from scipy.interpolate import CubicSpline


def inputs(ndim: int):
    grids = [np.array([-1.0, -0.4, 0.2, 0.7, 1.3]) for _ in range(ndim)]
    mesh = np.meshgrid(*grids, indexing="ij")
    a = sum(np.sin((i + 1) * x) for i, x in enumerate(mesh))
    b = np.prod([1 + x + x * x for x in mesh], axis=0)
    return grids, np.stack((a, b), axis=-1)


def reference(grids, values, q, derivative=-1):
    result = values
    for i, (grid, x) in enumerate(zip(grids, q, strict=True)):
        spline = CubicSpline(grid, result, axis=0, bc_type="not-a-knot")
        bound = np.clip(x, grid[0], grid[-1])
        if i == derivative:
            result = spline(bound, nu=1)
        else:
            result = spline(bound) + (x - bound) * spline(bound, nu=1)
    return result


@lru_cache(maxsize=None)
def compiled(ndim, backend):
    grids, values = inputs(ndim)

    @fr.block
    def Table():
        q = fr.input("q", ndim)
        t = fr.resource.interpolator(
            "table", grids, values, method="cubic", extrapolation="linear", n_out=2
        )
        fr.output("value", t(*[q[i] for i in range(ndim)]))

    @fr.system
    def System():
        q = fr.input("q", ndim)
        t = Table("t")
        q >> t.q
        fr.export(value=t.value)

    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(),
        core.CompileOptions(),
        core.OperationContext(),
    )
    builder = System.build("Root")
    if backend == "numpy":
        return runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(
                    builder, settings=compiler_settings, context=compiler_context
                ),
                target=targets.numpy,
                options=compiler_options,
                context=compiler_context,
            )
        )
    if backend == "jax":
        return runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(
                    builder, settings=compiler_settings, context=compiler_context
                ),
                target=targets.jax,
                options=compiler_options,
                context=compiler_context,
            )
        )
    if backend == "native":
        return runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(
                    builder, settings=compiler_settings, context=compiler_context
                ),
                target=targets.NativeTarget(),
                options=compiler_options,
                context=compiler_context,
            )
        )
    return runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                builder, settings=compiler_settings, context=compiler_context
            ),
            target=targets.casadi,
            options=compiler_options,
            context=compiler_context,
        )
    )


@pytest.mark.parametrize("ndim", [1, 2, 4])
@pytest.mark.parametrize("backend", ["numpy", "casadi", "jax", "native"])
def test_values_and_first_derivatives(ndim, backend):
    m = compiled(ndim, backend)
    g, v = inputs(ndim)
    points = [
        np.full(ndim, 0.35),
        np.full(ndim, 2.1),
        np.array([-2.0 if i % 2 else 2.1 for i in range(ndim)]),
    ]
    for q in points:
        out = m.observe_fn(0.0, m.x.build(), m.xd.build(), q, m.p.build())
        actual = np.asarray(m.y.read(out, by="path")["Root::value"]).reshape(-1)
        np.testing.assert_allclose(actual, reference(g, v, q), rtol=2e-10, atol=2e-10)
        if backend == "jax":
            import jax
            import jax.numpy as jnp

            gain = jax.jacfwd(
                lambda x: m.observe_fn(0.0, m.x.build(), m.xd.build(), x, m.p.build())
            )(jnp.array(q))
            gain = (
                np.asarray(m.y.read(gain[:, 0], by="path")["Root::value"])
                if ndim == 1
                else np.asarray(gain)
            )
            if ndim == 1:
                gain = gain.reshape(2, 1)
            expected = np.stack([reference(g, v, q, i) for i in range(ndim)], axis=1)
            np.testing.assert_allclose(gain, expected, rtol=1e-9, atol=1e-9)


def test_default_data_unchanged_and_linear_tails_are_c1():
    g, v = inputs(2)
    default = _prepare_cubic(g, v)
    explicit = _prepare_cubic(g, v, extrapolation="polynomial")
    np.testing.assert_array_equal(default.coefficients, explicit.coefficients)
    from fly_ruler_core.codegen.casadi.resources import _build_cubic_interpolant

    c = _prepare_cubic(g, v, extrapolation="linear")
    f = _build_cubic_interpolant(
        "f", c.breaks, c.basis, c.coefficients, c.coefficients.shape[:-1], 2
    )
    x = ca.MX.sym("x", 2)
    jac = ca.Function("gain", [x], [ca.jacobian(f(x), x)])
    for boundary in (g[0][0], g[0][-1]):
        # 另一轴也越界，检验面/棱/角处的混合延拓，不只单轴端点。
        left = np.array([boundary - 1e-8, 2.1])
        right = np.array([boundary + 1e-8, 2.1])
        np.testing.assert_allclose(f(left), f(right), rtol=1e-7, atol=1e-6)
        np.testing.assert_allclose(jac(left), jac(right), rtol=1e-6, atol=1e-6)


def test_four_knot_nonuniform_axis_matches_scipy():
    """GTM部分真实轴恰为四节点，需覆盖原样条只有一个span的情形。"""
    from fly_ruler_core.codegen.casadi.resources import _build_cubic_interpolant

    grid = np.array([-2.0, -0.1, 0.4, 3.0])
    values = np.stack((np.sin(grid), grid**3), axis=-1)
    c = _prepare_cubic([grid], values, extrapolation="linear")
    f = _build_cubic_interpolant(
        "four", c.breaks, c.basis, c.coefficients, c.coefficients.shape[:-1], 2
    )
    for q in (-20.0, -2.0, -0.7, 0.3, 3.0, 20.0):
        np.testing.assert_allclose(
            np.asarray(f([q])).reshape(-1),
            reference([grid], values, [q]),
            rtol=1e-12,
            atol=1e-12,
        )
