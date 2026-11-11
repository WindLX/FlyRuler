from __future__ import annotations

import fly_ruler_core as core
import numpy as np
import pytest
from fly_ruler_core import api as fr
from fly_ruler_core import runtime, targets


@fr.block
def RegularizedMathBlock() -> None:
    x = fr.input("x", (2,))
    fr.output("smooth_abs", fr.math.smooth_abs(x, epsilon=0.2))
    fr.output("smooth_norm", fr.math.smooth_norm(x, epsilon=0.2))
    fr.output("smooth_positive", fr.math.smooth_positive(x, epsilon=0.2))
    fr.output("smooth_clip", fr.math.smooth_clip(x, -0.5, 0.5, epsilon=0.2))
    fr.output(
        "regularized_divide",
        fr.math.regularized_divide(x + 1.0, x, epsilon=0.2),
    )
    fr.output("smooth_sqrt", fr.math.smooth_sqrt(x, epsilon=0.2))


@fr.system
def RegularizedMathSystem() -> None:
    x = fr.input("x", (2,))
    block = RegularizedMathBlock("math")
    x >> block.x
    fr.export(
        smooth_abs=block.smooth_abs,
        smooth_norm=block.smooth_norm,
        smooth_positive=block.smooth_positive,
        smooth_clip=block.smooth_clip,
        regularized_divide=block.regularized_divide,
        smooth_sqrt=block.smooth_sqrt,
    )


def test_regularized_math_numpy_values() -> None:
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(RegularizedMathSystem.build("Root")),
            target=targets.numpy,
        )
    )
    x_value = np.array([0.0, 0.3])
    u = model.u.build({"Root::x": x_value})
    _, _, y_flat, _ = model.continuous_fn(
        0.0, model.x.build({}), model.xd.build({}), u, model.p.build({})
    )
    y = model.y.read(y_flat)
    epsilon = 0.2
    smooth_abs = np.sqrt(x_value**2 + epsilon**2)
    smooth_positive = 0.5 * (x_value + smooth_abs)
    np.testing.assert_allclose(y["smooth_abs"], smooth_abs)
    np.testing.assert_allclose(
        y["smooth_norm"], np.sqrt(np.sum(x_value**2) + epsilon**2)
    )
    np.testing.assert_allclose(y["smooth_positive"], smooth_positive)
    np.testing.assert_allclose(
        y["smooth_clip"],
        -0.5
        + 0.5 * (x_value + 0.5 + np.sqrt((x_value + 0.5) ** 2 + epsilon**2))
        - 0.5 * (x_value - 0.5 + np.sqrt((x_value - 0.5) ** 2 + epsilon**2)),
    )
    np.testing.assert_allclose(
        y["regularized_divide"],
        (x_value + 1.0) * x_value / (x_value**2 + epsilon**2),
    )
    np.testing.assert_allclose(y["smooth_sqrt"], np.sqrt(smooth_positive))


@pytest.mark.parametrize("epsilon", [0.0, -1.0, np.inf, np.nan])
def test_regularized_math_rejects_invalid_epsilon(epsilon: float) -> None:
    with pytest.raises(ValueError, match="epsilon must be positive and finite"):
        fr.math.smooth_abs(1.0, epsilon=epsilon)


def test_regularized_math_casadi_derivatives_are_finite() -> None:
    ca = pytest.importorskip("casadi")
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(RegularizedMathSystem.build("Root")),
            target=targets.casadi,
        )
    )
    u = ca.SX.sym("u", model.n_u)
    _, _, y, _ = model.continuous_fn(
        0.0, ca.SX.zeros(model.n_x), ca.SX.zeros(model.n_xd), u, model.p.default()
    )
    jacobian = ca.jacobian(y, u)
    hessian = ca.hessian(ca.sum1(y), u)[0]
    derivative = ca.Function("regularized_derivatives", [u], [jacobian, hessian])
    jacobian_value, hessian_value = derivative(np.zeros(model.n_u))
    assert np.isfinite(np.asarray(jacobian_value)).all()
    assert np.isfinite(np.asarray(hessian_value)).all()


def test_regularized_math_jax_derivatives_are_finite() -> None:
    jax = pytest.importorskip("jax")
    jnp = pytest.importorskip("jax.numpy")
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(RegularizedMathSystem.build("Root")),
            target=targets.jax,
        )
    )

    def output(u):
        return model.continuous_fn(
            0.0,
            jnp.zeros(model.n_x),
            jnp.zeros(model.n_xd),
            u,
            jnp.asarray(model.p.default()),
        )[2]

    u = jnp.zeros(model.n_u)
    assert np.isfinite(np.asarray(jax.jacfwd(output)(u))).all()
    assert np.isfinite(
        np.asarray(jax.jacfwd(jax.jacrev(lambda value: output(value).sum()))(u))
    ).all()


def test_regularized_math_casadi_and_jax_derivatives_match() -> None:
    ca = pytest.importorskip("casadi")
    jax = pytest.importorskip("jax")
    jax.config.update("jax_enable_x64", True)
    jnp = pytest.importorskip("jax.numpy")
    casadi_model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(RegularizedMathSystem.build("Root")),
            target=targets.casadi,
        )
    )
    jax_model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(RegularizedMathSystem.build("Root")),
            target=targets.jax,
        )
    )
    u_symbol = ca.SX.sym("u", casadi_model.n_u)
    casadi_output = casadi_model.continuous_fn(
        0.0,
        ca.SX.zeros(casadi_model.n_x),
        ca.SX.zeros(casadi_model.n_xd),
        u_symbol,
        casadi_model.p.default(),
    )[2]
    casadi_derivatives = ca.Function(
        "regularized_cross_backend_derivatives",
        [u_symbol],
        [
            casadi_output,
            ca.jacobian(casadi_output, u_symbol),
            ca.hessian(ca.sum1(casadi_output), u_symbol)[0],
        ],
    )

    def jax_output(value):
        return jax_model.continuous_fn(
            0.0,
            jnp.zeros(jax_model.n_x),
            jnp.zeros(jax_model.n_xd),
            value,
            jnp.asarray(jax_model.p.default()),
        )[2]

    point = np.array([0.0, 0.3])
    casadi_values = casadi_derivatives(point)
    jax_values = (
        jax_output(jnp.asarray(point)),
        jax.jacfwd(jax_output)(jnp.asarray(point)),
        jax.jacfwd(jax.jacrev(lambda value: jax_output(value).sum()))(
            jnp.asarray(point)
        ),
    )
    for casadi_value, jax_value in zip(casadi_values, jax_values, strict=True):
        actual = np.asarray(jax_value)
        np.testing.assert_allclose(
            actual,
            np.asarray(casadi_value).reshape(actual.shape),
            rtol=1.0e-10,
            atol=1.0e-10,
        )
