from __future__ import annotations

from pathlib import Path
from typing import Literal, overload

from ..artifacts import ArtifactFile
from ..artifacts.io import ModelArchive, read_model
from ..backend_spec import Backend
from ..backends import _configured_torch
from ..backends import casadi as casadi_backend
from ..backends import jax as jax_backend
from ..backends import numpy as numpy_backend
from ..progress import CompilationEvent, CompilationReport
from ..runtime.backend import JaxArray, NumpyArray, TorchArray
from ..runtime.batch import BatchModel
from ..runtime.model import (
    CasadiModel,
    CompiledModel,
    ModelDescription,
    NativeModel,
    TargetKind,
    TargetProvenance,
    TorchModel,
)
from ..targets import (
    NativeBatchTarget,
    NativeTarget,
    PythonTarget,
    TorchTarget,
    _BuiltinTarget,
)
from .program_loading import parameter_defaults, restore_program


def _python_model[ArrayT](
    archive: ModelArchive, backend: Backend[ArrayT]
) -> CompiledModel[ArrayT]:
    if archive.target != "python" or archive.backend != backend.name:
        raise ValueError(
            f"Artifact target does not match Python backend {backend.name!r}"
        )
    restored = restore_program(archive, backend)
    description, program = restored.description, restored.program
    return CompiledModel(
        functions=program.runtime_functions,
        backend=backend,
        description=description,
        inspect=archive.inspection,
        provenance=TargetProvenance(
            TargetKind.PYTHON, backend.name, archive.artifact.key
        ),
        settings=archive.settings,
        artifact=archive.artifact,
    )


@overload
def load_model(
    path: str | Path, *, target: _BuiltinTarget[Literal["numpy"]]
) -> CompiledModel[NumpyArray]: ...
@overload
def load_model(
    path: str | Path, *, target: _BuiltinTarget[Literal["jax"]]
) -> CompiledModel[JaxArray]: ...
@overload
def load_model(
    path: str | Path, *, target: _BuiltinTarget[Literal["casadi"]]
) -> CasadiModel: ...
@overload
def load_model[ArrayT](
    path: str | Path, *, target: PythonTarget[ArrayT]
) -> CompiledModel[ArrayT]: ...
@overload
def load_model(
    path: str | Path, *, target: TorchTarget
) -> TorchModel | BatchModel[TorchArray]: ...
@overload
def load_model(path: str | Path, *, target: NativeTarget) -> NativeModel: ...
@overload
def load_model(
    path: str | Path, *, target: NativeBatchTarget
) -> BatchModel[NumpyArray]: ...


