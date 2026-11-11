from __future__ import annotations

from typing import Literal

import numpy as np
import pytest
from fly_ruler_core import api as fr
from fly_ruler_core import compiler as compilation
from fly_ruler_core import runtime, targets
from fly_ruler_core.targets import _BuiltinTarget
from fly_ruler_std.libs.rotation import Quaternion, RotationMatrix
from scipy.spatial.transform import Rotation

type BuiltinTarget = (
    _BuiltinTarget[Literal["numpy"]]
    | _BuiltinTarget[Literal["casadi"]]
    | _BuiltinTarget[Literal["jax"]]
)


@fr.system
def RotationOps() -> None:
    q = fr.input("q", (4,))
    q2 = fr.input("q2", (4,))
    rpy = fr.input("rpy", (3,))
    matrix = fr.input("matrix", (3, 3))
    vector = fr.input("vector", (3,))
    omega = fr.input("omega", (3,))
    fr.export(
        identity_q=Quaternion.identity(),
        normalized=Quaternion.normalize(q),
        conjugate=Quaternion.conjugate(q),
        inverse=Quaternion.inverse(q),
        product=Quaternion.multiply(q, q2),
        derivative=Quaternion.derivative(q, omega),
        rotated_q=Quaternion.rotate_vector(q, vector),
        from_euler=Quaternion.from_euler(rpy),
        euler_q=Quaternion.to_euler(q),
        matrix_q=Quaternion.to_matrix(q),
        from_matrix=Quaternion.from_matrix(matrix),
        identity_m=RotationMatrix.identity(),
        transpose=RotationMatrix.transpose(matrix),
        inverse_m=RotationMatrix.inverse(matrix),
        product_m=RotationMatrix.multiply(matrix, RotationMatrix.from_euler(rpy)),
        derivative_m=RotationMatrix.derivative(matrix, omega),
        rotated_m=RotationMatrix.rotate_vector(matrix, vector),
        from_euler_m=RotationMatrix.from_euler(rpy),
        euler_m=RotationMatrix.to_euler(matrix),
        from_quaternion=RotationMatrix.from_quaternion(q),
        to_quaternion=RotationMatrix.to_quaternion(matrix),
    )


def _compiled(backend: BuiltinTarget = targets.numpy):
    model_program = compilation.prepare(RotationOps.build("Root"))
    model_target = compilation.compile(model_program, target=backend)
    return runtime.bind(model_target)


def _evaluate(model, **inputs: np.ndarray) -> dict[str, np.ndarray]:
    if model.backend.name == "casadi":
        import casadi as ca

        dimensions = {"q": 4, "q2": 4, "rpy": 3, "matrix": 9, "vector": 3, "omega": 3}
        symbols = {
            name: ca.SX.sym(f"rotation_{name}", dimensions[name]) for name in dimensions
        }
        packed_inputs = model.u.build(
            {f"Root::{name}": symbol for name, symbol in symbols.items()}
        )
        _, _, output, _ = model.continuous_fn(
            0.0,
            ca.SX.zeros(0),
            ca.SX.zeros(0),
            packed_inputs,
            ca.SX.zeros(0),
        )
        arguments = [symbols[name] for name in dimensions]
        function = ca.Function("rotation_eval", arguments, [output])
        evaluated = function(*(inputs[name].reshape(-1) for name in dimensions))
        matrices = {
            "matrix_q",
            "identity_m",
            "transpose",
            "inverse_m",
            "product_m",
            "derivative_m",
            "from_euler_m",
            "from_quaternion",
        }
        return {
            name: np.asarray(value).reshape((3, 3) if name in matrices else (-1,))
            for name, value in model.y.read(evaluated).items()
        }
    _, _, output, _ = model.continuous_fn(
        0.0,
        model.x.build({}),
        model.xd.build({}),
        model.u.build({f"Root::{name}": value for name, value in inputs.items()}),
        model.p.build({}),
    )
    return model.y.read(output)


@pytest.fixture(scope="module")
def model():
    return _compiled()


