"""对比一次 F-16 求值在 NumPy、CasADi 和可选 JAX 后端下的结果。"""

from importlib.util import find_spec
from time import perf_counter
from typing import TypeVar

import fly_ruler_core as fr
import numpy as np

from fr_f16 import F16Config, F16System, build_initial_state, build_input

ArrayT = TypeVar("ArrayT")


def _evaluate(
    model: fr.CompiledModel[ArrayT], cfg: F16Config
) -> tuple[np.ndarray, np.ndarray]:
    x = build_initial_state(model, cfg)
    u = build_input(model, cfg.initial.control)
    xdot, _, y, _ = model.continuous_fn(0.0, x, model.xd.build(), u, model.p.default())
    return (
        np.asarray(xdot, dtype=float).reshape(-1),
        np.asarray(y, dtype=float).reshape(-1),
    )


def main() -> None:
    cfg = F16Config.default()
    names = ["numpy", "casadi"]
    if find_spec("jax") is not None:
        fr.configure_jax_runtime(
            fr.JaxRuntimePolicy(
                platforms=("cpu",),
                preallocate=False,
                enable_x64=True,
            )
        )
        names.append("jax")
    else:
        print("JAX is not installed; skipping it.")

    results: dict[str, tuple[float, np.ndarray, np.ndarray]] = {}
    for name in names:
        started = perf_counter()
        compiler = fr.Compiler(fr.CompilerSpec(integrator="euler", dt=0.01))
        builder = F16System.build("Root", cfg)
        if name == "numpy":
            xdot, y = _evaluate(compiler.compile(builder, target=fr.targets.numpy), cfg)
        elif name == "casadi":
            xdot, y = _evaluate(
                compiler.compile(builder, target=fr.targets.casadi), cfg
            )
        else:
            xdot, y = _evaluate(compiler.compile(builder, target=fr.targets.jax), cfg)
        compile_ms = (perf_counter() - started) * 1000.0
        results[name] = (
            compile_ms,
            xdot,
            y,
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
