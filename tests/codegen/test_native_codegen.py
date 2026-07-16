from __future__ import annotations

import shutil
from typing import Any, cast

import fly_ruler_core as fr
import numpy as np
import pytest

from fly_ruler_std.blocks.continous import StateSpace
from fly_ruler_std.blocks.physics import RigidBody6DOFConfig, RigidBody6DOFMatrix
from fly_ruler_std.codegen import CodegenConfig, codegen


def _make_model() -> fr.CompiledModel[Any]:
    @fr.system
    def Sys():
        u = fr.input("u", (1,))
        plant = StateSpace(
            StateSpace.Config(xdim=1, udim=1, ydim=1),
            name="plant",
        )
        u >> plant.u
        fr.export(y=plant.y)

    builder = cast(fr.PyIrBuilder, Sys())
    return fr.Compiler(
        fr.CompilerSpec(
            backend=fr.backends.casadi,
            integrator="rk4",
            dt=0.01,
        )
    ).compile(builder)


def _vectors(model: fr.CompiledModel[Any]) -> tuple[Any, Any, Any, Any]:
    x = model.x.build({"Root.plant::x": [1.0]})
    xd = model.xd.build()
    u = model.u.build({"Root::u": [0.5]})
    p = model.p.build(
        {
            "Root.plant::A": [[-2.0]],
            "Root.plant::B": [[1.0]],
            "Root.plant::C": [[3.0]],
            "Root.plant::D": [[4.0]],
        }
    )
    return x, xd, u, p


@pytest.mark.skipif(shutil.which("cmake") is None, reason="cmake is not installed")
def test_native_discrete_outputs_match_casadi(tmp_path) -> None:
    model = _make_model()
    native = codegen(
        model,
        CodegenConfig(cache_dir=tmp_path / "cache"),
    )

    x, xd, u, p = _vectors(model)

    expected_x, expected_xd, expected_y, expected_effects = model.discrete_fn(
        0.0, x, xd, u, p
    )
    x_next, xd_next, y, effects = native.discrete_fn(0.0, x, xd, u, p)

    np.testing.assert_allclose(x_next, np.asarray(expected_x).reshape(-1))
    np.testing.assert_allclose(xd_next, np.asarray(expected_xd).reshape(-1))
    np.testing.assert_allclose(y, np.asarray(expected_y).reshape(-1))
    np.testing.assert_allclose(effects, np.asarray(expected_effects).reshape(-1))


@pytest.mark.skipif(shutil.which("cmake") is None, reason="cmake is not installed")
def test_native_vectorized_discrete_outputs_are_batched_arrays(tmp_path) -> None:
    model = _make_model()
    native = codegen(
        model,
        CodegenConfig(
            vectorize=True,
            batch_size=4,
            num_threads=2,
            cache_dir=tmp_path / "cache",
        ),
    )

    x_single, xd_single, u_single, p_single = _vectors(model)
    x = np.tile(np.asarray(x_single), (4, 1))
    xd_single_arr = np.asarray(xd_single)
    xd = np.tile(xd_single_arr, (4, 1)) if xd_single_arr.size else np.zeros((4, 0))
    u = np.tile(np.asarray(u_single), (4, 1))
    p = np.tile(np.asarray(p_single), (4, 1))

    expected_x, expected_xd, expected_y, expected_effects = model.discrete_fn(
        0.0, x_single, xd_single, u_single, p_single
    )
    x_next, xd_next, y, effects = native.discrete_fn(0.0, x, xd, u, p)

    assert x_next.shape == (4, model.n_x)
    assert xd_next.shape == (4, model.n_xd)
    assert y.shape == (4, model.n_y)
    assert effects.shape == (4, model.effects.total_size)
    np.testing.assert_allclose(x_next[0], np.asarray(expected_x).reshape(-1))
    np.testing.assert_allclose(xd_next[0], np.asarray(expected_xd).reshape(-1))
    np.testing.assert_allclose(y[0], np.asarray(expected_y).reshape(-1))
    np.testing.assert_allclose(effects[0], np.asarray(expected_effects).reshape(-1))


@pytest.mark.skipif(shutil.which("cmake") is None, reason="cmake is not installed")
def test_native_rotation_matrix_so3_matches_casadi(tmp_path) -> None:
    @fr.system
    def Sys():
        force = fr.input("force", (3,))
        moment = fr.input("moment", (3,))
        body = RigidBody6DOFMatrix(
            RigidBody6DOFConfig(enable_geodetic_output=False), name="body"
        )
        force >> body.force_body
        moment >> body.moment_body
        fr.export(rotation_matrix=body.rotation_matrix_out)

    model = fr.Compiler(
        fr.CompilerSpec(
            backend=fr.backends.casadi,
            integrator="rk4",
            so3_integrator="rkmk",
            dt=0.01,
        )
    ).compile(cast(fr.PyIrBuilder, Sys()))
    native = codegen(model, CodegenConfig(cache_dir=tmp_path / "cache"))
    x = model.x.build(
        {
            "Root.body::rotation_matrix": np.eye(3),
            "Root.body::omega_body": np.array([0.1, -0.2, 0.3]),
        }
    )
    xd = model.xd.build()
    u = model.u.build({"Root::force": np.zeros(3), "Root::moment": np.zeros(3)})
    p = model.p.build()

    expected = model.discrete_fn(0.0, x, xd, u, p)
    actual = native.discrete_fn(0.0, x, xd, u, p)

    for actual_value, expected_value in zip(actual, expected, strict=True):
        np.testing.assert_allclose(actual_value, np.asarray(expected_value).reshape(-1))
