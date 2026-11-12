"""Artifact publication owns staging, closure copying and atomic replacement."""

from __future__ import annotations

import hashlib
import shutil
from collections.abc import Callable, Generator, Mapping
from contextlib import contextmanager
from pathlib import Path
from subprocess import SubprocessError
from tempfile import mkdtemp
from typing import TYPE_CHECKING

from fly_ruler_core._filesystem import copy_file, filesystem_path, normalized_path
from fly_ruler_core.artifacts._assets import read_assets, write_assets
from fly_ruler_core.compiler.options import CompileOptions
from fly_ruler_core.model.operators import _CallRequirement
from fly_ruler_core.model.program import ModelProgram, TargetProgram
from fly_ruler_core.operation import (
    CompilationReport,
    OperationContext,
    _CompilationReporter,
)

from .description import _effects_layout, describe_program
from .store import _ArtifactStore
from .types import Artifact, ArtifactDraft, ArtifactFile

if TYPE_CHECKING:
    from fly_ruler_core._core import PyCompiledPlan
    from fly_ruler_core.model.declaration import ModelDeclaration
    from fly_ruler_core.model.settings import ModelSettings
    from fly_ruler_core.targets import CppTarget, Px4Target


@contextmanager
def staged_output(
    output_dir: Path,
    *,
    overwrite: bool,
    require_manifest: bool = False,
    retain_failed: bool = False,
) -> Generator[Path, None, None]:
    """Commit a complete sibling tree; failures keep the previous destination."""
    destination = filesystem_path(normalized_path(output_dir))
    if destination.exists():
        if not destination.is_dir():
            raise NotADirectoryError(destination)
        if any(destination.iterdir()) and not overwrite:
            raise FileExistsError(f"Output directory is not empty: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(mkdtemp(prefix=".stage-", dir=destination.parent))
    previous = stage.with_name(stage.name + ".previous")
    committed = False
    try:
        yield normalized_path(stage)
        if require_manifest and not (stage / "manifest.json").is_file():
            raise FileNotFoundError(f"Incomplete artifact publication: {stage}")
        if destination.exists():
            destination.rename(previous)
        try:
            stage.rename(destination)
        except OSError:
            if previous.exists():
                previous.rename(destination)
            raise
        committed = True
    except (OSError, ValueError, RuntimeError, SubprocessError) as error:
        if retain_failed:
            error.add_note(
                f"FlyRuler build files/logs retained at {normalized_path(stage)}"
            )
        raise
    finally:
        if stage.exists() and (committed or not retain_failed):
            shutil.rmtree(stage)
        if committed and previous.exists():
            shutil.rmtree(previous)


def copy_closed(
    artifact: Artifact, output_dir: str | Path, *, overwrite: bool = False
) -> Path:
    """Copy the declared closure without dependencies outside the destination."""
    from dataclasses import replace

    artifact = replace(
        _ArtifactStore(artifact.path.parent).open(artifact.path), _owner=artifact._owner
    )
    destination = normalized_path(output_dir)
    if destination == artifact.path:
        return destination
    with staged_output(destination, overwrite=overwrite) as stage:
        store = _ArtifactStore(stage)
        files: dict[ArtifactFile, Path] = {}
        for role, original in artifact.files.items():
            path = stage / "files" / role.value / original.name
            path.parent.mkdir(parents=True, exist_ok=True)
            copy_file(original, path, stage="save_artifact_closure")
            files[role] = path
        store.publish(
            stage,
            kind=artifact.kind,
            key=artifact.key,
            metadata=artifact.metadata,
            dependencies={},
            files=files,
        )
    return destination


def save(
    value: ModelProgram | TargetProgram[object],
    *,
    output_dir: str | Path,
    overwrite: bool = False,
) -> Path:
    if isinstance(value, TargetProgram):
        return copy_closed(value.artifact, output_dir, overwrite=overwrite)
    if not isinstance(value, ModelProgram):
        raise TypeError(
            "save requires ModelProgram or TargetProgram, not a runtime instance"
        )
    destination = normalized_path(output_dir)
    with staged_output(destination, overwrite=overwrite) as stage:
        store = _ArtifactStore(stage)
        files = _write_model(value, stage)
        metadata = _model_metadata(value)
        store.publish(
            stage,
            kind="model-program",
            key=store.content_key(metadata),
            metadata=metadata,
            dependencies={},
            files=files,
        )
    return destination


__all__: list[str] = []


def _model_metadata(program: ModelProgram) -> dict[str, object]:
    return {
        "name": program.name,
        "plan_key": program.plan_key,
        "effects_layout": _effects_layout(program),
        "dt": program.settings.dt,
        "integrator": program.settings.integrator,
        "so3_integrator": program.settings.so3_integrator,
    }


def _write_model(
    program: ModelProgram,
    stage: Path,
    *,
    options: CompileOptions | None = None,
    target: Mapping[str, object] | None = None,
    model_dir: Path | None = None,
    description_path: Path | None = None,
) -> dict[ArtifactFile, Path]:
    """Write the single model-fact projection shared by all closed deliveries."""
    from dataclasses import asdict

    store = _ArtifactStore(stage)
    directory = model_dir or stage / "model"
    files = {
        ArtifactFile.SYSTEM_IR: directory / "system_ir.json",
        ArtifactFile.COMPILED_PLAN: directory / "compiled_plan.bin.zst",
        ArtifactFile.MODEL_INFO: description_path or directory / "description.json",
        ArtifactFile.LAYOUT: directory / "layout.json",
    }
    store.write_json(files[ArtifactFile.SYSTEM_IR], dict(program.system_ir))
    store.write_bytes(files[ArtifactFile.COMPILED_PLAN], program.plan_bytes)
    store.write_json(
        files[ArtifactFile.MODEL_INFO],
        describe_program(program, options=options, target=target),
    )
    store.write_json(
        files[ArtifactFile.LAYOUT],
        {
            kind: {
                "kind": space.kind,
                "total_size": space.total_size,
                "variables": [
                    {
                        **{
                            key: value
                            for key, value in asdict(info).items()
                            if key != "dim"
                        },
                        "shape": info.dim,
                    }
                    for info in space.infos
                ],
            }
            for kind, space in program.description.spaces.items()
        },
    )
    if program.assets:
        arrays = directory / "assets.npz"
        write_assets(arrays, program.assets)
        files[ArtifactFile.ASSETS] = arrays
    return files


def _target_inputs(
    program: ModelProgram, target: object, options: CompileOptions
) -> tuple[dict[str, object], tuple[_CallRequirement, ...], tuple[Path, ...]]:
    """Resolve generation identity without loading numerical execution adapters."""
    import importlib.metadata
    import platform
    import sysconfig

    from fly_ruler_core import targets
    from fly_ruler_core.codegen.casadi.builder import native_toolchain_info
    from fly_ruler_core.model.operators import _requirements

    metadata: dict[str, object]
    if isinstance(target, targets.NativeTarget | targets.NativeBatchTarget):
        batch = (
            target.batch_size if isinstance(target, targets.NativeBatchTarget) else None
        )
        metadata = {
            "backend": "numpy",
            "backend_options": {},
            "target": "native_batch" if batch is not None else "native",
            "target_config": {
                "batch_size": batch,
                "num_threads": target.num_threads
                if isinstance(target, targets.NativeBatchTarget)
                else None,
                "build_type": target.build_type,
                "resource_mode": target.resource_mode,
                "denormal_mode": target.denormal_mode,
            },
            "batch_size": batch,
            "denormal_mode": target.denormal_mode,
            "toolchain": native_toolchain_info(target.build),
            "platform": platform.system(),
            "machine": platform.machine(),
            "python_abi": sysconfig.get_config_var("SOABI"),
            "pybind11_version": importlib.metadata.version("pybind11"),
        }
        generation_backend = "casadi"
    elif isinstance(target, targets.PythonTarget):
        metadata = {
            "backend": target.backend.name,
            "backend_options": dict(target.backend.options),
            "target": "python",
        }
        generation_backend = target.backend.name
    elif target in (targets.numpy, targets.jax, targets.casadi):
        metadata = {"backend": target.name, "backend_options": {}, "target": "python"}
        generation_backend = target.name
    else:
        raise TypeError(f"Unsupported compiler target: {target!r}")
    if generation_backend == "casadi":
        metadata["casadi_version"] = importlib.metadata.version("casadi")
    requirements = _requirements(
        program.plan._operator_calls_json(prune_unused=options.prune_unused),
        generation_backend,
    )
    codegen = Path(__file__).resolve().parent.parent / "codegen"
    # Include the numerical method definitions as well as generated ABI code.
    fingerprints = tuple(
        sorted(
            path
            for directory in (codegen, codegen.parent / "integrator")
            for path in directory.rglob("*")
            if path.is_file()
            and path.suffix in (".py", ".jinja2", ".cpp", ".h", ".hpp", ".cmake")
        )
    ) + (
        Path(__file__).with_name("description.py"),
        Path(__file__).with_name("casadi.py"),
        codegen.parent / "model" / "operators.py",
        codegen.parent / "model" / "description.py",
        codegen.parent / "model" / "assets.py",
        codegen.parent / "compiler" / "generation.py",
    )
    return metadata, requirements, fingerprints


def publish_target(
    program: ModelProgram,
    target: object,
    options: CompileOptions,
    emit: Callable[[Path, str, _CompilationReporter], ArtifactDraft],
    context: OperationContext,
) -> tuple[Artifact, CompilationReport | None]:
    """Publish one closed generated target; only a cache miss invokes its emitter."""
    from dataclasses import replace
    from tempfile import TemporaryDirectory

    from fly_ruler_core.model.operators import _fingerprint
    from fly_ruler_core.operation import _CompilationReporter

    owner: TemporaryDirectory[str] | None = None
    if context.store is None:
        owner = TemporaryDirectory(prefix="flyruler-target-")
        root = Path(owner.name)
    else:
        root = context.store
    store = _ArtifactStore(root)
    metadata, requirements, fingerprints = _target_inputs(program, target, options)
    key = store.content_key(
        {
            **_model_metadata(program),
            **metadata,
            "prune_unused": options.prune_unused,
            "casadi_options": options.casadi._metadata(),
            "operators": _fingerprint(requirements),
        },
        fingerprints,
    )
    destination = store.locate(program.name, "target-program", key)
    reporter = _CompilationReporter(
        "compile",
        program.name,
        str(
            metadata["backend"]
            if metadata["target"] == "python"
            else metadata["target"]
        ),
        context.verbosity,
        context.color,
    )

    def cached_report(artifact: Artifact) -> CompilationReport:
        from fly_ruler_core.codegen.casadi.blocks import restore_block_decisions

        for decision in restore_block_decisions(
            artifact.metadata.get("casadi_blocks", [])
        ):
            reporter.event(
                "casadi_block",
                "completed",
                message=decision.path,
                details=decision.details(),
            )
        reporter.event(
            "program", "cache_hit", message=str(destination), level="summary"
        )
        return reporter.finish(details={"cache": "hit"})

    cached = _cache_entry(store, destination, "target-program", context, reporter)
    if cached is not None:
        return cached, cached_report(cached)
    if context.cache == "readonly":
        raise FileNotFoundError(f"FlyRuler readonly target cache miss: {destination}")
    with store.lock(destination.parent / f".{key}.lock"):
        cached = _cache_entry(store, destination, "target-program", context, reporter)
        if cached is not None:
            return cached, cached_report(cached)
        with staged_output(
            destination,
            overwrite=True,
            require_manifest=True,
            retain_failed=context.store is not None,
        ) as stage:
            reporter.event("program", "cache_miss", level="summary")
            reporter.event(
                "program",
                "started",
                details={
                    name: program.description.spaces[name].total_size
                    for name in ("x", "u", "effects")
                },
            )
            draft = emit(stage, key, reporter)
            reporter.event("program", "completed")
            reporter.event("artifact", "started")
            metadata.update(draft.metadata)
            metadata.update(_model_metadata(program))
            metadata.update(
                prune_unused=options.prune_unused,
                casadi_options=options.casadi._metadata(),
            )
            files = _write_model(program, stage, options=options, target=metadata)
            repeated = files.keys() & draft.files.keys()
            if repeated:
                raise ValueError(
                    f"Emitter owns reserved model roles: {sorted(repeated)}"
                )
            files.update(draft.files)
            store.publish(
                stage,
                kind="target-program",
                key=key,
                metadata=metadata,
                dependencies={},
                files=files,
            )
        artifact = store.open(
            destination, expected_kind="target-program", cache_hit=False
        )
    from .codec import saved_report

    decisions = saved_report(program.name, artifact.metadata)
    if decisions is not None:
        for event in decisions.events:
            reporter.event(
                event.stage, event.status, message=event.message, details=event.details
            )
    reporter.event("artifact", "completed", message=str(destination))
    if draft.report is not None:
        reporter.events.extend(e for e in draft.report.events if e.stage != "total")
    return replace(artifact, _owner=owner), reporter.finish(details={"cache": "miss"})


def _cache_entry(
    store: _ArtifactStore,
    destination: Path,
    kind: str,
    context: OperationContext,
    reporter: _CompilationReporter,
) -> Artifact | None:
    if context.cache == "refresh" or not (destination / "manifest.json").is_file():
        return None
    try:
        return store.open(destination, expected_kind=kind)
    except (FileNotFoundError, ValueError) as error:
        if context.cache == "readonly":
            raise
        reporter.event("artifact", "cache_miss", message=str(error))
        return None


def _write_inventory(directory: Path) -> Path:
    """Record the full delivered tree, including portable model source files."""
    path = directory / ".flyruler" / "project_inventory.json"
    records = [
        {
            "path": file.relative_to(directory).as_posix(),
            "size": file.stat().st_size,
            "checksum": hashlib.sha256(file.read_bytes()).hexdigest(),
        }
        for file in sorted(directory.rglob("*"))
        if file.is_file() and file != path and file != directory / "manifest.json"
    ]
    _ArtifactStore(directory).write_json(path, {"files": records})
    return path


def _deliver_project(
    artifact: Artifact, output_dir: Path, *, overwrite: bool
) -> Artifact:
    """Materialize a verified project tree without flattening its CMake file layout."""
    with staged_output(output_dir, overwrite=overwrite, require_manifest=True) as stage:
        shutil.copytree(artifact.path, stage, dirs_exist_ok=True)
        files = {
            role: stage / path.relative_to(artifact.path)
            for role, path in artifact.files.items()
        }
        readme = files.get(ArtifactFile.README)
        if readme is not None:
            readme.write_text(
                readme.read_text(encoding="utf-8").replace(
                    "@FLYRULER_OUTPUT_DIR@", str(output_dir)
                ),
                encoding="utf-8",
            )
        files[ArtifactFile.PROJECT_INVENTORY] = _write_inventory(stage)
        _ArtifactStore(stage).publish(
            stage,
            kind="source-project",
            key=artifact.key,
            metadata=artifact.metadata,
            dependencies={},
            files=files,
        )
    return _ArtifactStore(output_dir).open(
        output_dir, expected_kind="source-project", cache_hit=artifact.cache_hit
    )


def publish_project(
    program: ModelProgram,
    target: CppTarget | Px4Target,
    options: CompileOptions,
    emit: Callable[[Path, str, _CompilationReporter], ArtifactDraft],
    output_dir: str | Path,
    overwrite: bool,
    context: OperationContext,
    *,
    requirements: tuple[_CallRequirement, ...],
    source_graph_key: str | None,
) -> tuple[Artifact, CompilationReport]:
    """Publish and deliver a complete source project through the shared transaction."""
    import importlib.metadata
    from dataclasses import asdict
    from tempfile import TemporaryDirectory

    from fly_ruler_core.model.operators import _fingerprint
    from fly_ruler_core.operation import _CompilationReporter
    from fly_ruler_core.targets import CppTarget

    destination = normalized_path(output_dir)
    if destination.exists():
        if not destination.is_dir():
            raise NotADirectoryError(destination)
        if any(destination.iterdir()) and not overwrite:
            raise FileExistsError(f"Output directory is not empty: {destination}")
    owner: TemporaryDirectory[str] | None = None
    if context.store is None:
        owner = TemporaryDirectory(prefix="flyruler-project-")
        root = Path(owner.name)
    else:
        root = context.store
    store = _ArtifactStore(root)
    kind = "cpp_project" if isinstance(target, CppTarget) else "px4_module"
    metadata = {
        **_model_metadata(program),
        **asdict(target),
        "target": kind,
        "kind": kind,
        "prune_unused": options.prune_unused,
        "casadi_options": options.casadi._metadata(),
    }
    templates = Path(__file__).resolve().parent.parent / "codegen" / "casadi"
    fingerprints = tuple(
        sorted(
            path
            for path in templates.rglob("*")
            if path.is_file()
            and path.suffix in (".py", ".jinja2", ".h", ".hpp", ".cpp", ".cmake")
        )
    ) + (Path(__file__).with_name("description.py"),)
    key = store.content_key(
        {
            **metadata,
            "source_graph": source_graph_key,
            "operators": _fingerprint(requirements),
            "casadi_version": importlib.metadata.version("casadi"),
        },
        fingerprints,
    )
    cache_path = store.locate(program.name, "source-project", key)
    reporter = _CompilationReporter(
        "codegen", program.name, kind, context.verbosity, context.color
    )
    artifact = _cache_entry(store, cache_path, "source-project", context, reporter)
    report: CompilationReport | None = None
    if artifact is None:
        if context.cache == "readonly":
            raise FileNotFoundError(f"Readonly project cache miss: {cache_path}")
        with store.lock(cache_path.parent / f".{key}.lock"):
            artifact = _cache_entry(
                store, cache_path, "source-project", context, reporter
            )
            if artifact is None:
                with staged_output(
                    cache_path,
                    overwrite=True,
                    require_manifest=True,
                    retain_failed=context.store is not None,
                ) as stage:
                    draft = emit(stage, key, reporter)
                    report = draft.report
                    metadata.update(draft.metadata)
                    files = _write_model(
                        program,
                        stage,
                        options=options,
                        target=metadata,
                        model_dir=stage / ".flyruler" / "model",
                        description_path=stage / "flyruler_model.json",
                    )
                    repeated = files.keys() & draft.files.keys()
                    if repeated:
                        raise ValueError(
                            f"Emitter owns reserved model roles: {sorted(repeated)}"
                        )
                    files.update(draft.files)
                    files[ArtifactFile.PROJECT_INVENTORY] = _write_inventory(stage)
                    store.publish(
                        stage,
                        kind="source-project",
                        key=key,
                        metadata=metadata,
                        dependencies={},
                        files=files,
                    )
                artifact = store.open(
                    cache_path, expected_kind="source-project", cache_hit=False
                )
    if artifact.cache_hit:
        reporter.event("project", "cache_hit", message=str(cache_path))
    delivered = _deliver_project(artifact, destination, overwrite=overwrite)
    return delivered, report or reporter.finish()


def prepare_model(
    definition: ModelDeclaration,
    settings: ModelSettings,
    compile_plan: Callable[[ModelDeclaration], PyCompiledPlan],
    context: OperationContext,
) -> ModelProgram:
    """Prepare/cache the closed plan; target generation is not involved."""
    from tempfile import TemporaryDirectory

    from fly_ruler_core._core import PyCompiledPlan
    from fly_ruler_core.model.assets import SourceAssets
    from fly_ruler_core.model.description import ModelDescription

    with TemporaryDirectory(prefix="flyruler-prepare-") as temporary:
        store = _ArtifactStore(context.store or Path(temporary))
        location = store.locate_plan(definition)
        destination = location.plan_dir

        def cached() -> Artifact | None:
            if context.cache == "refresh":
                return None
            try:
                return store.open(destination, expected_kind="plan")
            except FileNotFoundError as error:
                if context.cache == "readonly":
                    raise FileNotFoundError(
                        f"FlyRuler readonly preparation cache miss: {destination}"
                    ) from error
                return None
            except ValueError:
                if context.cache == "readonly":
                    raise
                return None

        artifact = cached()
        if artifact is None:
            with store.lock(location.lock_path):
                artifact = cached()
                if artifact is None:
                    plan = compile_plan(definition)
                    with staged_output(destination, overwrite=True) as stage:
                        files = {
                            ArtifactFile.COMPILED_PLAN: stage / "compiled_plan.bin.zst",
                            ArtifactFile.SYSTEM_IR: stage / "system_ir.json",
                        }
                        store.write_bytes(
                            files[ArtifactFile.COMPILED_PLAN],
                            bytes(plan.to_artifact_bytes()),
                        )
                        store.write_json(
                            files[ArtifactFile.SYSTEM_IR], location.system_ir
                        )
                        arrays = definition.assets
                        if arrays:
                            files[ArtifactFile.ASSETS] = stage / "assets.npz"
                            write_assets(files[ArtifactFile.ASSETS], arrays)
                        store.publish(
                            stage,
                            kind="plan",
                            key=location.plan_key,
                            metadata={"name": definition.name},
                            files=files,
                            dependencies={},
                        )
                    artifact = store.open(destination, expected_kind="plan")
        plan_bytes = artifact.file(ArtifactFile.COMPILED_PLAN).read_bytes()
        plan = PyCompiledPlan.from_artifact_bytes(plan_bytes)
        assets = (
            SourceAssets(read_assets(artifact.file(ArtifactFile.ASSETS)))
            if ArtifactFile.ASSETS in artifact.files
            else SourceAssets({})
        )
        return ModelProgram(
            plan,
            settings,
            location.system_ir,
            plan_bytes,
            location.plan_key,
            ModelDescription.from_plan(plan, name=definition.name),
            assets,
        )
