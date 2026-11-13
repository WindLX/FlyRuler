"""生成原生扩展所需的 C 内核、C++ 包装与 CMake 源码，不负责数值绑定。"""

from __future__ import annotations

import json
from pathlib import Path
from time import perf_counter

import casadi as ca
import pybind11
from jinja2 import Environment, FileSystemLoader, StrictUndefined

from fly_ruler_core._core import PyCompiledPlan
from fly_ruler_core._filesystem import _filesystem_path
from fly_ruler_core.artifacts.casadi import CasadiGraph
from fly_ruler_core.codegen.options import CompileOptions
from fly_ruler_core.codegen.python.analysis import _PythonPlanAnalysis
from fly_ruler_core.model.description import ModelDescription
from fly_ruler_core.model.settings import ModelSettings
from fly_ruler_core.operation import _CompilationReporter
from fly_ruler_core.targets import NativeBatchTarget, NativeTarget

from .native_lowering import _lower_native_program
from .native_resources import _emit_resource_adapter
from .units import _emit_c_units

_NATIVE_TEMPLATE_DIR = Path(__file__).resolve().parent / "templates" / "native_python"


def _cmake_path(path: str | Path) -> str:
    """把本地路径渲染成 CMake 代码里的正斜杠形式。

    CMake 解析带引号的字符串时把反斜杠当转义字符，Windows 路径
    `D:\\a\\_temp\\...` 会因 `\\a` 报 `Invalid character escape`；而 CMake
    在 Windows 上同样接受正斜杠，因此渲染前统一换算。

    Args:
        path: 本地路径。

    Returns:
        以 `/` 分隔的等价路径字符串。
    """
    return str(path).replace("\\", "/")


def _native_target_name(target: NativeTarget | NativeBatchTarget) -> str:
    """按标量或固定批量形态选择稳定的原生目标名。"""
    return "native" if isinstance(target, NativeTarget) else "native_batch"


def _native_target_batch_size(target: NativeTarget | NativeBatchTarget) -> int:
    """返回包装模板使用的批大小；标量原生目标采用一个实例。"""
    return 1 if isinstance(target, NativeTarget) else target.batch_size


def _native_target_num_threads(target: NativeTarget | NativeBatchTarget) -> int | None:
    """返回批量目标的显式线程选择；标量目标不请求并行调度。"""
    return None if isinstance(target, NativeTarget) else target.num_threads


