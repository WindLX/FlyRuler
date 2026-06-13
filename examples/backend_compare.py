"""Compare fr_quad CodeGen backends on one continuous dynamics evaluation.

The script compiles the same ``QuadSystem`` with CasADi, NumPy, and JAX
backends, writes the generated source files to the project root, and compares
their numeric outputs at the same initial condition.
"""

from __future__ import annotations

import importlib.util
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter
from typing import Any

import fly_ruler_core as fr
import numpy as np
from fly_ruler_core._core import PyCompiler
from fly_ruler_core.codegen import JAXCodeGen
from fly_ruler_core.core.runtime import NumPyBackend

from fr_quad.config import load_config
from fr_quad.system import QuadSystem, build_initial_state

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DT = 0.01
INTEGRATOR = "rk4"


@dataclass
class BackendResult:
    backend: str
    compile_ms: float
    xdot: np.ndarray
    y: np.ndarray
    effects: np.ndarray
    source_path: Path


def _param_path_to_short(path: str) -> str:
    return path.split("::")[-1] if "::" in path else path


def _build_p_map(
    model: fr.CompiledModel, rb_params: dict[str, np.ndarray]
) -> dict[str, np.ndarray]:
    p_map: dict[str, np.ndarray] = {}
    for key in model.p_keys:
        short = _param_path_to_short(key)
        if short in rb_params:
            p_map[key] = rb_params[short]
    for key in model.p_keys:
        if key not in p_map and "g0" in key:
            p_map[key] = np.array([9.80665])
    return p_map


def _to_numpy(value: Any) -> np.ndarray:
    if hasattr(value, "full"):
        return np.asarray(value.full(), dtype=float).reshape(-1)
    return np.asarray(value, dtype=float).reshape(-1)


def _generated_source_path(backend: str) -> Path:
    return PROJECT_ROOT / f"generated_{backend}_flyruler.py"


def _compile_and_eval(
    backend: str,
    rotor_config: object,
    rb_params: dict[str, np.ndarray],
) -> BackendResult:
    ir = QuadSystem(rotor_config, name="quad")

    t0 = perf_counter()
    model = fr.Compiler(
        fr.CompilerSpec(
            backend=backend,
            integrator=INTEGRATOR,
            dt=DT,
            output_dir=str(PROJECT_ROOT),
        )
    ).compile(ir, backend=NumPyBackend)
    compile_ms = (perf_counter() - t0) * 1000.0

    p0 = model.p.build(_build_p_map(model, rb_params))
    x0 = build_initial_state(model, rotor_config)
    xd0 = model.xd.build()
    u0 = model.u.build({"motor_cmds": np.zeros(4)})

    if backend == "casadi":
        import casadi as ca

        x_sym = ca.SX.sym("x", model.module.n_x)
        xd_sym = ca.SX.sym("xd", model.module.n_xd)
        u_sym = ca.SX.sym("u", model.module.n_u)
        p_sym = ca.SX.sym("p", model.module.n_p)
        xdot_expr, _xd_next_expr, y_expr, effects_expr = model.module.continuous_fn(
            0.0, x_sym, xd_sym, u_sym, p_sym
        )
        fn = ca.Function(
            "quad_continuous",
            [x_sym, xd_sym, u_sym, p_sym],
            [xdot_expr, y_expr, effects_expr],
        )
        xdot, y, effects = fn(x0, xd0, u0, p0)
    else:
        xdot, _xd_next, y, effects = model.continuous_fn(0.0, x0, xd0, u0, p0)

    return BackendResult(
        backend=backend,
        compile_ms=compile_ms,
        xdot=_to_numpy(xdot),
        y=_to_numpy(y),
        effects=_to_numpy(effects),
        source_path=_generated_source_path(backend),
    )


def _generate_jax_source_only(rotor_config: object) -> Path:
    ir = QuadSystem(rotor_config, name="quad")
    plan = PyCompiler.compile_from_builder(ir)
    JAXCodeGen().generate_source(
        plan,
        dt=DT,
        integrator=INTEGRATOR,
        output_dir=str(PROJECT_ROOT),
    )
    return _generated_source_path("jax")


def _max_abs_diff(a: np.ndarray, b: np.ndarray) -> float:
    if a.size == 0 and b.size == 0:
        return 0.0
    return float(np.max(np.abs(a - b)))


def _source_quality_flags(path: Path) -> str:
    src = path.read_text(encoding="utf-8")
    forbidden = [
        "_init_resources",
        "_build_interpolator",
        "_to_list",
        "hasattr",
        "result[\"mass\"]",
        "result['mass']",
    ]
    bad = [token for token in forbidden if token in src]
    return "ok" if not bad else "bad: " + ", ".join(bad)


def main() -> None:
    rotor_config, rb_params = load_config(PROJECT_ROOT / "config.toml")

    backends = ["casadi", "numpy"]
    source_only: list[tuple[str, Path]] = []
    if importlib.util.find_spec("jax") is not None:
        backends.append("jax")
    else:
        print("JAX is not installed; generating JAX source only.")
        source_only.append(("jax", _generate_jax_source_only(rotor_config)))

    results: list[BackendResult] = []
    for backend in backends:
        print(f"Compiling {backend} backend...")
        results.append(_compile_and_eval(backend, rotor_config, rb_params))

    ref = next(r for r in results if r.backend == "numpy")

    print("\nBackend comparison against NumPy")
    print(
        f"{'backend':>8}  {'compile/ms':>10}  {'max|xdot|':>12}  "
        f"{'max|y|':>12}  {'max|effects|':>13}  {'source quality':>16}"
    )
    for result in results:
        print(
            f"{result.backend:>8}  "
            f"{result.compile_ms:10.1f}  "
            f"{_max_abs_diff(result.xdot, ref.xdot):12.3e}  "
            f"{_max_abs_diff(result.y, ref.y):12.3e}  "
            f"{_max_abs_diff(result.effects, ref.effects):13.3e}  "
            f"{_source_quality_flags(result.source_path):>16}"
        )

    print("\nGenerated files:")
    for result in results:
        print(f"  {result.backend}: {result.source_path}")
    for backend, path in source_only:
        print(f"  {backend}: {path} ({_source_quality_flags(path)}, source only)")


if __name__ == "__main__":
    main()
