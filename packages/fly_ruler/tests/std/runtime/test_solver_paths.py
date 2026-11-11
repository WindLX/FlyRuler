from __future__ import annotations

import numpy as np
import pytest
from fly_ruler_core import ModelSettings, runtime, targets
from fly_ruler_core import api as fr
from fly_ruler_core import compiler as compilation
from fly_ruler_std.blocks.continous import StateSpace
from fly_ruler_std.runtime.linearize import LinearizationSolver, LinearizationSpec
from fly_ruler_std.runtime.trim import TrimSolver, TrimSpec


@pytest.fixture(scope="module")
def casadi_model():
    @fr.system
    def Sys():
        u = fr.input("u", (1,))
        plant = StateSpace(
            "plant",
            StateSpace.Config(xdim=1, udim=1, ydim=1),
        )
        u >> plant.u
        fr.export(y=plant.y)

    model_program = compilation.prepare(
        Sys.build("Sys"),
        settings=ModelSettings(integrator="euler"),
    )
    model_target = compilation.compile(model_program, target=targets.casadi)
    return runtime.bind(model_target)


def test_linearize_accepts_full_paths(casadi_model) -> None:
    spec = LinearizationSpec(
        x_op={"Root.plant::x": [1.0]},
        u_op={"Root::u": [2.0]},
        p_override={
            "Root.plant::A": [[3.0]],
            "Root.plant::B": [[4.0]],
            "Root.plant::C": [[5.0]],
            "Root.plant::D": [[6.0]],
        },
        x_keys=["Root.plant::x"],
        u_keys=["Root::u"],
        y_keys=["Root::y"],
    )

    result = LinearizationSolver(casadi_model, spec).solve()

    np.testing.assert_allclose(result.A, [[3.0]])
    np.testing.assert_allclose(result.B, [[4.0]])
    np.testing.assert_allclose(result.C, [[5.0]])
    np.testing.assert_allclose(result.D, [[6.0]])
    assert result.x_keys == ["Root.plant::x"]
    assert result.u_keys == ["Root::u"]
    assert result.y_keys == ["Root::y"]


def test_linearize_rejects_short_names(casadi_model) -> None:
    with pytest.raises(KeyError, match="x_op key 'x'"):
        LinearizationSolver(casadi_model, LinearizationSpec(x_op={"x": 1.0}))


def test_trim_accepts_full_paths(casadi_model) -> None:
    spec = TrimSpec(
        state_value={"Root.plant::x": 1.0},
        state_derivative={"Root.plant::x": 0.0},
        input_value={"Root::u": 0.0},
        output_bounds={"Root::y": (None, 10.0)},
        param_value={"Root.plant::A": np.array([[0.0]])},
        initial_guess={"Root.plant::x": 1.0, "Root::u": 0.0},
    )

    solver = TrimSolver(casadi_model, spec)

    assert solver.spec is spec


def test_trim_rejects_short_names(casadi_model) -> None:
    with pytest.raises(KeyError, match="not in model.xdot.keys"):
        TrimSolver(casadi_model, TrimSpec(state_derivative={"x": 0.0}))


@pytest.fixture(scope="module")
def singular_model():
    @fr.block
    def SingularPlant() -> None:
        x = fr.state("x", (1,))
        derivative = fr.math.sqrt(x)
        fr.dynamics({x: derivative})
        fr.output("y", derivative)

    @fr.system
    def Sys() -> None:
        plant = SingularPlant("plant")
        fr.export(y=plant.y)

    model_program = compilation.prepare(Sys.build("Root"))
    model_target = compilation.compile(model_program, target=targets.casadi)
    return runtime.bind(model_target)


def test_linearize_reports_nonfinite_paths(singular_model) -> None:
    with pytest.raises(ValueError, match=r"A\[Root\.plant::x <- Root\.plant::x\]"):
        LinearizationSolver(
            singular_model,
            LinearizationSpec(
                x_op={"Root.plant::x": [0.0]},
                x_keys=["Root.plant::x"],
                y_keys=["Root::y"],
            ),
        ).solve()


def test_trim_reports_nonfinite_initial_constraint_jacobian(singular_model) -> None:
    with pytest.raises(
        ValueError,
        match=r"constraint Jacobian\[Root\.plant::x <- Root\.plant::x\]",
    ):
        TrimSolver(
            singular_model,
            TrimSpec(
                state_derivative={"Root.plant::x": 0.0},
                initial_guess={"Root.plant::x": 0.0},
            ),
        ).solve()