def _generate_native_code(
    function_set: CasadiGraph,
    description: ModelDescription,
    settings: ModelSettings,
    target: NativeTarget | NativeBatchTarget,
    output_dir: Path,
    module_name: str,
    reporter: _CompilationReporter,
    *,
    plan: PyCompiledPlan,
    analysis: _PythonPlanAnalysis | None = None,
    options: CompileOptions,
) -> Path:
    """把已有函数图、资源布局和规范模型描述发射为 C 内核、C++ 包装及构建源码。"""
    output_dir = _filesystem_path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    started = perf_counter()
    reporter.event("casadi_lowering", "started")
    lowered, resource_plan = _lower_native_program(
        plan,
        description,
        settings,
        function_set,
        analysis=analysis,
        options=options,
    )
    reporter.event(
        "casadi_lowering",
        "completed",
        elapsed_seconds=perf_counter() - started,
        details={
            "native_resources": resource_plan is not None,
            "resource_abi_version": 1 if resource_plan is not None else 0,
            "observe_available": lowered.observe is not None,
        },
    )
    graph = lowered
    if resource_plan is not None:
        started = perf_counter()
        reporter.event("native_resources", "started")
        _emit_resource_adapter(
            resource_plan, output_dir, identity=module_name, mode=target.resource_mode
        )
        reporter.event(
            "native_resources",
            "completed",
            elapsed_seconds=perf_counter() - started,
            details={
                "mode": target.resource_mode,
                "bytes": resource_plan.symbol.numel() * 8,
            },
        )
    started = perf_counter()
    reporter.event("casadi_c", "started")

    functions = [graph.continuous, graph.constrain, graph.discrete]
    if graph.flow is not None:
        functions.append(graph.flow)
    if graph.observe is not None:
        functions.append(graph.observe)
    unit_plan = _emit_c_units(
        functions,
        output_dir,
        resource_abi_version=1 if resource_plan is not None else 0,
    )
    reporter.event(
        "casadi_c",
        "completed",
        elapsed_seconds=perf_counter() - started,
        details={
            "bytes": sum(
                (output_dir / path).stat().st_size for path in unit_plan.sources
            )
            + (output_dir / "units" / "model_internal.h").stat().st_size,
            "compilation_units": len(unit_plan.sources),
        },
    )
    started = perf_counter()
    spaces = description.spaces
    batch_size = _native_target_batch_size(target)
    num_threads = _native_target_num_threads(target)
    build_type = target.build_type
    dimensions = {
        "resource_abi_version": 1 if resource_plan is not None else 0,
        "observe_available": graph.observe is not None,
        "resource_mode": target.resource_mode,
        "denormal_mode": target.denormal_mode,
        "target": _native_target_name(target),
        "n_x": spaces["x"].total_size,
        "n_xdot": spaces["xdot"].total_size,
        "n_xd": spaces["xd"].total_size,
        "n_u": spaces["u"].total_size,
        "n_p": spaces["p"].total_size,
        "n_y": spaces["y"].total_size,
        "n_e": spaces["effects"].total_size,
        "batch_size": batch_size,
        "num_threads": num_threads,
        "build_type": build_type,
        "dt": settings.dt,
        "prune_unused": options.prune_unused,
    }
    (output_dir / "model_info.json").write_text(
        json.dumps(dimensions, indent=2), encoding="utf-8"
    )
    templates = Environment(
        loader=FileSystemLoader(_NATIVE_TEMPLATE_DIR.parent),
        undefined=StrictUndefined,
        autoescape=False,
        keep_trailing_newline=True,
    )
    values = {
        "DENORMAL_MODE": target.denormal_mode,
        "HAS_RESOURCES": resource_plan is not None,
        "MODULE_NAME": module_name,
        "N_X": spaces["x"].total_size,
        "N_XDOT": spaces["xdot"].total_size,
        "N_XD": spaces["xd"].total_size,
        "N_U": spaces["u"].total_size,
        "N_P": spaces["p"].total_size,
        "N_Y": spaces["y"].total_size,
        "N_E": spaces["effects"].total_size,
        "BATCH_SIZE": batch_size,
        "IS_BATCH": "true" if isinstance(target, NativeBatchTarget) else "false",
        "NUM_THREADS": num_threads or 0,
        "DT": repr(float(settings.dt)),
        "HAS_OBSERVE": graph.observe is not None,
        "HAS_FLOW": graph.flow is not None,
        "FLOW_NAME": graph.flow.name() if graph.flow is not None else "",
    }
    (output_dir / "wrapper.cpp").write_text(
        templates.get_template("native_python/wrapper.cpp.jinja2").render(**values),
        encoding="utf-8",
    )
    (output_dir / "CMakeLists.txt").write_text(
        templates.get_template("native_python/CMakeLists.txt.jinja2").render(
            C_SOURCES=unit_plan.sources,
            MODULE_NAME=module_name,
            BUILD_TYPE=build_type,
            PYBIND11_CMAKE_DIR=_cmake_path(Path(pybind11.get_cmake_dir())),
            ENABLE_OPENMP="ON" if batch_size > 1 else "OFF",
            OUTPUT_DIR="${CMAKE_CURRENT_SOURCE_DIR}",
            CASADI_INCLUDE=_cmake_path(Path(ca.__file__).parent / "include"),
            HAS_RESOURCES=resource_plan is not None,
            RESOURCE_MODE=target.resource_mode,
        ),
        encoding="utf-8",
    )
    reporter.event(
        "native_source",
        "completed",
        elapsed_seconds=perf_counter() - started,
        details={"directory": str(output_dir)},
    )
    return output_dir


def _native_module_name(native_key: str, target_name: str) -> str:
    """由目标种类和内容身份前缀构造扩展名，区分同进程装载的不同生成目标。"""
    return f"_fly_ruler_{target_name}_{native_key[:16]}"
