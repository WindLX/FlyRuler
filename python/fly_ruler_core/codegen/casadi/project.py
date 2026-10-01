"""Generate inspectable standalone C++ and PX4 projects from CasADi models.

Project export is the non-Python branch of CasADi second-stage compilation. It
uses the same ``continuous``, ``constrain``, and ``discrete`` functions as the
native Python module, but packages their generated C code behind a stable C++
wrapper. The output is source code intended for users to inspect and extend;
this module therefore keeps generation linear and explicit instead of hiding
the emitted tree behind a hierarchy of target classes.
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
    """Description of a user-facing exported source tree."""

    output_dir: Path
    target: CodegenProjectTarget
    artifact: Artifact | None
    build_hint: str
    compilation_report: CompilationReport


def codegen_project(
    model: CompiledModel[CasadiArray],
    spec: CppProjectCodegenSpec | Px4ModuleCodegenSpec,
) -> CodegenProject:
    """Generate, cache, and export a complete C++ or PX4 source project.

    A project has two locations with different purposes. ``cached_project`` is
    content-addressed and immutable inside the model artifact; ``output_dir``
    is the user-owned copy that can be edited. On a cache hit only the latter
    copy is refreshed. The cold path below intentionally follows file creation
    order instead of splitting each directory or template group into a private
    one-use helper.
    """
    # Imports stay inside the CasADi-only execution boundary. Merely importing
    # fly_ruler_core.codegen must remain valid for the base NumPy installation.
    import casadi as ca
    from jinja2 import Environment, FileSystemLoader, StrictUndefined

    if model.artifact is None:
        raise ValueError("Project codegen requires a persistent CasADi artifact.")

    # CMake targets and PX4 command names share the conservative C identifier
    # subset. This normalization is kept at its sole call site: it is project
    # assembly policy, not a reusable codegen abstraction.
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

    # Phase 1: derive the immutable artifact identity. Template contents are
    # part of the key, so changing generated source invalidates old projects
    # even when the FlyRuler model itself is unchanged.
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
            # Phase 2: produce the shared dense CasADi C ABI. Both project
            # targets start from exactly these three functions; only their
            # wrapper and directory layout differ below.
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
                    # CasADi 3.8 rejects with_mem unless force_canonical is set.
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

            # CasADi's *_work functions report all four workspace classes. In
            # particular, sz_arg/sz_res include pointer scratch slots used by
            # generated calls to interpolants and other nested Functions; they
            # are not merely aliases for n_in/n_out. The wrapper owns every
            # fixed-size array, so a model step never allocates.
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
                # A standalone project follows conventional include/src/example
                # layout and vendors only CasADi's generated-runtime headers.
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
                # PX4 external modules must live below src/modules/<name> and
                # provide both a root EXTERNAL_MODULES_LOCATION project and a
                # module-local px4_add_module declaration.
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

            # Phase 3: publish only stable, typed entry points. Vendored CasADi
            # headers remain part of the immutable project tree, while public
            # Artifact lookup exposes the files users edit or build directly.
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

    # Phase 4: copy the immutable cache entry to the user-owned output tree.
    # Replacing that tree is intentional: stale generated sources must not be
    # mixed with a newly selected model or target.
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