def _so3_model(shape: tuple[int, ...]):
    @fr.block
    def Attitude() -> None:
        attitude = fr.state("attitude", shape, manifold="SO3")
        fr.dynamics({attitude: fr.math.vector([0.0, 0.0, 0.0])})
        fr.output("attitude_out", attitude)

    @fr.system
    def System() -> None:
        attitude = Attitude("attitude")
        fr.export(attitude=attitude.attitude_out)

    model_program = compilation.prepare(System.build("Root"))
    model_target = compilation.compile(model_program, target=targets.casadi)
    return runtime.bind(model_target)


def test_trim_automatically_constrains_so3_quaternion() -> None:
    model = _so3_model((4,))
    result = TrimSolver(
        model,
        TrimSpec(initial_guess={"Root.attitude::attitude": [2.0, 0.0, 0.0, 0.0]}),
    ).solve()
    quaternion = np.asarray(
        model.x.read(result.x_opt, by="path")["Root.attitude::attitude"], dtype=float
    ).reshape(-1)

    assert result.success
    np.testing.assert_allclose(quaternion, [1.0, 0.0, 0.0, 0.0], rtol=0.0, atol=1.0e-6)
    assert np.linalg.norm(quaternion) == pytest.approx(1.0, abs=1.0e-6)


def test_trim_automatically_constrains_so3_rotation_matrix() -> None:
    model = _so3_model((3, 3))
    result = TrimSolver(
        model,
        TrimSpec(
            initial_guess={
                "Root.attitude::attitude": np.diag([2.0, 1.5, 0.5]).reshape(-1)
            }
        ),
    ).solve()
    matrix = np.asarray(
        model.x.read(result.x_opt, by="path")["Root.attitude::attitude"], dtype=float
    ).reshape(3, 3)

    assert result.success
    np.testing.assert_allclose(matrix.T @ matrix, np.eye(3), rtol=0.0, atol=1.0e-6)
    assert np.linalg.det(matrix) == pytest.approx(1.0, abs=1.0e-6)


@pytest.mark.parametrize("shape", [(4,), (3, 3)])
def test_trim_rejects_degenerate_so3_initial_guess(shape: tuple[int, ...]) -> None:
    model = _so3_model(shape)
    with pytest.raises(ValueError, match="SO3 .* initial value"):
        TrimSolver(
            model,
            TrimSpec(
                initial_guess={"Root.attitude::attitude": np.zeros(int(np.prod(shape)))}
            ),
        ).solve()


@pytest.mark.parametrize(
    ("shape", "value"),
    [
        ((4,), np.array([1.0, 0.0, 0.0, 0.0])),
        ((3, 3), np.eye(3).reshape(-1)),
    ],
)
def test_trim_accepts_valid_fixed_so3_state(
    shape: tuple[int, ...], value: np.ndarray
) -> None:
    model = _so3_model(shape)
    result = TrimSolver(
        model,
        TrimSpec(state_value={"Root.attitude::attitude": value}),
    ).solve()

    assert result.success
    np.testing.assert_allclose(result.x_opt, value, rtol=0.0, atol=1.0e-8)


@pytest.mark.parametrize(
    ("shape", "value", "message"),
    [
        ((4,), np.array([2.0, 0.0, 0.0, 0.0]), "unit norm"),
        ((3, 3), np.diag([1.0, 1.0, -1.0]).reshape(-1), "right-handed"),
    ],
)
def test_trim_rejects_invalid_fixed_so3_state(
    shape: tuple[int, ...], value: np.ndarray, message: str
) -> None:
    model = _so3_model(shape)
    with pytest.raises(ValueError, match=message):
        TrimSolver(
            model,
            TrimSpec(state_value={"Root.attitude::attitude": value}),
        ).solve()


def test_state_mapping_reuses_working_point_jacobian_with_input_dependency():
    @fr.block
    def Plant():
        x = fr.state("x", 1)
        u = fr.input("u", 1)
        fr.dynamics({x: u - x})
        fr.output("y", (1 + u) * x)

    @fr.system
    def System():
        u = fr.input("u", 1)
        b = Plant("plant")
        u >> b.u
        fr.export(y=b.y)

    model_program = compilation.prepare(System.build("Root"))
    model_target = compilation.compile(model_program, target=targets.casadi)
    model = runtime.bind(model_target)
    result = LinearizationSolver(
        model,
        LinearizationSpec(
            x_op={"Root.plant::x": [0.4]},
            u_op={"Root::u": [2.0]},
            x_keys=["Root.plant::x"],
            u_keys=["Root::u"],
            y_keys=["Root::y"],
            state_mapping={"Root.plant::x": "Root::y"},
        ),
    ).solve()
    np.testing.assert_allclose(result.T, [[3.0]])
    np.testing.assert_allclose(result.A, [[-1.0]])
    np.testing.assert_allclose(result.B, [[3.0]])
    np.testing.assert_allclose(result.C, [[1.0]])
    np.testing.assert_allclose(result.D, [[0.4]])
