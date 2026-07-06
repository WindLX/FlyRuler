"""
Native code generator for FlyRuler CompiledModel.

Converts a CasADi-based CompiledModel into C code via CasADi's code
generation, then wraps the generated functions with a pybind11 C++
module that supports optional OpenMP batch execution.
"""

from __future__ import annotations

import json
from pathlib import Path
from string import Template

import casadi as ca
import pybind11
from fly_ruler_core import CompiledModel

from .config import CodegenConfig

_NATIVE_DIR = Path(__file__).resolve().parent / "native"


def _create_casadi_functions(
    model: CompiledModel[ca.SX],
) -> tuple[ca.Function, ca.Function, ca.Function]:
    """Convert CompiledModel Python closures into CasADi Function objects."""
    layout = model.plan.layout
    n_x = layout.dimensions.n_continuous_states if layout else 0
    n_xd = layout.dimensions.n_discrete_states if layout else 0
    n_u = layout.dimensions.n_inputs if layout else 0
    n_p = layout.dimensions.n_parameters if layout else 0

    t_sym = ca.SX.sym("t", 1)  # type: ignore[assignment]
    x_sym = ca.SX.sym("x", n_x)  # type: ignore[assignment]
    xd_sym = ca.SX.sym("xd", n_xd)  # type: ignore[assignment]
    u_sym = ca.SX.sym("u", n_u)  # type: ignore[assignment]
    p_sym = ca.SX.sym("p", n_p)  # type: ignore[assignment]

    # continuous_fn
    x_dot, xd_next, y, monitor = model.continuous_fn(t_sym, x_sym, xd_sym, u_sym, p_sym)
    ca_continuous = ca.Function(
        "continuous_fn",
        [t_sym, x_sym, xd_sym, u_sym, p_sym],
        [x_dot, xd_next, y, monitor],
        ["t", "x", "xd", "u", "p"],
        ["x_dot", "xd_next", "y", "monitor"],
    )

    # constrain_fn
    x_constrained = model.constrain_fn(t_sym, x_sym, xd_sym, u_sym, p_sym)
    ca_constrain = ca.Function(
        "constrain_fn",
        [t_sym, x_sym, xd_sym, u_sym, p_sym],
        [x_constrained],
        ["t", "x", "xd", "u", "p"],
        ["x_constrained"],
    )

    # Build one native step.  The public multi-step function does not return
    # the final discrete state, so evaluate continuous_fn once at the new
    # continuous state to recover the same xd/y/effects tuple used internally.
    xs, _, _ = model.discrete_fn(t_sym, x_sym, xd_sym, u_sym, p_sym, n_steps=1)
    x_next = xs[0]
    _, xd_next_d, y_d, effects_d = model.continuous_fn(
        t_sym + model.dt,
        x_next,
        xd_sym,
        u_sym,
        p_sym,
    )
    ca_discrete = ca.Function(
        "discrete_fn",
        [t_sym, x_sym, xd_sym, u_sym, p_sym],
        [x_next, xd_next_d, y_d, effects_d],
        ["t", "x", "xd", "u", "p"],
        ["x_next", "xd_next", "y", "monitor"],
    )

    return ca_continuous, ca_constrain, ca_discrete


def generate_native_code(
    model: CompiledModel[ca.SX],
    config: CodegenConfig,
    output_dir: Path,
    module_name: str | None = None,
) -> Path:
    """Generate C source and build files for the given CompiledModel.

    Args:
        model: A CasADi-based CompiledModel.
        config: Code generation configuration.
        output_dir: Directory where generated sources will be written.

    Returns:
        Path to the generated source directory (same as ``output_dir``).
    """
    output_dir.mkdir(parents=True, exist_ok=True)

    plan = model.plan
    layout = plan.layout
    n_x = layout.dimensions.n_continuous_states if layout else 0
    n_xdot = (
        plan.continuous_tangents_plan.total_size if plan.continuous_tangents_plan else 0
    )
    n_xd = layout.dimensions.n_discrete_states if layout else 0
    n_u = layout.dimensions.n_inputs if layout else 0
    n_p = layout.dimensions.n_parameters if layout else 0
    n_y = layout.dimensions.n_outputs if layout else 0
    n_monitor = plan.effect_layout.total_size

    # 1. Build CasADi functions from the model closures
    ca_continuous, ca_constrain, ca_discrete = _create_casadi_functions(model)

    # 2. Generate C code via CasADi CodeGenerator
    opts = {"with_header": True, "with_mem": True, "main": False}
    cg = ca.CodeGenerator("combined.c", opts)
    cg.add(ca_continuous)
    cg.add(ca_constrain)
    cg.add(ca_discrete)
    cg.generate(str(output_dir) + "/")

    # 3. Write model info JSON (used by tests / debug)
    model_info = {
        "n_x": n_x,
        "n_xdot": n_xdot,
        "n_xd": n_xd,
        "n_u": n_u,
        "n_p": n_p,
        "n_y": n_y,
        "n_monitor": n_monitor,
        "batch_size": config.batch_size,
        "num_threads": config.num_threads,
        "vectorize": config.vectorize,
        "build_type": config.build_type,
    }
    (output_dir / "model_info.json").write_text(
        json.dumps(model_info, indent=2), encoding="utf-8"
    )

    # 4. Generate wrapper.cpp from template file
    if module_name is None:
        module_name = _module_name_from_model(model)
    num_threads = config.num_threads if config.num_threads is not None else 0

    wrapper_template = Template(
        (_NATIVE_DIR / "wrapper.cpp.in").read_text(encoding="utf-8")
    )
    wrapper_cpp = wrapper_template.substitute(
        MODULE_NAME=module_name,
        N_X=n_x,
        N_XDOT=n_xdot,
        N_XD=n_xd,
        N_U=n_u,
        N_P=n_p,
        N_Y=n_y,
        N_MONITOR=n_monitor,
        BATCH_SIZE=config.batch_size,
        NUM_THREADS=num_threads,
    )
    (output_dir / "wrapper.cpp").write_text(wrapper_cpp, encoding="utf-8")

    # 5. Generate CMakeLists.txt from template file
    pybind11_cmake_dir = Path(pybind11.get_cmake_dir())
    casadi_include = Path(ca.__file__).parent / "include"
    enable_openmp = "ON" if config.vectorize else "OFF"

    cmake_template = Template(
        (_NATIVE_DIR / "CMakeLists.txt.in").read_text(encoding="utf-8")
    )
    # safe_substitute leaves unmatched placeholders (e.g. ${CMAKE_BINARY_DIR})
    # intact so that CMake variables are not affected.
    cmake_content = cmake_template.safe_substitute(
        MODULE_NAME=module_name,
        BUILD_TYPE=config.build_type,
        PYBIND11_CMAKE_DIR=str(pybind11_cmake_dir),
        ENABLE_OPENMP=enable_openmp,
        OUTPUT_DIR=str(output_dir),
        CASADI_INCLUDE=str(casadi_include),
    )
    (output_dir / "CMakeLists.txt").write_text(cmake_content, encoding="utf-8")

    return output_dir


def _module_name_from_model(model: CompiledModel[ca.SX]) -> str:
    """Produce a deterministic module name for the generated extension."""
    # Use the system id hash for uniqueness
    import hashlib

    topo = model.plan.routing.dump() if model.plan.routing else ""
    uid = hashlib.sha256(str(topo).encode()).hexdigest()[:8]
    return f"_fly_ruler_native_{uid}"
