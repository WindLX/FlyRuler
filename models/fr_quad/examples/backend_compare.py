"""在 NumPy、CasADi 与可选 JAX 之间比较一次 fr_quad 求值。"""

from importlib.util import find_spec
from pathlib import Path
from time import perf_counter
from typing import TypeVar

import fly_ruler_core as fr
import numpy as np

from fr_quad import QuadRotorConfig, QuadSystem, build_initial_state, load_config

ROOT = Path(__file__).resolve().parent.parent
ArrayT = TypeVar("ArrayT")


def _evaluate(
    model: fr.CompiledModel[ArrayT], cfg: QuadRotorConfig
) -> tuple[np.ndarray, np.ndarray]:
    x = build_initial_state(model, cfg, altitude_agl_m=1.0)
    u = model.u.build(
        {
            "Root::motor_cmds": np.zeros(4),
            "Root::wind_ned": np.zeros(3),
            "Root::sensor_noise": np.zeros(19),
        }
    )
    xdot, _, y, _ = model.continuous_fn(0.0, x, model.xd.build(), u, model.p.default())
    return (
        np.asarray(xdot, dtype=float).reshape(-1),
        np.asarray(y, dtype=float).reshape(-1),
    )


def main() -> None:
    cfg = load_config(ROOT / "config.toml")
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
        compiler = fr.Compiler(
            fr.CompilerSpec(
                integrator="rk4", dt=0.01, artifact_dir=ROOT / "build" / "flyruler"
            )
        )
        builder = QuadSystem.build("Root", cfg)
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
