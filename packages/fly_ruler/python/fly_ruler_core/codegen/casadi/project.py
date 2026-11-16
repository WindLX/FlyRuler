"""生成独立 C++ 与 PX4 工程内容，文件发布归产物层。"""

from __future__ import annotations

import importlib.metadata
import json
import re
import shutil
from dataclasses import asdict
from pathlib import Path
from time import perf_counter

import casadi as ca
from jinja2 import Environment, FileSystemLoader, StrictUndefined

from fly_ruler_core.artifacts import ArtifactFile
from fly_ruler_core.artifacts.casadi import CasadiGraph
from fly_ruler_core.artifacts.generation import BlockRepresentation
from fly_ruler_core.artifacts.optimization import OptimizationReport
from fly_ruler_core.artifacts.project import ProjectDescription, _project_metadata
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
    project_key = identity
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
        library_target=project_name
        if isinstance(target, CppTarget)
        else f"modules__{module_name}",
        module_name=None if isinstance(target, CppTarget) else module_name,
        build_system="cmake" if isinstance(target, CppTarget) else "px4",
        cmake_minimum="3.20" if isinstance(target, CppTarget) else None,
        cxx_standard=17,
        resource_mode=target.resource_mode,
        denormal_mode=target.denormal_mode,
        resource_abi_version=1 if resource_plan is not None else 0,
        generator_version=importlib.metadata.version("fly-ruler"),
        casadi_version=importlib.metadata.version("casadi"),
        source_target_key=source_target_key,
        entries=_entry_contracts(
            program,
            backend="numpy",
            observe_available=lowered.observe is not None,
            flow_available=lowered.flow is not None,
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
            *([lowered.flow] if lowered.flow is not None else []),
        ],
        cached_project,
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
    values: dict[str, object] = {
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
    model_info: dict[str, object] = {
        "resource_mode": target.resource_mode,
        "denormal_mode": target.denormal_mode,
        "resource_abi_version": 1 if resource_plan is not None else 0,
        "casadi_options": options.casadi._metadata(),
        "casadi_blocks": [decision._metadata() for decision in casadi_block_plan],
        "target": project_target,
        "prune_unused": options.prune_unused,
        "settings": asdict(settings),
        "n_x": spaces["x"].total_size,
        "n_xdot": spaces["xdot"].total_size,
        "n_xd": spaces["xd"].total_size,
        "n_u": spaces["u"].total_size,
        "n_p": spaces["p"].total_size,
        "n_y": spaces["y"].total_size,
        "n_e": spaces["effects"].total_size,
        "batch_size": 1,
        "num_threads": None,
    }

    started = perf_counter()
    casadi_headers = Path(ca.__file__).parent / "include" / "casadi"
    template_files: tuple[tuple[str, Path], ...]

    if project_target == "cpp_project":
        # 独立项目采用常规的 include/src/example 布局，
        # 且只随附 CasADi 的 generated-runtime 头文件。
        source_dir = cached_project / "src"
        generated_dir = cached_project / "generated"
        include_dir = cached_project / "include"
        example_dir = cached_project / "examples"
        metadata_dir = cached_project / "metadata"
        source_dir.mkdir(parents=True, exist_ok=True)
        generated_dir.mkdir(parents=True, exist_ok=True)
        include_dir.mkdir(parents=True, exist_ok=True)
        example_dir.mkdir(parents=True, exist_ok=True)
        metadata_dir.mkdir(parents=True, exist_ok=True)
        shutil.move(cached_project / "combined.c", generated_dir / "combined.c")
        shutil.move(cached_project / "combined.h", generated_dir / "combined.h")
        shutil.move(cached_project / "units", generated_dir / "units")
        shutil.move(cached_project / "c_units.zip", generated_dir / "c_units.zip")
        shutil.copytree(
            casadi_headers,
            cached_project / "third_party" / "casadi" / "include" / "casadi",
        )
        template_files = (
            (
                "cpp_project/flyruler_model.hpp.jinja2",
                include_dir / "flyruler_model.hpp",
            ),
            (
                "cpp_project/flyruler_model.cpp.jinja2",
                source_dir / "flyruler_model.cpp",
            ),
            (
                "cpp_project/CMakeLists.txt.jinja2",
                cached_project / "CMakeLists.txt",
            ),
            ("cpp_project/smoke.cpp.jinja2", example_dir / "smoke.cpp"),
            ("cpp_project/README.md.jinja2", cached_project / "README.md"),
        )
        metadata_path = metadata_dir / "model_info.json"
    else:
        # PX4 外部模块必须位于 src/modules/<name> 之下，
        # 并同时提供根级 EXTERNAL_MODULES_LOCATION 工程
        # 与模块内的 px4_add_module 声明。
        module_dir = cached_project / "src" / "modules" / module_name
        generated_dir = module_dir / "generated"
        metadata_dir = module_dir / "metadata"
        module_dir.mkdir(parents=True, exist_ok=True)
        generated_dir.mkdir(parents=True, exist_ok=True)
        metadata_dir.mkdir(parents=True, exist_ok=True)
        shutil.move(cached_project / "combined.c", generated_dir / "combined.c")
        shutil.move(cached_project / "combined.h", generated_dir / "combined.h")
        shutil.move(cached_project / "units", generated_dir / "units")
        shutil.move(cached_project / "c_units.zip", generated_dir / "c_units.zip")
        shutil.copytree(
            casadi_headers,
            module_dir / "third_party" / "casadi" / "include" / "casadi",
        )
        model_info["project_name"] = project_name
        model_info["module_name"] = module_name
        metadata_path = metadata_dir / "model_info.json"
        template_files = (
            (
                "cpp_project/flyruler_model.hpp.jinja2",
                module_dir / "flyruler_model.hpp",
            ),
            (
                "cpp_project/flyruler_model.cpp.jinja2",
                module_dir / "flyruler_model.cpp",
            ),
            (
                "px4_module/root_CMakeLists.txt.jinja2",
                cached_project / "CMakeLists.txt",
            ),
            (
                "px4_module/module_CMakeLists.txt.jinja2",
                module_dir / "CMakeLists.txt",
            ),
            (
                "px4_module/module.cpp.jinja2",
                module_dir / f"{module_name}_main.cpp",
            ),
            ("px4_module/README.md.jinja2", cached_project / "README.md"),
        )

    template_files = (
        *template_files,
        (
            "cpp_project/flyruler_model_types.hpp.jinja2",
            (include_dir if project_target == "cpp_project" else module_dir)
            / "flyruler_model_types.hpp",
        ),
    )
    resource_root = cached_project if project_target == "cpp_project" else module_dir
    if resource_plan is not None:
        _emit_resource_adapter(
            resource_plan,
            resource_root,
            identity=project_key,
            mode=target.resource_mode,
        )
    for template_name, destination in template_files:
        destination.write_text(
            templates.get_template(template_name).render(**values),
            encoding="utf-8",
        )
    metadata_path.write_text(json.dumps(model_info, indent=2), encoding="utf-8")
    reporter.event(
        "templates",
        "completed",
        elapsed_seconds=perf_counter() - started,
        details={"files": len(template_files) + 1},
    )

    # 阶段 3：只发布稳定且有类型的入口。随附的 CasADi
    # 头文件留在不可变的项目树中，公开的 Artifact
    # 查找只暴露用户直接编辑或构建的文件。
    if project_target == "cpp_project":
        published_files = {
            ArtifactFile.GENERATED_C_SOURCE: cached_project
            / "generated"
            / "combined.c",
            ArtifactFile.GENERATED_C_HEADER: cached_project
            / "generated"
            / "combined.h",
            ArtifactFile.WRAPPER_SOURCE: cached_project / "src" / "flyruler_model.cpp",
            ArtifactFile.CMAKE_PROJECT: cached_project / "CMakeLists.txt",
            ArtifactFile.DEPLOYMENT_INFO: cached_project
            / "metadata"
            / "model_info.json",
            ArtifactFile.README: cached_project / "README.md",
        }
    else:
        published_module_dir = cached_project / "src" / "modules" / module_name
        published_files = {
            ArtifactFile.GENERATED_C_SOURCE: published_module_dir
            / "generated"
            / "combined.c",
            ArtifactFile.GENERATED_C_HEADER: published_module_dir
            / "generated"
            / "combined.h",
            ArtifactFile.WRAPPER_SOURCE: published_module_dir
            / f"{module_name}_main.cpp",
            ArtifactFile.CMAKE_PROJECT: cached_project / "CMakeLists.txt",
            ArtifactFile.DEPLOYMENT_INFO: published_module_dir
            / "metadata"
            / "model_info.json",
            ArtifactFile.README: cached_project / "README.md",
        }
    published_files[ArtifactFile.GENERATED_C_UNITS] = generated_dir / "c_units.zip"
    if resource_plan is not None:
        published_files[ArtifactFile.NATIVE_RESOURCE_DESCRIPTION] = (
            resource_root / "resources" / "native_resources.json"
        )
        published_files[ArtifactFile.NATIVE_RESOURCE_BUILD] = (
            resource_root / "native_resources.zip"
        )
        if target.resource_mode == "external_npz":
            published_files[ArtifactFile.NATIVE_RESOURCES] = (
                resource_root / "resources" / "native_resources.npz"
            )

    return ArtifactDraft(
        published_files,
        _project_metadata(project_description, program_key=program.program_key),
    )
