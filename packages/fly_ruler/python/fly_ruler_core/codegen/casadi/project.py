"""从 CasADi 模型生成可检视的独立 C++ 与 PX4 工程。

工程导出是 CasADi 二阶编译的非 Python 分支。它与 native Python 模块共用
`continuous`、`constrain`、`discrete` 三个函数，但把生成的 C 代码包在稳定
的 C++ wrapper 之后。产物是供用户检视和扩展的源码，因此这里让生成过程保持线性、
显式，不把输出的目录树藏在一组目标类之后。
"""

from __future__ import annotations

import json
import re
import shutil
from contextlib import nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from typing import Literal

import casadi as ca
from jinja2 import Environment, FileSystemLoader, StrictUndefined

from ..._core import PyCompiledPlan
from ..._paths import filesystem_path
from ...artifacts import Artifact, ArtifactCachePolicy, ArtifactFile, CodegenProject
from ...artifacts.io import staged_output
from ...artifacts.store import _ArtifactStore
from ...ops import _CallRequirement, _validate_requirements
from ...progress import CompilationVerbosity, _CompilationReporter
from ...runtime.functions import CasadiFunctionSet
from ...runtime.model import ModelDescription, NumericalSettings
from ...targets import CppTarget, Px4Target
from ..python.analysis import _PythonPlanAnalysis
from .blocks import BlockDecision
from .native_lowering import lower_native_program
from .native_resources import emit_resource_adapter
from .persistence import casadi_function_serializations
from .units import emit_c_units, restore_c_units

_TEMPLATE_DIR = Path(__file__).resolve().parent / "templates"


