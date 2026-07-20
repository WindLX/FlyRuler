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
from typing import cast

import casadi as ca
import pybind11
from jinja2 import Environment, FileSystemLoader, StrictUndefined

from fly_ruler_core import CompiledModel
from fly_ruler_core.codegen.casadi_functions import load_or_create_casadi_functions

from .spec import (
    CppProjectCodegenSpec,
    NativeCodegenSpec,
    Px4ModuleCodegenSpec,
)

_NATIVE_DIR = Path(__file__).resolve().parent / "templates" / "native_python"
_TEMPLATE_DIR = Path(__file__).resolve().parent / "templates"
_PROJECT_TEMPLATES = Environment(
    loader=FileSystemLoader(_TEMPLATE_DIR),
    undefined=StrictUndefined,
    autoescape=False,
    keep_trailing_newline=True,
)


def generate_native_code(
    model: CompiledModel[ca.SX],
    config: NativeCodegenSpec,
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
    ca_continuous, ca_constrain, ca_discrete = load_or_create_casadi_functions(model)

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
        "build_type": config.build_type,
    }
    (output_dir / "model_info.json").write_text(
        json.dumps(model_info, indent=2), encoding="utf-8"
    )

    # 4. Generate wrapper.cpp from template file
    if module_name is None:
        module_name = _module_name_from_model(model)
    num_threads = config.num_threads if config.num_threads is not None else 0

    environment = Environment(
        loader=FileSystemLoader(_NATIVE_DIR),
        undefined=StrictUndefined,
        autoescape=False,
    )
    wrapper_cpp = environment.get_template("wrapper.cpp.jinja2").render(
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
    enable_openmp = "ON" if config.batch_size > 1 else "OFF"
    cmake_content = environment.get_template("CMakeLists.txt.jinja2").render(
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
    config: CppProjectCodegenSpec | Px4ModuleCodegenSpec,
    output_dir: Path,
) -> dict[str, Path | list[Path] | str]:
    """Generate a standalone C++ or PX4 source project."""

    output_dir.mkdir(parents=True, exist_ok=True)
    project_name = sanitize_codegen_identifier(config.project_name)
    target = config.target
    module_name = sanitize_codegen_identifier(
        cast(Px4ModuleCodegenSpec, config).module_name
        if target == "px4_module"
        else project_name
    )

    ca_continuous, ca_constrain, ca_discrete = load_or_create_casadi_functions(model)
    work_info = _work_info(ca_continuous, ca_constrain, ca_discrete)

    model_info = _write_casadi_c_sources(
        model=model,
        config=config,
        output_dir=output_dir,
        ca_continuous=ca_continuous,
        ca_constrain=ca_constrain,
        ca_discrete=ca_discrete,
        target=target,
    )

    dims = _template_values(model, config, project_name, module_name, work_info)

    if target == "cpp_project":
        return _emit_cpp_project(output_dir, dims)
    return _emit_px4_module(output_dir, dims, model_info)


def _write_casadi_c_sources(
    *,
    model: CompiledModel[ca.SX],
    config: CppProjectCodegenSpec | Px4ModuleCodegenSpec,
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
        "batch_size": 1,
        "num_threads": None,
    }
    (output_dir / "model_info.json").write_text(
        json.dumps(model_info, indent=2), encoding="utf-8"
    )
    return model_info


def _template_values(
    model: CompiledModel[ca.SX],
    config: CppProjectCodegenSpec | Px4ModuleCodegenSpec,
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
        "OUTPUT_DIR": str(config.output_dir),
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
        "cpp_project/flyruler_model.hpp.jinja2",
        include_dir / "flyruler_model.hpp",
        values,
    )
    _render(
        "cpp_project/flyruler_model.cpp.jinja2",
        src_dir / "flyruler_model.cpp",
        values,
    )
    _render("cpp_project/CMakeLists.txt.jinja2", output_dir / "CMakeLists.txt", values)
    _render("cpp_project/smoke.cpp.jinja2", examples_dir / "smoke.cpp", values)
    _render("cpp_project/README.md.jinja2", output_dir / "README.md", values)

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
        "cpp_project/flyruler_model.hpp.jinja2",
        module_dir / "flyruler_model.hpp",
        values,
    )
    _render(
        "cpp_project/flyruler_model.cpp.jinja2",
        module_dir / "flyruler_model.cpp",
        values,
    )
    _render(
        "px4_module/root_CMakeLists.txt.jinja2", output_dir / "CMakeLists.txt", values
    )
    _render(
        "px4_module/module_CMakeLists.txt.jinja2",
        module_dir / "CMakeLists.txt",
        values,
    )
    _render("px4_module/module.cpp.jinja2", module_dir / f"{module_name}.cpp", values)
    px4_readme_values = dict(values)
    px4_readme_values["OUTPUT_DIR"] = str(output_dir)
    _render("px4_module/README.md.jinja2", output_dir / "README.md", px4_readme_values)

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
    output_path.write_text(
        _PROJECT_TEMPLATES.get_template(template_name).render(**values),
        encoding="utf-8",
    )


def _copy_casadi_headers(include_dir: Path) -> None:
    casadi_include = Path(ca.__file__).parent / "include" / "casadi"
    target = include_dir / "casadi"
    if target.exists():
        shutil.rmtree(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(casadi_include, target)


def sanitize_codegen_identifier(value: str) -> str:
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