def test_signal_rotation_methods_match_scipy_and_geometry(model) -> None:
    rng = np.random.default_rng(812)
    rotations = [Rotation.identity(), *Rotation.random(24, random_state=rng)]
    for rotation in rotations:
        q_xyzw = rotation.as_quat()
        q = np.r_[q_xyzw[3], q_xyzw[:3]]
        rpy = rotation.as_euler("xyz")
        matrix = rotation.as_matrix()
        vector = rng.normal(size=3)
        omega = rng.normal(size=3)
        q2_xyzw = Rotation.from_euler("xyz", rng.normal(size=3)).as_quat()
        q2 = np.r_[q2_xyzw[3], q2_xyzw[:3]]
        values = _evaluate(
            model, q=q, q2=q2, rpy=rpy, matrix=matrix, vector=vector, omega=omega
        )

        assert np.array_equal(values["identity_q"], [1.0, 0.0, 0.0, 0.0])
        assert np.array_equal(values["identity_m"], np.eye(3))
        assert np.allclose(values["normalized"], q)
        assert np.allclose(values["conjugate"], q * [1, -1, -1, -1])
        assert np.allclose(values["inverse"], q * [1, -1, -1, -1])
        assert np.allclose(values["matrix_q"], matrix, atol=1e-12)
        assert np.allclose(values["rotated_q"], matrix @ vector, atol=1e-12)
        assert np.allclose(values["from_matrix"], q if q[0] >= 0 else -q, atol=1e-12)
        assert np.allclose(values["to_quaternion"], q if q[0] >= 0 else -q, atol=1e-12)
        assert abs(np.dot(values["from_euler"], q)) == pytest.approx(1.0, abs=1e-12)
        assert np.allclose(values["from_euler_m"], matrix, atol=1e-12)
        assert np.allclose(values["euler_m"], rpy, atol=1e-12)
        assert np.allclose(values["euler_q"], rpy, atol=1e-12)
        expected_product = Rotation.from_quat(q_xyzw) * Rotation.from_quat(
            q2[[1, 2, 3, 0]]
        )
        got_product = values["product"]
        expected_xyzw = expected_product.as_quat()
        assert abs(
            np.dot(got_product, np.r_[expected_xyzw[3], expected_xyzw[:3]])
        ) == pytest.approx(1.0)
        assert np.allclose(values["rotated_m"], matrix @ vector, atol=1e-12)
        assert np.allclose(values["transpose"], matrix.T, atol=1e-12)
        assert np.allclose(values["inverse_m"], matrix.T, atol=1e-12)
        assert np.allclose(
            values["product_m"],
            matrix @ Rotation.from_euler("xyz", rpy).as_matrix(),
            atol=1e-12,
        )
        assert np.allclose(
            values["derivative"],
            0.5 * np.array([-q[1:] @ omega, *(q[0] * omega + np.cross(q[1:], omega))]),
        )
        skew = np.array(
            [
                [0, -omega[2], omega[1]],
                [omega[2], 0, -omega[0]],
                [-omega[1], omega[0], 0],
            ]
        )
        assert np.allclose(values["derivative_m"], matrix @ skew)
        assert np.allclose(values["from_quaternion"], matrix)


@pytest.mark.parametrize(
    "q",
    [
        np.array([0.0, 1.0, 0.0, 0.0]),
        np.array([0.0, 0.0, -1.0, 0.0]),
        np.array([0.0, 0.0, 0.0, 1.0]),
        np.array([0.0, 1.0, 2.0, 3.0]) / np.sqrt(14.0),
        np.array([1.0e-12, 1.0, 2.0, -1.0]) / np.linalg.norm([1.0e-12, 1.0, 2.0, -1.0]),
    ],
)
def test_matrix_quaternion_stable_near_half_turn(model, q: np.ndarray) -> None:
    matrix = Rotation.from_quat(q[[1, 2, 3, 0]]).as_matrix()
    values = _evaluate(
        model,
        q=q,
        q2=np.array([1.0, 0, 0, 0]),
        rpy=np.zeros(3),
        matrix=matrix,
        vector=np.ones(3),
        omega=np.ones(3),
    )
    actual = values["from_matrix"]
    assert actual[0] >= 0.0
    first_nonzero = np.flatnonzero(np.abs(actual) > 1.0e-14)[0]
    assert actual[first_nonzero] > 0.0
    assert abs(np.dot(actual, q)) == pytest.approx(1.0, abs=2e-8)


def test_normalize_and_inverse_support_nonunit_quaternions(model) -> None:
    q = np.array([1.0, -2.0, 0.5, 3.0])
    values = _evaluate(
        model,
        q=q,
        q2=np.array([1.0, 0.0, 0.0, 0.0]),
        rpy=np.zeros(3),
        matrix=np.eye(3),
        vector=np.ones(3),
        omega=np.zeros(3),
    )
    np.testing.assert_allclose(values["normalized"], q / np.linalg.norm(q))
    np.testing.assert_allclose(values["inverse"], q * [1, -1, -1, -1] / np.dot(q, q))