def load_model[ArrayT](
    path: str | Path,
    *,
    target: _BuiltinTarget[Literal["numpy"]]
    | _BuiltinTarget[Literal["jax"]]
    | _BuiltinTarget[Literal["casadi"]]
    | TorchTarget
    | PythonTarget[ArrayT]
    | NativeTarget
    | NativeBatchTarget,
) -> (
    CompiledModel[NumpyArray]
    | CompiledModel[JaxArray]
    | TorchModel
    | BatchModel[TorchArray]
    | CasadiModel
    | NativeModel
    | BatchModel[NumpyArray]
    | CompiledModel[ArrayT]
):
    archive = read_model(path)
    policy_report = (
        CompilationReport(
            "compile",
            archive.name,
            archive.backend,
            0.0,
            tuple(
                CompilationEvent(
                    "casadi_block", "completed", message=d.path, details=d.details()
                )
                for d in archive.inspection._casadi_block_plan
            ),
        )
        if archive.inspection._casadi_block_plan
        else None
    )
    if isinstance(target, TorchTarget):
        if archive.backend != "torch" or archive.target not in (
            "python",
            "python_batch",
        ):
            raise ValueError("Artifact target does not match PyTorch")
        backend = _configured_torch(target.device, target.dtype)
        _ = backend.runtime
        if dict(backend.options) != archive.settings.backend_options:
            raise ValueError(
                "PyTorch artifact device/dtype does not match requested target"
            )
        torch_restored = restore_program(archive, backend)
        description, program = torch_restored.description, torch_restored.program
        model = TorchModel(
            functions=program.runtime_functions,
            _flow_nonzero_fn=program.flow_nonzero_fn,
            backend=backend,
            description=description,
            inspect=archive.inspection,
            provenance=TargetProvenance(
                TargetKind.PYTHON, "torch", archive.artifact.key
            ),
            settings=archive.settings,
            artifact=archive.artifact,
        )
        if archive.target == "python_batch":
            if archive.batch_size is None:
                raise ValueError("PyTorch batch artifact has no batch size")
            return model.batched(batch_size=archive.batch_size)
        return model
    if isinstance(target, PythonTarget):
        return _python_model(archive, target.backend)
    if isinstance(target, NativeTarget | NativeBatchTarget):
        from ..runtime.native import load_native_functions

        batch = target.batch_size if isinstance(target, NativeBatchTarget) else None
        mode = "native_batch" if batch is not None else "native"
        if (
            archive.target != mode
            or archive.backend != "numpy"
            or archive.batch_size != batch
        ):
            raise ValueError(
                "Artifact native ABI or batch size does not match the requested target"
            )
        stored_denormal_mode = archive.artifact.metadata.get("denormal_mode", "inherit")
        if stored_denormal_mode != target.denormal_mode:
            raise ValueError(
                "Native artifact denormal_mode does not match the requested target"
            )
        description = ModelDescription.from_plan(
            archive.inspection.raw_plan, name=archive.name
        )
        defaults = parameter_defaults(archive.inspection.raw_plan, description)

        def native_default_p() -> NumpyArray:
            return defaults.copy()

        observe_available = archive.artifact.metadata.get("observe_available", False)
        if not isinstance(observe_available, bool):
            raise ValueError("Native observe_available metadata must be a bool")
        functions = load_native_functions(
            archive.artifact.file(ArtifactFile.NATIVE_MODULE),
            description,
            batch_size=batch,
            default_p_fn=native_default_p,
            observe_available=observe_available,
            resource_abi=1
            if ArtifactFile.NATIVE_RESOURCE_DESCRIPTION in archive.artifact.files
            else 0,
            resource_path=archive.artifact.files.get(ArtifactFile.NATIVE_RESOURCES),
        )
        if batch is not None:
            return BatchModel(
                functions=functions,
                backend=numpy_backend,
                description=description,
                inspect=archive.inspection,
                provenance=TargetProvenance(
                    TargetKind.NATIVE_BATCH, "numpy", archive.artifact.key, batch
                ),
                settings=archive.settings,
                batch_size=batch,
                artifact=archive.artifact,
                compilation_report=policy_report,
            )
        return NativeModel(
            compilation_report=policy_report,
            functions=functions,
            backend=numpy_backend,
            description=description,
            inspect=archive.inspection,
            provenance=TargetProvenance(
                TargetKind.NATIVE, "numpy", archive.artifact.key
            ),
            settings=archive.settings,
            artifact=archive.artifact,
        )
    if target.name == "numpy":
        return _python_model(archive, numpy_backend)
    if target.name == "jax":
        return _python_model(archive, jax_backend)
    if target.name == "casadi":
        if archive.target != "python" or archive.backend != "casadi":
            raise ValueError("Artifact target does not match CasADi")
        restored = restore_program(archive, casadi_backend)
        description = restored.description
        casadi_functions = restored.program.casadi_functions
        if casadi_functions is None:
            raise RuntimeError("CasADi artifact restored without its function graph")
        return CasadiModel(
            functions=casadi_functions.numeric,
            function_set=casadi_functions,
            compilation_report=policy_report,
            backend=casadi_backend,
            description=description,
            inspect=archive.inspection,
            provenance=TargetProvenance(
                TargetKind.PYTHON, "casadi", archive.artifact.key
            ),
            settings=archive.settings,
            artifact=archive.artifact,
        )
    raise TypeError(f"Unsupported load target: {target!r}")
