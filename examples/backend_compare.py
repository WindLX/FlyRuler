"""Compare one F-16 evaluation across NumPy, CasADi, and optional JAX."""

from importlib.util import find_spec
from time import perf_counter
from typing import Any, cast

import fly_ruler_core as fr
import numpy as np

from fr_f16 import F16Config, F16System, build_initial_state, build_input


def main() -> None:
    cfg = F16Config.default()
    backends: list[tuple[str, fr.Backend[Any]]] = [
        ("numpy", fr.backends.numpy),
        ("casadi", fr.backends.casadi),
    ]
    if find_spec("jax") is not None:
        fr.configure_jax_runtime(
            fr.JaxRuntimePolicy(
                platforms=("cpu",),
                preallocate=False,
                enable_x64=True,
            )
        )
        backends.append(("jax", fr.backends.jax))
    else:
        print("JAX is not installed; skipping it.")

    results: dict[str, tuple[float, np.ndarray, np.ndarray]] = {}
    for name, backend in backends:
        started = perf_counter()
        model = fr.Compiler(
            fr.CompilerSpec(backend=backend, integrator="euler", dt=0.01)
        ).compile(cast(fr.PyIrBuilder, F16System(cfg, name="Root")))
        x = build_initial_state(model, cfg)
        u = build_input(model, cfg.initial.control)
        if name == "casadi":
            import casadi as ca

            x_sym = ca.SX.sym("x", model.module.n_x)
            u_sym = ca.SX.sym("u", model.module.n_u)
            p_sym = ca.SX.sym("p", model.module.n_p)
            xdot_expr, _, y_expr, _ = model.continuous_fn(
                0.0, x_sym, ca.SX.zeros(model.module.n_xd), u_sym, p_sym
            )
            evaluate = ca.Function(
                "f16_compare", [x_sym, u_sym, p_sym], [xdot_expr, y_expr]
            )
            xdot, y = evaluate(x, u, model.p.default())
        else:
            xdot, _, y, _ = model.continuous_fn(
                0.0, x, model.xd.build(), u, model.p.default()
            )
        results[name] = (
            (perf_counter() - started) * 1000.0,
            np.asarray(xdot, dtype=float).reshape(-1),
            np.asarray(y, dtype=float).reshape(-1),
        )

    _, xdot_ref, y_ref = results["numpy"]
    print(f"{'backend':>8}  {'compile/ms':>10}  {'max|xdot|':>12}  {'max|y|':>12}")
    for name, (compile_ms, xdot, y) in results.items():
        print(
            f"{name:>8}  {compile_ms:10.1f}  "
            f"{np.max(np.abs(xdot - xdot_ref)):12.3e}  "
            f"{np.max(np.abs(y - y_ref)):12.3e}"
        )


if __name__ == "__main__":
    main()