@pytest.mark.parametrize(
    "q",
    [
        np.array([0.0, -1.0, 2.0, 0.0]) / np.sqrt(5.0),
        np.array([0.0, 0.0, -1.0, 2.0]) / np.sqrt(5.0),
    ],
)
@pytest.mark.parametrize("backend", [targets.numpy, targets.casadi, targets.jax])
def test_exact_half_turn_quaternion_sign_is_lexicographically_canonical(
    q: np.ndarray, backend: BuiltinTarget
) -> None:
    if backend.name == "casadi":
        pytest.importorskip("casadi")
    if backend.name == "jax":
        pytest.importorskip("jax")
    model = _compiled(backend)
    matrix = Rotation.from_quat(q[[1, 2, 3, 0]]).as_matrix()
    values = _evaluate(
        model,
        q=np.array([1.0, 0.0, 0.0, 0.0]),
        q2=np.array([1.0, 0.0, 0.0, 0.0]),
        rpy=np.zeros(3),
        matrix=matrix,
        vector=np.ones(3),
        omega=np.ones(3),
    )
    actual = values["from_matrix"]
    assert actual[0] == 0.0
    assert actual[np.flatnonzero(np.abs(actual[1:]) > 1.0e-14)[0] + 1] > 0.0
    assert abs(np.dot(actual.reshape(-1), q)) == pytest.approx(1.0, abs=2e-8)


@pytest.mark.parametrize("backend", [targets.numpy, targets.casadi, targets.jax])
def test_matrix_conversion_and_euler_jacobians_are_finite(
    backend: BuiltinTarget,
) -> None:
    pytest.importorskip("casadi") if backend.name == "casadi" else None
    pytest.importorskip("jax") if backend.name == "jax" else None
    model = _compiled(backend)
    rpy = np.array([0.31, -0.42, 0.23])
    matrix = Rotation.from_euler("xyz", rpy).as_matrix()
    q = Rotation.from_euler("xyz", rpy).as_quat()[[3, 0, 1, 2]]
    inputs = {
        "q": q,
        "q2": q,
        "rpy": rpy,
        "matrix": matrix,
        "vector": np.ones(3),
        "omega": np.ones(3),
    }

    if backend.name == "numpy":
        values = _evaluate(model, **inputs)
        assert np.isfinite(values["from_matrix"]).all()
        return
    x = np.r_[matrix.reshape(9, order="C"), rpy]
    if backend.name == "casadi":
        import casadi as ca

        m = ca.SX.sym("m", 9)
        r = ca.SX.sym("r", 3)
        output = model.continuous_fn(
            0.0,
            ca.SX.zeros(0),
            ca.SX.zeros(0),
            ca.vertcat(q, q, r, m, ca.SX.ones(3), ca.SX.ones(3)),
            ca.SX.zeros(0),
        )[2]
        fun = ca.Function(
            "rotation_jac", [m, r], [output, ca.jacobian(output, ca.vertcat(m, r))]
        )
        result, jac = fun(matrix.reshape(9, order="C"), rpy)

        def evaluate(x_value: np.ndarray) -> np.ndarray:
            return np.asarray(fun(x_value[:9], x_value[9:])[0]).reshape(-1)

    else:
        import jax
        import jax.numpy as jnp

        def output(x):
            packed = jnp.concatenate(
                (
                    jnp.asarray(q),
                    jnp.asarray(q),
                    x[9:12],
                    x[:9],
                    jnp.ones(3),
                    jnp.ones(3),
                )
            )
            return model.continuous_fn(
                0.0, jnp.zeros(0), jnp.zeros(0), packed, jnp.zeros(0)
            )[2]

        x_jax = jnp.asarray(x)
        result, jac = output(x_jax), jax.jacfwd(output)(x_jax)

        def evaluate(x_value: np.ndarray) -> np.ndarray:
            return np.asarray(output(jnp.asarray(x_value))).reshape(-1)

    assert np.isfinite(np.asarray(result)).all()
    assert np.isfinite(np.asarray(jac)).all()
    step = 1.0e-6
    finite_difference = np.column_stack(
        [
            (
                evaluate(x + np.eye(12)[index] * step)
                - evaluate(x - np.eye(12)[index] * step)
            )
            / (2.0 * step)
            for index in range(12)
        ]
    )
    np.testing.assert_allclose(np.asarray(jac), finite_difference, rtol=2e-5, atol=2e-7)
