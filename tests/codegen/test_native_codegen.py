from __future__ import annotations

import shutil
from typing import cast

import fly_ruler_core as fr
import numpy as np
import pytest

from fly_ruler_std.blocks.continous import StateSpace
from fly_ruler_std.codegen import CodegenConfig, codegen


@pytest.mark.skipif(shutil.which("cmake") is None, reason="cmake is not installed")
def test_native_discrete_outputs_match_casadi(tmp_path) -> None:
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
    model = fr.Compiler(
        fr.CompilerSpec(
            backend=fr.backends.casadi,
            integrator="rk4",
            dt=0.01,
        )
    ).compile(builder)
    native = codegen(
        model,
        CodegenConfig(cache_dir=tmp_path / "cache"),
    )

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

    xs, ys, effects = model.discrete_fn(0.0, x, xd, u, p, n_steps=1)
    _, expected_xd, _, _ = model.continuous_fn(0.01, xs[0], xd, u, p)
    x_next, xd_next, y, monitor = native.discrete_fn(0.0, x, xd, u, p)

    np.testing.assert_allclose(x_next, np.asarray(xs[0]).reshape(-1))
    np.testing.assert_allclose(xd_next, np.asarray(expected_xd).reshape(-1))
    np.testing.assert_allclose(y, np.asarray(ys[0]).reshape(-1))
    np.testing.assert_allclose(monitor, np.asarray(effects[0]).reshape(-1))
