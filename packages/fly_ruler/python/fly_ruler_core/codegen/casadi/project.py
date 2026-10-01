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
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter
from typing import Literal

from fly_ruler_core import CompiledModel

from ...artifact_store import _ArtifactStore
from ...artifacts import Artifact, ArtifactFile
from ...progress import CompilationReport, _CompilationReporter
from ...runtime.backend import CasadiArray
from .functions import load_or_create_casadi_functions
from .spec import CppProjectCodegenSpec, Px4ModuleCodegenSpec

type CodegenProjectTarget = Literal["cpp_project", "px4_module"]
_TEMPLATE_DIR = Path(__file__).resolve().parent / "templates"


@dataclass(frozen=True)
class CodegenProject:
    """描述一棵已导出给用户的源码树。"""

    output_dir: Path
    """用户可编辑的工程副本目录。"""
    target: CodegenProjectTarget
    """导出目标类型。"""
    artifact: Artifact | None
    """对应的不可变缓存 artifact，未落盘时为 `None`。"""
    build_hint: str
    """该工程的一行命令提示。"""
    compilation_report: CompilationReport
    """本次导出的编译报告。"""


def codegen_project(
    model: CompiledModel[CasadiArray],
    spec: CppProjectCodegenSpec | Px4ModuleCodegenSpec,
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
    import casadi as ca
    from jinja2 import Environment, FileSystemLoader, StrictUndefined

    if model.artifact is None:
        raise ValueError("Project codegen requires a persistent CasADi artifact.")

    # CMake 目标名与 PX4 命令名共用这份保守的 C 标识符子集。
    # 该归一化只保留在唯一的调用点：它属于项目组装策略，
    # 而不是可复用的 codegen 抽象。
    project_name = re.sub(r"[^0-9A-Za-z_]+", "_", spec.project_name).strip("_").lower()
    project_name = project_name or "flyruler_model"
    if project_name[0].isdigit():
        project_name = f"m_{project_name}"
    if spec.target == "px4_module":
        module_name = (
            re.sub(r"[^0-9A-Za-z_]+", "_", spec.module_name).strip("_").lower()
        )
        module_name = module_name or "flyruler_model"
        if module_name[0].isdigit():
            module_name = f"m_{module_name}"
    else:
        module_name = project_name

    system_artifact = model.artifact.dependency("system")
    declared_name = system_artifact.metadata.get("name")
    model_name = (
        declared_name if isinstance(declared_name, str) else system_artifact.key[:12]
    )
    reporter = _CompilationReporter(
        "codegen", model_name, spec.target, spec.verbosity, spec.color
    )

    # 阶段 1：推导不可变的 artifact 身份。模板内容也计入内容键，
    # 因此即使 FlyRuler 模型本身未变，
    # 改动生成源码也会让旧项目失效。
    system_dir = system_artifact.path.parent
    store = _ArtifactStore(system_dir)
    started = perf_counter()
    project_key = store.content_key(
        {
            "backend": model.artifact.key,
            "target": spec.target,
            "project_name": project_name,
            "module_name": module_name,
        },
        tuple(sorted(_TEMPLATE_DIR.rglob("*.jinja2"))),
    )
    reporter.event(
        "identity",
        "completed",
        elapsed_seconds=perf_counter() - started,
        details={"project_key": project_key[:12]},
        level="debug",
    )
    project_dir = system_dir / "projects" / spec.target / project_key
    cached_project = project_dir / "project"
    manifest_path = project_dir / "manifest.json"

    project_dir.parent.mkdir(parents=True, exist_ok=True)
    reporter.event(
        "lock",
        "waiting",
        message=str(project_dir.parent / f".{project_key}.lock"),
        level="debug",
    )
    started = perf_counter()
    with store.lock(project_dir.parent / f".{project_key}.lock"):
        reporter.event("lock", "completed", elapsed_seconds=perf_counter() - started)
        if not manifest_path.is_file():
            reporter.event(
                "project", "cache_miss", message=str(project_dir), level="summary"
            )
            # 阶段 2：生成共享的稠密 CasADi C ABI。两种项目目标
            # 都以这三个函数为起点，
            # 之后的差别只在包装层与目录布局。
            cached_project.mkdir(parents=True, exist_ok=True)
            started = perf_counter()
            continuous, constrain, discrete = load_or_create_casadi_functions(model)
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
            generator = ca.CodeGenerator(
                "combined.c",
                {
                    "with_header": True,
                    "with_mem": True,
                    "main": False,
                    # 除非设置 force_canonical，否则 CasADi 3.8 会拒绝 with_mem。
                    "force_canonical": True,
                },
            )
            generator.add(continuous)
            generator.add(constrain)
            generator.add(discrete)
            generator.generate(f"{cached_project}/")
            reporter.event(
                "casadi_c",
                "completed",
                elapsed_seconds=perf_counter() - started,
                details={"bytes": (cached_project / "combined.c").stat().st_size},
            )

            # CasADi 的 *_work 函数会报告全部四类工作区尺寸。
            # 特别是 sz_arg/sz_res 还包含生成的 interpolant 等嵌套 Function
            # 调用所需的指针暂存槽，它们并不只是 n_in/n_out 的别名。
            # 包装层持有全部定长数组，
            # 因此单次模型步进不会分配内存。
            values: dict[str, str | int] = {
                "PROJECT_NAME": project_name,
                "MODULE_NAME": module_name,
                "N_X": model.n_x,
                "N_XDOT": model.n_xdot,
                "N_XD": model.n_xd,
                "N_U": model.n_u,
                "N_P": model.n_p,
                "N_Y": model.n_y,
                "N_E": model.n_e,
                "CONT_ARG": int(continuous.sz_arg()),
                "CONT_RES": int(continuous.sz_res()),
                "CONT_IW": max(1, int(continuous.sz_iw())),
                "CONT_W": max(1, int(continuous.sz_w())),
                "CONSTRAIN_ARG": int(constrain.sz_arg()),
                "CONSTRAIN_RES": int(constrain.sz_res()),
                "CONSTRAIN_IW": max(1, int(constrain.sz_iw())),
                "CONSTRAIN_W": max(1, int(constrain.sz_w())),
                "DISC_ARG": int(discrete.sz_arg()),
                "DISC_RES": int(discrete.sz_res()),
                "DISC_IW": max(1, int(discrete.sz_iw())),
                "DISC_W": max(1, int(discrete.sz_w())),
                "OUTPUT_DIR": str(spec.output_dir),
            }
            model_info: dict[str, str | int | None] = {
                "target": spec.target,
                "n_x": model.n_x,
                "n_xdot": model.n_xdot,
                "n_xd": model.n_xd,
                "n_u": model.n_u,
                "n_p": model.n_p,
                "n_y": model.n_y,
                "n_e": model.n_e,
                "batch_size": 1,
                "num_threads": None,
            }

            started = perf_counter()
            templates = Environment(
                loader=FileSystemLoader(_TEMPLATE_DIR),
                undefined=StrictUndefined,
                autoescape=False,
                keep_trailing_newline=True,
            )
            casadi_headers = Path(ca.__file__).parent / "include" / "casadi"
            template_files: tuple[tuple[str, Path], ...]

            if spec.target == "cpp_project":
                # 独立项目采用常规的 include/src/example 布局，
                # 且只随附 CasADi 的 generated-runtime 头文件。
                source_dir = cached_project / "src"
                include_dir = cached_project / "include"
                example_dir = cached_project / "examples"
                source_dir.mkdir(parents=True, exist_ok=True)
                include_dir.mkdir(parents=True, exist_ok=True)
                example_dir.mkdir(parents=True, exist_ok=True)
                shutil.move(cached_project / "combined.c", source_dir / "combined.c")
                shutil.move(cached_project / "combined.h", source_dir / "combined.h")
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
                metadata_path = cached_project / "model_info.json"
                build_hint = "cmake -S . -B build && cmake --build build"
            else:
                # PX4 外部模块必须位于 src/modules/<name> 之下，
                # 并同时提供根级 EXTERNAL_MODULES_LOCATION 工程
                # 与模块内的 px4_add_module 声明。
                module_dir = cached_project / "src" / "modules" / module_name
                module_dir.mkdir(parents=True, exist_ok=True)
                shutil.move(cached_project / "combined.c", module_dir / "combined.c")
                shutil.move(cached_project / "combined.h", module_dir / "combined.h")
                shutil.copytree(
                    casadi_headers,
                    module_dir / "third_party" / "casadi" / "include" / "casadi",
                )
                model_info["project_name"] = project_name
                model_info["module_name"] = module_name
                metadata_path = module_dir / "model_info.json"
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
                    ("px4_module/module.cpp.jinja2", module_dir / f"{module_name}.cpp"),
                    ("px4_module/README.md.jinja2", cached_project / "README.md"),
                )
                build_hint = (
                    f"make px4_sitl EXTERNAL_MODULES_LOCATION={spec.output_dir}"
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
            if spec.target == "cpp_project":
                published_files = {
                    ArtifactFile.GENERATED_C_SOURCE: cached_project
                    / "src"
                    / "combined.c",
                    ArtifactFile.GENERATED_C_HEADER: cached_project
                    / "src"
                    / "combined.h",
                    ArtifactFile.WRAPPER_SOURCE: cached_project
                    / "src"
                    / "flyruler_model.cpp",
                    ArtifactFile.CMAKE_PROJECT: cached_project / "CMakeLists.txt",
                    ArtifactFile.MODEL_INFO: cached_project / "model_info.json",
                    ArtifactFile.README: cached_project / "README.md",
                }
            else:
                published_module_dir = cached_project / "src" / "modules" / module_name
                published_files = {
                    ArtifactFile.GENERATED_C_SOURCE: published_module_dir
                    / "combined.c",
                    ArtifactFile.GENERATED_C_HEADER: published_module_dir
                    / "combined.h",
                    ArtifactFile.WRAPPER_SOURCE: published_module_dir
                    / f"{module_name}.cpp",
                    ArtifactFile.CMAKE_PROJECT: cached_project / "CMakeLists.txt",
                    ArtifactFile.MODEL_INFO: published_module_dir / "model_info.json",
                    ArtifactFile.README: cached_project / "README.md",
                }
            started = perf_counter()
            artifact = store.publish(
                project_dir,
                kind="project",
                key=project_key,
                metadata={
                    "target": spec.target,
                    "project_name": project_name,
                    "module_name": module_name,
                    "build_hint": build_hint,
                },
                dependencies={"backend": model.artifact},
                files=published_files,
            )
            reporter.event(
                "artifact",
                "completed",
                elapsed_seconds=perf_counter() - started,
                message=str(artifact.path),
                details={"files": len(artifact.files)},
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
    # 整体替换该目录是有意为之：过期的生成源码
    # 不得与新选定的模型或目标混在一起。
    started = perf_counter()
    if spec.output_dir.exists():
        shutil.rmtree(spec.output_dir)
    shutil.copytree(cached_project, spec.output_dir)
    exported_files = sum(1 for path in spec.output_dir.rglob("*") if path.is_file())
    reporter.event(
        "export",
        "completed",
        elapsed_seconds=perf_counter() - started,
        message=str(spec.output_dir),
        details={"files": exported_files},
    )

    if spec.target == "cpp_project":
        build_hint = "cmake -S . -B build && cmake --build build"
    else:
        build_hint = f"make px4_sitl EXTERNAL_MODULES_LOCATION={spec.output_dir}"

    report = reporter.finish(
        details={
            "cache": "hit" if artifact.cache_hit else "miss",
            "files": exported_files,
        }
    )
    return CodegenProject(spec.output_dir, spec.target, artifact, build_hint, report)


__all__ = ["CodegenProject", "CodegenProjectTarget"]
