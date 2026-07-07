"""Compare available F-16 CodeGen backends on one continuous evaluation."""

from __future__ import annotations

from typing import Any

import casadi as ca
import fly_ruler_core as fr
import numpy as np
from fly_ruler_core import PyIrBuilder

from fr_f16 import F16Config, F16System, build_initial_state, build_input


def _array(value: Any) -> np.ndarray:
    if hasattr(value, "full"):
        return np.asarray(value.full(), dtype=float).reshape(-1)
    return np.asarray(value, dtype=float).reshape(-1)


def _compile(backend: Any) -> fr.CompiledModel[Any]:
    cfg = F16Config.default()
    builder = F16System(cfg, name="Root")
    assert isinstance(builder, PyIrBuilder)
    return fr.Compiler(
        fr.CompilerSpec(backend=backend, integrator="euler", dt=0.01)
    ).compile(builder)


def _inputs(model: fr.CompiledModel[Any]) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    cfg = F16Config.default()
    x = build_initial_state(model, cfg)
    u = build_input(model, cfg.initial.control)
    return x, u, model.p.default()


def main() -> None:
    numpy_model = _compile(fr.backends.numpy)
    x, u, p = _inputs(numpy_model)
    nx, _, ny, _ = numpy_model.continuous_fn(0.0, x, numpy_model.xd.build(), u, p)
    numpy_force = np.asarray(numpy_model.y.read(ny)["force_aero"], dtype=float)
    print("numpy force_aero:", numpy_force)

    try:
        casadi_model = _compile(fr.backends.casadi)
        x_sym = ca.SX.sym("x", casadi_model.module.n_x)
        u_sym = ca.SX.sym("u", casadi_model.module.n_u)
        p_sym = ca.SX.sym("p", casadi_model.module.n_p)
        cx, _, cy, _ = casadi_model.continuous_fn(
            0.0,
            x_sym,
            ca.SX.zeros(casadi_model.module.n_xd),
            u_sym,
            p_sym,
        )
        evaluate = ca.Function("f16_compare", [x_sym, u_sym, p_sym], [cx, cy])
        cx_value, cy_value = evaluate(x, u, p)
    except Exception as exc:  # pragma: no cover - example convenience
        print(f"casadi unavailable or unsupported: {exc}")
    else:
        xdot_error = np.max(np.abs(_array(nx) - _array(cx_value)))
        output_error = np.max(np.abs(_array(ny) - _array(cy_value)))
        print(f"max |xdot_numpy-xdot_casadi|: {xdot_error:.3e}")
        print(f"max |y_numpy-y_casadi|:       {output_error:.3e}")


if __name__ == "__main__":
    main()
