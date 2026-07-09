"""
Native code generator for FlyRuler CompiledModel.

Converts a CasADi-based CompiledModel into C code via CasADi's code
generation, then wraps the generated functions with a pybind11 C++
module that supports optional OpenMP batch execution.
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from string import Template

import casadi as ca
import pybind11
from fly_ruler_core import CompiledModel

from .config import CodegenConfig

_NATIVE_DIR = Path(__file__).resolve().parent / "native"
_TEMPLATE_DIR = Path(__file__).resolve().parent / "templates"


def _create_casadi_functions(
    model: CompiledModel[ca.SX],
) -> tuple[ca.Function, ca.Function, ca.Function]:
    """Convert CompiledModel Python closures into CasADi Function objects."""
    n_x = model.n_x
    n_xd = model.n_xd
    n_u = model.n_u
    n_p = model.n_p

    t_sym = ca.SX.sym("t", 1)  # type: ignore[assignment]
    x_sym = ca.SX.sym("x", n_x)  # type: ignore[assignment]
    xd_sym = ca.SX.sym("xd", n_xd)  # type: ignore[assignment]
    u_sym = ca.SX.sym("u", n_u)  # type: ignore[assignment]
    p_sym = ca.SX.sym("p", n_p)  # type: ignore[assignment]

    # continuous_fn
    x_dot, xd_next, y, effects = model.continuous_fn(t_sym, x_sym, xd_sym, u_sym, p_sym)
    ca_continuous = ca.Function(
        "continuous_fn",
        [t_sym, x_sym, xd_sym, u_sym, p_sym],
        [x_dot, xd_next, y, effects],
        ["t", "x", "xd", "u", "p"],
        ["x_dot", "xd_next", "y", "effects"],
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

    # Build one native step from the public discrete function.
    x_next, xd_next_d, _, _ = model.discrete_fn(
        t_sym,
        x_sym,
        xd_sym,
        u_sym,
        p_sym,
    )
    _, _, y_d, effects_d = model.continuous_fn(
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
        ["x_next", "xd_next", "y", "effects"],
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

    n_x = model.n_x
    n_xdot = model.n_xdot
    n_xd = model.n_xd
    n_u = model.n_u
    n_p = model.n_p
    n_y = model.n_y
    n_effects = model.effects.total_size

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
        "n_effects": n_effects,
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
        N_EFFECTS=n_effects,
        BATCH_SIZE=config.batch_size,
        NUM_THREADS=num_threads,
        DT=repr(float(model.dt)),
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


def generate_codegen_project(
    model: CompiledModel[ca.SX],
    config: CodegenConfig,
    output_dir: Path,
) -> dict[str, Path | list[Path] | str]:
    """Generate a standalone C++ or PX4 source project."""

    if config.target == "native_python":
        msg = "generate_codegen_project expects target 'cpp_project' or 'px4_module'"
        raise ValueError(msg)
    if config.target == "px4_module" and (config.vectorize or config.batch_size != 1):
        msg = "px4_module target only supports single-sample non-vectorized codegen"
        raise ValueError(msg)

    output_dir.mkdir(parents=True, exist_ok=True)
    project_name = _sanitize_identifier(config.project_name or "flyruler_model")
    module_name = _sanitize_identifier(config.module_name or project_name)

    ca_continuous, ca_constrain, ca_discrete = _create_casadi_functions(model)
    work_info = _work_info(ca_continuous, ca_constrain, ca_discrete)

    model_info = _write_casadi_c_sources(
        model=model,
        config=config,
        output_dir=output_dir,
        ca_continuous=ca_continuous,
        ca_constrain=ca_constrain,
        ca_discrete=ca_discrete,
        target=config.target,
    )

    dims = _template_values(model, config, project_name, module_name, work_info)

    if config.target == "cpp_project":
        return _emit_cpp_project(output_dir, dims)
    return _emit_px4_module(output_dir, dims, model_info)


def _write_casadi_c_sources(
    *,
    model: CompiledModel[ca.SX],
    config: CodegenConfig,
    output_dir: Path,
    ca_continuous: ca.Function,
    ca_constrain: ca.Function,
    ca_discrete: ca.Function,
    target: str,
) -> dict[str, int | str | bool | None]:
    cg = ca.CodeGenerator("combined.c", {"with_header": True, "with_mem": True})
    cg.add(ca_continuous)
    cg.add(ca_constrain)
    cg.add(ca_discrete)
    cg.generate(str(output_dir) + "/")

    model_info: dict[str, int | str | bool | None] = {
        "target": target,
        "n_x": model.n_x,
        "n_xdot": model.n_xdot,
        "n_xd": model.n_xd,
        "n_u": model.n_u,
        "n_p": model.n_p,
        "n_y": model.n_y,
        "n_effects": model.effects.total_size,
        "batch_size": config.batch_size,
        "num_threads": config.num_threads,
        "vectorize": config.vectorize,
        "build_type": config.build_type,
    }
    (output_dir / "model_info.json").write_text(
        json.dumps(model_info, indent=2), encoding="utf-8"
    )
    return model_info


def _template_values(
    model: CompiledModel[ca.SX],
    config: CodegenConfig,
    project_name: str,
    module_name: str,
    work_info: dict[str, int],
) -> dict[str, str | int]:
    return {
        "PROJECT_NAME": project_name,
        "MODULE_NAME": module_name,
        "N_X": model.n_x,
        "N_XDOT": model.n_xdot,
        "N_XD": model.n_xd,
        "N_U": model.n_u,
        "N_P": model.n_p,
        "N_Y": model.n_y,
        "N_EFFECTS": model.effects.total_size,
        "CONT_IW": max(1, work_info["continuous_iw"]),
        "CONT_W": max(1, work_info["continuous_w"]),
        "CONSTRAIN_IW": max(1, work_info["constrain_iw"]),
        "CONSTRAIN_W": max(1, work_info["constrain_w"]),
        "DISC_IW": max(1, work_info["discrete_iw"]),
        "DISC_W": max(1, work_info["discrete_w"]),
        "OUTPUT_DIR": str(config.output_dir or ""),
    }


def _work_info(
    ca_continuous: ca.Function,
    ca_constrain: ca.Function,
    ca_discrete: ca.Function,
) -> dict[str, int]:
    return {
        "continuous_iw": int(ca_continuous.sz_iw()),
        "continuous_w": int(ca_continuous.sz_w()),
        "constrain_iw": int(ca_constrain.sz_iw()),
        "constrain_w": int(ca_constrain.sz_w()),
        "discrete_iw": int(ca_discrete.sz_iw()),
        "discrete_w": int(ca_discrete.sz_w()),
    }


def _emit_cpp_project(
    output_dir: Path,
    values: dict[str, str | int],
) -> dict[str, Path | list[Path] | str]:
    src_dir = output_dir / "src"
    include_dir = output_dir / "include"
    examples_dir = output_dir / "examples"
    src_dir.mkdir(parents=True, exist_ok=True)
    include_dir.mkdir(parents=True, exist_ok=True)
    examples_dir.mkdir(parents=True, exist_ok=True)

    shutil.move(str(output_dir / "combined.c"), src_dir / "combined.c")
    shutil.move(str(output_dir / "combined.h"), src_dir / "combined.h")
    _copy_casadi_headers(output_dir / "third_party" / "casadi" / "include")

    _render(
        "cpp_project/flyruler_model.hpp.in",
        include_dir / "flyruler_model.hpp",
        values,
    )
    _render(
        "cpp_project/flyruler_model.cpp.in",
        src_dir / "flyruler_model.cpp",
        values,
    )
    _render("cpp_project/CMakeLists.txt.in", output_dir / "CMakeLists.txt", values)
    _render("cpp_project/smoke.cpp.in", examples_dir / "smoke.cpp", values)
    _render("cpp_project/README.md.in", output_dir / "README.md", values)

    return {
        "sources": [src_dir / "combined.c", src_dir / "flyruler_model.cpp"],
        "headers": [src_dir / "combined.h", include_dir / "flyruler_model.hpp"],
        "metadata_path": output_dir / "model_info.json",
        "build_hint": "cmake -S . -B build && cmake --build build",
    }


def _emit_px4_module(
    output_dir: Path,
    values: dict[str, str | int],
    model_info: dict[str, int | str | bool | None],
) -> dict[str, Path | list[Path] | str]:
    module_name = str(values["MODULE_NAME"])
    module_dir = output_dir / "src" / "modules" / module_name
    module_dir.mkdir(parents=True, exist_ok=True)

    shutil.move(str(output_dir / "combined.c"), module_dir / "combined.c")
    shutil.move(str(output_dir / "combined.h"), module_dir / "combined.h")
    shutil.move(str(output_dir / "model_info.json"), module_dir / "model_info.json")
    _copy_casadi_headers(module_dir / "third_party" / "casadi" / "include")

    _render(
        "cpp_project/flyruler_model.hpp.in",
        module_dir / "flyruler_model.hpp",
        values,
    )
    _render(
        "cpp_project/flyruler_model.cpp.in",
        module_dir / "flyruler_model.cpp",
        values,
    )
    _render("px4_module/root_CMakeLists.txt.in", output_dir / "CMakeLists.txt", values)
    _render(
        "px4_module/module_CMakeLists.txt.in",
        module_dir / "CMakeLists.txt",
        values,
    )
    _render("px4_module/module.cpp.in", module_dir / f"{module_name}.cpp", values)
    px4_readme_values = dict(values)
    px4_readme_values["OUTPUT_DIR"] = str(output_dir)
    _render("px4_module/README.md.in", output_dir / "README.md", px4_readme_values)

    metadata_path = module_dir / "model_info.json"
    model_info["project_name"] = str(values["PROJECT_NAME"])
    model_info["module_name"] = module_name
    metadata_path.write_text(json.dumps(model_info, indent=2), encoding="utf-8")

    return {
        "sources": [
            module_dir / "combined.c",
            module_dir / "flyruler_model.cpp",
            module_dir / f"{module_name}.cpp",
        ],
        "headers": [module_dir / "combined.h", module_dir / "flyruler_model.hpp"],
        "metadata_path": metadata_path,
        "build_hint": f"make px4_sitl EXTERNAL_MODULES_LOCATION={output_dir}",
    }


def _render(
    template_name: str,
    output_path: Path,
    values: dict[str, str | int],
) -> None:
    template = Template((_TEMPLATE_DIR / template_name).read_text(encoding="utf-8"))
    output_path.write_text(template.safe_substitute(values), encoding="utf-8")


def _copy_casadi_headers(include_dir: Path) -> None:
    casadi_include = Path(ca.__file__).parent / "include" / "casadi"
    target = include_dir / "casadi"
    if target.exists():
        shutil.rmtree(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(casadi_include, target)


def _sanitize_identifier(value: str) -> str:
    sanitized = re.sub(r"[^0-9A-Za-z_]+", "_", value).strip("_").lower()
    if not sanitized:
        return "flyruler_model"
    if sanitized[0].isdigit():
        sanitized = f"m_{sanitized}"
    return sanitized


def _module_name_from_model(model: CompiledModel[ca.SX]) -> str:
    """Produce a deterministic module name for the generated extension."""
    # Use the system id hash for uniqueness
    import hashlib

    topo = model.plan.routing.dump() if model.plan.routing else ""
    uid = hashlib.sha256(str(topo).encode()).hexdigest()[:8]
    return f"_fly_ruler_native_{uid}"
