"""生成独立 C++ 与 PX4 工程内容，文件发布归产物层。"""

from __future__ import annotations

import importlib.metadata
import re
import shutil
from pathlib import Path
from time import perf_counter

import casadi as ca
from jinja2 import Environment, FileSystemLoader, StrictUndefined

from fly_ruler_core.artifacts import ArtifactFile
from fly_ruler_core.artifacts.casadi import CasadiGraph
from fly_ruler_core.artifacts.generation import BlockRepresentation
from fly_ruler_core.artifacts.optimization import OptimizationReport
from fly_ruler_core.artifacts.project import (
    CppInterface,
    ProjectDescription,
    _project_metadata,
)
from fly_ruler_core.artifacts.target import _entry_contracts
from fly_ruler_core.artifacts.types import ArtifactDraft
from fly_ruler_core.codegen.options import CompileOptions
from fly_ruler_core.codegen.python.analysis import _PythonPlanAnalysis
from fly_ruler_core.model.program import ModelProgram
from fly_ruler_core.operation import _CompilationReporter
from fly_ruler_core.targets import CppTarget, Px4Target

from ._project_model import _cpp_model_values, _initialization_resources
from .native_lowering import _lower_native_program
from .native_resources import _emit_resource_adapter
from .units import _emit_c_units

_TEMPLATE_DIR = Path(__file__).resolve().parent / "templates"