def codegen_project(
    function_set: CasadiFunctionSet,
    description: ModelDescription,
    settings: NumericalSettings,
    upstream: Artifact | None,
    target: CppTarget | Px4Target,
    output_dir: Path,
    *,
    operator_requirements: tuple[_CallRequirement, ...] = (),
    casadi_block_plan: tuple[BlockDecision, ...] = (),
    overwrite: bool,
    artifact_dir: Path,
    plan: PyCompiledPlan,
    analysis: _PythonPlanAnalysis | None = None,
    cache_policy: ArtifactCachePolicy,
    verbosity: CompilationVerbosity,
    color: bool,
) -> CodegenProject:
    """生成、缓存并导出完整的 C++ 或 PX4 源码工程。

    工程有两个位置，用途不同：`cached_project` 在模型 artifact 内按内容寻址且
    不可变，`output_dir` 是可编辑的用户副本。命中缓存时只刷新后者。下面的冷路径
    按文件创建顺序展开，不把每个目录或模板组拆成只用一次的私有辅助函数。

    Args:
        model: CasADi 后端的已编译模型，必须带持久 artifact。
        spec: C++ 工程或 PX4 模块的导出配置。

    Returns:
        描述导出目录、构建提示与编译报告的 CodegenProject。

    Raises:
        ValueError: 模型没有持久化的 CasADi artifact。
    """
    # 这些导入停留在仅 CasADi 所需的执行边界内。仅有 NumPy 的基础安装
    # 也必须能正常 import fly_ruler_core.codegen。

    _validate_requirements(operator_requirements, codegen=True)
    output_dir = output_dir.resolve()
    project_target: Literal["cpp_project", "px4_module"] = (
        "cpp_project" if isinstance(target, CppTarget) else "px4_module"
    )
    spaces = description.spaces

    # CMake 目标名与 PX4 命令名共用这份保守的 C 标识符子集。
    # 该归一化只保留在唯一的调用点：它属于项目组装策略，
    # 而不是可复用的 codegen 抽象。
    project_name = re.sub(r"[^0-9A-Za-z_]+", "_", target.project_name)
    project_name = project_name.strip("_").lower()
    project_name = project_name or "flyruler_model"
    if project_name[0].isdigit():
        project_name = f"m_{project_name}"
    if isinstance(target, Px4Target):
        module_name = (
            re.sub(r"[^0-9A-Za-z_]+", "_", target.module_name).strip("_").lower()
        )
        module_name = module_name or "flyruler_model"
        if module_name[0].isdigit():
            module_name = f"m_{module_name}"
    else:
        module_name = project_name

    model_name = description.name
    reporter = _CompilationReporter(
        "codegen", model_name, project_target, verbosity, color
    )

    # 阶段 1：推导不可变的 artifact 身份。模板内容也计入内容键，
    # 因此即使 FlyRuler 模型本身未变，
    # 改动生成源码也会让旧项目失效。
    store = _ArtifactStore(artifact_dir)
    started = perf_counter()
    project_key = store.content_key(
        {
            "backend": (
                upstream.key
                if upstream is not None
                else store.content_key(casadi_function_serializations(function_set))
            ),
            **(
                {"operators": [item.metadata() for item in operator_requirements]}
                if operator_requirements
                else {}
            ),
            "target": project_target,
            "resource_mode": target.resource_mode,
            "denormal_mode": target.denormal_mode,
            "resource_abi_version": 1,
            "project_name": project_name,
            "module_name": module_name,
            "dt": settings.dt,
            "integrator": settings.integrator,
            "so3_integrator": settings.so3_integrator,
            "prune_unused": settings.prune_unused,
            "casadi_options": settings.casadi._metadata(),
        },
        tuple(sorted(path for path in _TEMPLATE_DIR.rglob("*") if path.is_file()))
        + tuple(sorted(_TEMPLATE_DIR.parent.glob("*.py"))),
    )
    reporter.event(
        "identity",
        "completed",
        elapsed_seconds=perf_counter() - started,
        details={"project_key": project_key[:12]},
        level="debug",
    )
    temporary: TemporaryDirectory[str] | None = None
    if cache_policy == "off":
        temporary = TemporaryDirectory(prefix="flyruler-project-")
        project_dir = Path(temporary.name) / project_key
    else:
        project_dir = store.locate(
            model_name, "project", project_key, upstream=upstream
        )
    project_dir = filesystem_path(project_dir)
    cached_project = project_dir / "project"
    manifest_path = project_dir / "manifest.json"
    artifact: Artifact | None = None
    build_hint = (
        "cmake -S . -B build && cmake --build build"
        if project_target == "cpp_project"
        else f"make px4_sitl EXTERNAL_MODULES_LOCATION={output_dir}"
    )

    templates = Environment(
        loader=FileSystemLoader(_TEMPLATE_DIR),
        undefined=StrictUndefined,
        autoescape=False,
        keep_trailing_newline=True,
    )

    if cache_policy == "readonly" and not manifest_path.is_file():
        raise FileNotFoundError(f"Readonly project cache miss: {manifest_path}")
    if cache_policy != "off":
        project_dir.parent.mkdir(parents=True, exist_ok=True)
    reporter.event(
        "lock",
        "waiting",
        message=str(project_dir.parent / f".{project_key}.lock"),
        level="debug",
    )
    started = perf_counter()
    lock = (
        store.lock(project_dir.parent / f".{project_key}.lock")
        if cache_policy != "off"
        else nullcontext()
    )
    with lock:
        reporter.event("lock", "completed", elapsed_seconds=perf_counter() - started)
        if cache_policy == "rebuild" or not manifest_path.is_file():
            reporter.event(
                "project", "cache_miss", message=str(project_dir), level="summary"
            )
            publication = (
                store.building(project_dir)
                if cache_policy != "off"
                else nullcontext(project_dir)
            )
            with publication as stage_dir:
                cached_project = filesystem_path(stage_dir) / "project"
                # 阶段 2：生成共享的稠密 CasADi C ABI。两种项目目标
                # 都以这三个函数为起点，
                # 之后的差别只在包装层与目录布局。
                cached_project.mkdir(parents=True, exist_ok=True)
                started = perf_counter()

                lowered, resource_plan = lower_native_program(
                    plan, description, settings, function_set, analysis=analysis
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

                unit_plan = emit_c_units(
                    [
                        continuous,
                        constrain,
                        discrete,
                        *([lowered.observe] if lowered.observe is not None else []),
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
                            (cached_project / path).stat().st_size
                            for path in unit_plan.sources
                        )
                        + (cached_project / "units" / "model_internal.h")
                        .stat()
                        .st_size,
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
                    "HAS_OBSERVE": lowered.observe is not None,
                    "OBSERVE_ARG": unit_plan.workspaces[lowered.observe.name()][0]
                    if lowered.observe is not None
                    else 0,
                    "OBSERVE_RES": unit_plan.workspaces[lowered.observe.name()][1]
                    if lowered.observe is not None
                    else 0,
                    "OBSERVE_IW": max(
                        1, unit_plan.workspaces[lowered.observe.name()][2]
                    )
                    if lowered.observe is not None
                    else 1,
                    "OBSERVE_W": max(1, unit_plan.workspaces[lowered.observe.name()][3])
                    if lowered.observe is not None
                    else 1,
                    "HAS_RESOURCES": resource_plan is not None,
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
                    "OUTPUT_DIR": ".",
                }
                model_info: dict[str, object] = {
                    "resource_mode": target.resource_mode,
                    "denormal_mode": target.denormal_mode,
                    "resource_abi_version": 1 if resource_plan is not None else 0,
                    "casadi_options": settings.casadi._metadata(),
                    "casadi_blocks": [
                        decision.details() for decision in casadi_block_plan
                    ],
                    "target": project_target,
                    "prune_unused": settings.prune_unused,
                    "dt": settings.dt,
                    "integrator": settings.integrator,
                    "so3_integrator": settings.so3_integrator,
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
                    shutil.move(
                        cached_project / "combined.c", generated_dir / "combined.c"
                    )
                    shutil.move(
                        cached_project / "combined.h", generated_dir / "combined.h"
                    )
                    shutil.move(cached_project / "units", generated_dir / "units")
                    shutil.move(
                        cached_project / "c_units.zip", generated_dir / "c_units.zip"
                    )
                    shutil.copytree(
                        casadi_headers,
                        cached_project
                        / "third_party"
                        / "casadi"
                        / "include"
                        / "casadi",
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
                    build_hint = "cmake -S . -B build && cmake --build build"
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
                    shutil.move(
                        cached_project / "combined.c", generated_dir / "combined.c"
                    )
                    shutil.move(
                        cached_project / "combined.h", generated_dir / "combined.h"
                    )
                    shutil.move(cached_project / "units", generated_dir / "units")
                    shutil.move(
                        cached_project / "c_units.zip", generated_dir / "c_units.zip"
                    )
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
                            module_dir / f"{module_name}.cpp",
                        ),
                        ("px4_module/README.md.jinja2", cached_project / "README.md"),
                    )
                    build_hint = f"make px4_sitl EXTERNAL_MODULES_LOCATION={output_dir}"

                resource_root = (
                    cached_project if project_target == "cpp_project" else module_dir
                )
                if resource_plan is not None:
                    emit_resource_adapter(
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
                metadata_path.write_text(
                    json.dumps(model_info, indent=2), encoding="utf-8"
                )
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
                        ArtifactFile.WRAPPER_SOURCE: cached_project
                        / "src"
                        / "flyruler_model.cpp",
                        ArtifactFile.CMAKE_PROJECT: cached_project / "CMakeLists.txt",
                        ArtifactFile.MODEL_INFO: cached_project
                        / "metadata"
                        / "model_info.json",
                        ArtifactFile.README: cached_project / "README.md",
                    }
                else:
                    published_module_dir = (
                        cached_project / "src" / "modules" / module_name
                    )
                    published_files = {
                        ArtifactFile.GENERATED_C_SOURCE: published_module_dir
                        / "generated"
                        / "combined.c",
                        ArtifactFile.GENERATED_C_HEADER: published_module_dir
                        / "generated"
                        / "combined.h",
                        ArtifactFile.WRAPPER_SOURCE: published_module_dir
                        / f"{module_name}.cpp",
                        ArtifactFile.CMAKE_PROJECT: cached_project / "CMakeLists.txt",
                        ArtifactFile.MODEL_INFO: published_module_dir
                        / "metadata"
                        / "model_info.json",
                        ArtifactFile.README: cached_project / "README.md",
                    }
                published_files[ArtifactFile.GENERATED_C_UNITS] = (
                    generated_dir / "c_units.zip"
                )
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
                started = perf_counter()
                if cache_policy != "off":
                    artifact = store.publish(
                        stage_dir,
                        kind="project",
                        key=project_key,
                        metadata={
                            "target": project_target,
                            "denormal_mode": target.denormal_mode,
                            "project_name": project_name,
                            "module_name": module_name,
                            "build_hint": "cmake -S . -B build && cmake --build build"
                            if project_target == "cpp_project"
                            else "make px4_sitl EXTERNAL_MODULES_LOCATION=.",
                            "casadi_options": settings.casadi._metadata(),
                            "casadi_blocks": [
                                decision.details() for decision in casadi_block_plan
                            ],
                            "prune_unused": settings.prune_unused,
                            **(
                                {
                                    "operators": [
                                        item.metadata()
                                        for item in operator_requirements
                                    ]
                                }
                                if operator_requirements
                                else {}
                            ),
                        },
                        dependencies=(
                            {upstream.kind: upstream} if upstream is not None else {}
                        ),
                        files=published_files,
                    )
                    reporter.event(
                        "artifact",
                        "completed",
                        elapsed_seconds=perf_counter() - started,
                        message=str(artifact.path),
                        details={"files": len(artifact.files)},
                    )
            cached_project = project_dir / "project"
            if cache_policy != "off":
                artifact = store.open(
                    project_dir, expected_kind="project", cache_hit=False
                )
        else:
            reporter.event(
                "project", "cache_hit", message=str(project_dir), level="summary"
            )
            started = perf_counter()
            artifact = store.open(manifest_path, expected_kind="project")
            reporter.event(
                "restore", "completed", elapsed_seconds=perf_counter() - started
            )

    # 阶段 4：把不可变的缓存条目复制到用户自有的输出树。
    started = perf_counter()
    with staged_output(output_dir, overwrite=overwrite) as staged:
        shutil.copytree(cached_project, staged, dirs_exist_ok=True)

        generated = (
            staged / "generated"
            if project_target == "cpp_project"
            else staged / "src" / "modules" / module_name / "generated"
        )
        restore_c_units(generated / "c_units.zip", generated)
        if project_target == "px4_module":
            (staged / "README.md").write_text(
                templates.get_template("px4_module/README.md.jinja2").render(
                    PROJECT_NAME=project_name,
                    MODULE_NAME=module_name,
                    OUTPUT_DIR=str(output_dir),
                    RESOURCE_MODE=target.resource_mode,
                ),
                encoding="utf-8",
            )
    exported_files = sum(1 for path in output_dir.rglob("*") if path.is_file())
    reporter.event(
        "export",
        "completed",
        elapsed_seconds=perf_counter() - started,
        message=str(output_dir),
        details={"files": exported_files},
    )

    report = reporter.finish(
        details={
            "cache": "hit"
            if artifact and artifact.cache_hit
            else "miss"
            if artifact
            else "off",
            "files": exported_files,
        }
    )
    return CodegenProject(output_dir, project_target, artifact, build_hint, report)
