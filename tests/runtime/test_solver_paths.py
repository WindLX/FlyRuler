from __future__ import annotations

import fly_ruler_core as fr
import numpy as np
import pytest

from fly_ruler_std.blocks.continous import StateSpace
from fly_ruler_std.runtime.linearize import LinearizationSolver, LinearizationSpec
from fly_ruler_std.runtime.trim import TrimSolver, TrimSpec


@pytest.fixture(scope="module")
def casadi_model():
    @fr.system
    def Sys():
        u = fr.input("u", (1,))
        plant = StateSpace(
            StateSpace.Config(xdim=1, udim=1, ydim=1),
            name="plant",
        )
        u >> plant.u
        fr.export(y=plant.y)

    return fr.Compiler(
        fr.CompilerSpec(backend=fr.backends.casadi, integrator="euler")
    ).compile(Sys())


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