def _emit_project(
    program: ModelProgram,
    function_set: CasadiGraph,
    target: CppTarget | Px4Target,
    stage: Path,
    identity: str,
    *,
    options: CompileOptions,
    analysis: _PythonPlanAnalysis | None,
    casadi_block_plan: tuple[BlockRepresentation, ...],
    reporter: _CompilationReporter,
    source_target_key: str | None,
) -> ArtifactDraft:
    """发射工程目录及 ABI 事实，不管理缓存、锁或交付复制。"""
    description, settings, plan = program.layout, program.settings, program.plan
    spaces = description.spaces
    project_target = "cpp_project" if isinstance(target, CppTarget) else "px4_module"
    project_name = (
        re.sub(r"[^0-9A-Za-z_]+", "_", target.project_name).strip("_").lower()
        or "flyruler_model"
    )
    if project_name[0].isdigit():
        project_name = "m_" + project_name
    if isinstance(target, Px4Target):
        module_name = (
            re.sub(r"[^0-9A-Za-z_]+", "_", target.module_name).strip("_").lower()
            or "flyruler_model"
        )
        if module_name[0].isdigit():
            module_name = "m_" + module_name
    else:
        module_name = project_name
    templates = Environment(
        loader=FileSystemLoader(_TEMPLATE_DIR),
        undefined=StrictUndefined,
        autoescape=False,
        keep_trailing_newline=True,
    )
    cached_project = stage
    # 两类工程共享实际可用的 CasADi 入口，差异只在包装层与部署布局。
    cached_project.mkdir(parents=True, exist_ok=True)
    started = perf_counter()

    lowered, resource_plan = _lower_native_program(
        plan,
        description,
        settings,
        function_set,
        analysis=analysis,
        options=options,
    )
    has_kernel_resources = resource_plan is not None
    resource_plan, initial_copies = _initialization_resources(program, resource_plan)
    project_description = ProjectDescription(
        kind="cpp_project" if isinstance(target, CppTarget) else "px4_module",
        name=project_name,
        library_target=f"flyruler::p_{identity}",
        smoke_target=f"frp_{identity}_smoke" if isinstance(target, CppTarget) else None,
        module_target=f"modules__{module_name}"
        if isinstance(target, Px4Target)
        else None,
        cpp=CppInterface._for_project(
            identity,
            external=resource_plan is not None
            and target.resource_mode == "external_npz",
        ),
        module_name=None if isinstance(target, CppTarget) else module_name,
        build_system="cmake" if isinstance(target, CppTarget) else "px4",
        cmake_minimum="3.20" if isinstance(target, CppTarget) else None,
        cxx_standard=17,
        resource_mode=target.resource_mode if resource_plan is not None else "none",
        denormal_mode=target.denormal_mode,
        resource_abi_version=1 if resource_plan is not None else 0,
        generator_version=importlib.metadata.version("fly-ruler"),
        casadi_version=importlib.metadata.version("casadi"),
        source_target_key=source_target_key,
        entries=_entry_contracts(
            program,
            backend="numpy",
            observe_available=lowered.observe is not None,
            source_project=True,
        ),
        optimization=OptimizationReport._from_analysis(
            program.analysis, enabled=options.prune_unused
        ),
        block_decisions=casadi_block_plan,
    )
    continuous, constrain, discrete = (
        lowered.continuous,
        lowered.constrain,
        lowered.discrete,
    )
    reporter.event(
        "casadi_fn",
        "completed",
        elapsed_seconds=perf_counter() - started,
        details={
            "continuous_nodes": int(continuous.n_nodes()),
            "discrete_nodes": int(discrete.n_nodes()),
        },
    )
    started = perf_counter()

    unit_plan = _emit_c_units(
        [
            continuous,
            constrain,
            discrete,
            *([lowered.observe] if lowered.observe is not None else []),
            lowered.flow,
        ],
        cached_project,
        symbol_prefix=project_description.cpp.c_symbol_prefix,
        resource_abi_version=1 if resource_plan is not None else 0,
    )
    reporter.event(
        "casadi_c",
        "completed",
        elapsed_seconds=perf_counter() - started,
        details={
            "bytes": sum(
                (cached_project / path).stat().st_size for path in unit_plan.sources
            )
            + (cached_project / "units" / "model_internal.h").stat().st_size,
            "compilation_units": len(unit_plan.sources),
        },
    )

    # CasADi 的 *_work 函数会报告全部四类工作区尺寸。
    # 特别是 sz_arg/sz_res 还包含生成的 interpolant 等嵌套 Function
    # 调用所需的指针暂存槽，它们并不只是 n_in/n_out 的别名。
    # 包装层持有全部定长数组，
    # 因此单次模型步进不会分配内存。
    cpp_namespace = f"flyruler::generated::p_{identity}"
    public_prefix = f"flyruler/generated/p_{identity}"
    values: dict[str, object] = {
        "IDENTITY": identity,
        "CPP_NAMESPACE": cpp_namespace,
        "CPP_HEADER": project_description.cpp.header,
        "CPP_TYPES_HEADER": public_prefix + "/types.hpp",
        "CPP_TYPE": project_description.cpp.model_type,
        "C_SYMBOLS": unit_plan.symbols,
        "C_SYMBOL_PREFIX": project_description.cpp.c_symbol_prefix,
        "DENORMAL_NAMESPACE": cpp_namespace + "::detail",
        "RESOURCE_NAMESPACE": f"flyruler::generated::r_p_{identity}",
        "RESOURCE_DIRECTORY": f"resources/p_{identity}",
        "RESOURCE_FUNCTION": f"fr_p_{identity}_resources",
        "LIBRARY_TARGET": project_description.library_target,
        "SMOKE_TARGET": project_description.smoke_target,
        "BUILD_SYSTEM": project_description.build_system,
        "DENORMAL_MODE": target.denormal_mode,
        "HAS_RESOURCES": resource_plan is not None,
        "HAS_KERNEL_RESOURCES": has_kernel_resources,
        "RESOURCE_MODE": target.resource_mode,
        "C_SOURCES": unit_plan.sources,
        "PROJECT_NAME": project_name,
        "MODULE_NAME": module_name,
        "N_X": spaces["x"].total_size,
        "N_XDOT": spaces["xdot"].total_size,
        "N_XD": spaces["xd"].total_size,
        "N_U": spaces["u"].total_size,
        "N_P": spaces["p"].total_size,
        "N_Y": spaces["y"].total_size,
        "N_E": spaces["effects"].total_size,
        "CONT_ARG": unit_plan.workspaces[continuous.name()][0],
        "CONT_RES": unit_plan.workspaces[continuous.name()][1],
        "CONT_IW": max(1, unit_plan.workspaces[continuous.name()][2]),
        "CONT_W": max(1, unit_plan.workspaces[continuous.name()][3]),
        "CONSTRAIN_ARG": unit_plan.workspaces[constrain.name()][0],
        "CONSTRAIN_RES": unit_plan.workspaces[constrain.name()][1],
        "CONSTRAIN_IW": max(1, unit_plan.workspaces[constrain.name()][2]),
        "CONSTRAIN_W": max(1, unit_plan.workspaces[constrain.name()][3]),
        "DISC_ARG": unit_plan.workspaces[discrete.name()][0],
        "DISC_RES": unit_plan.workspaces[discrete.name()][1],
        "DISC_IW": max(1, unit_plan.workspaces[discrete.name()][2]),
        "DISC_W": max(1, unit_plan.workspaces[discrete.name()][3]),
    }
    # Capability flags and optional workspaces come from the same published contract.
    for name, function in (("observe", lowered.observe), ("flow", lowered.flow)):
        values[f"HAS_{name.upper()}"] = project_description.entries[name].available
        if function is not None:
            arg, res, iw, work = unit_plan.workspaces[function.name()]
            values.update(
                {
                    f"{name.upper()}_ARG": arg,
                    f"{name.upper()}_RES": res,
                    f"{name.upper()}_IW": max(1, iw),
                    f"{name.upper()}_W": max(1, work),
                }
            )
    values.update(
        _cpp_model_values(program, project_description, identity, initial_copies)
    )
    started = perf_counter()
    model_root = (
        cached_project
        if project_target == "cpp_project"
        else cached_project / "src" / "modules" / module_name
    )
    generated_dir = model_root / "generated"
    public_dir = model_root / "include" / public_prefix
    for directory in (
        generated_dir,
        public_dir,
        model_root / "src",
        model_root / "cmake",
    ):
        directory.mkdir(parents=True, exist_ok=True)
    for filename in ("combined.c", "combined.h", "units", "c_units.zip"):
        shutil.move(cached_project / filename, generated_dir / filename)
    casadi_headers = Path(ca.__file__).parent / "include" / "casadi"
    shutil.copytree(casadi_headers, model_root / "third_party/casadi/include/casadi")
    template_files = [
        ("cpp_project/flyruler_model.hpp.jinja2", public_dir / "model.hpp"),
        ("cpp_project/flyruler_model_types.hpp.jinja2", public_dir / "types.hpp"),
        ("cpp_project/flyruler_model.cpp.jinja2", model_root / "src/model.cpp"),
        ("cpp_project/model.cmake.jinja2", model_root / "cmake/model.cmake"),
    ]
    if project_target == "cpp_project":
        (model_root / "examples").mkdir()
        template_files.extend(
            [
                ("cpp_project/CMakeLists.txt.jinja2", model_root / "CMakeLists.txt"),
                ("cpp_project/smoke.cpp.jinja2", model_root / "examples/smoke.cpp"),
                ("cpp_project/README.md.jinja2", model_root / "README.md"),
            ]
        )
    else:
        template_files.extend(
            [
                (
                    "px4_module/root_CMakeLists.txt.jinja2",
                    cached_project / "CMakeLists.txt",
                ),
                (
                    "px4_module/module_CMakeLists.txt.jinja2",
                    model_root / "CMakeLists.txt",
                ),
                (
                    "px4_module/module.cpp.jinja2",
                    model_root / f"{module_name}_main.cpp",
                ),
                ("px4_module/README.md.jinja2", cached_project / "README.md"),
            ]
        )
    resource_dir = model_root / "resources" / f"p_{identity}"
    if resource_plan is not None:
        _emit_resource_adapter(
            resource_plan,
            model_root,
            identity=f"p_{identity}",
            mode=target.resource_mode,
        )
    for template_name, destination in template_files:
        destination.write_text(
            templates.get_template(template_name).render(**values), encoding="utf-8"
        )
    reporter.event(
        "templates",
        "completed",
        elapsed_seconds=perf_counter() - started,
        details={"files": len(template_files)},
    )
    published_files = {
        ArtifactFile.CPP_HEADER: public_dir / "model.hpp",
        ArtifactFile.GENERATED_C_SOURCE: generated_dir / "combined.c",
        ArtifactFile.GENERATED_C_HEADER: generated_dir / "combined.h",
        ArtifactFile.GENERATED_C_UNITS: generated_dir / "c_units.zip",
        ArtifactFile.WRAPPER_SOURCE: model_root / "src/model.cpp",
        ArtifactFile.CMAKE_PROJECT: cached_project / "CMakeLists.txt",
        ArtifactFile.README: cached_project / "README.md",
    }
    if resource_plan is not None:
        published_files[ArtifactFile.NATIVE_RESOURCE_DESCRIPTION] = (
            resource_dir / "native_resources.json"
        )
        published_files[ArtifactFile.NATIVE_RESOURCE_BUILD] = (
            model_root / "native_resources.zip"
        )
        if target.resource_mode == "external_npz":
            published_files[ArtifactFile.NATIVE_RESOURCES] = (
                resource_dir / "native_resources.npz"
            )

    return ArtifactDraft(
        published_files,
        _project_metadata(project_description, program_key=program.program_key),
    )
