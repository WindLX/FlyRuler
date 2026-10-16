from __future__ import annotations

from pathlib import Path
from typing import Literal, overload

import numpy as np

from ..artifacts.io import ModelArchive, read_model
from ..backend_spec import Backend
from ..backends import _configured_torch
from ..backends import casadi as casadi_backend
from ..backends import jax as jax_backend
from ..backends import numpy as numpy_backend
from ..payloads import PAYLOADS
from ..progress import CompilationEvent, CompilationReport
from ..runtime.backend import CasadiDMArray, JaxArray, NumpyArray, TorchArray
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


def _default_parameters(
    archive: ModelArchive, description: ModelDescription
) -> NumpyArray:
    values = np.zeros(description.spaces["p"].total_size, dtype=np.float64)
    defaults = archive.inspection.raw_plan.param_defaults
    for info in description.spaces["p"].infos:
        if info.path in defaults:
            value = np.asarray(PAYLOADS.resolve(defaults[info.path]), dtype=np.float64)
            values[info.slice] = value.reshape(info.size)
    return values


def _python_model[ArrayT](
    archive: ModelArchive, backend: Backend[ArrayT]
) -> CompiledModel[ArrayT]:
    if archive.target != "python" or archive.backend != backend.name:
        raise ValueError(
            f"Artifact target does not match Python backend {backend.name!r}"
        )
    description = ModelDescription.from_plan(
        archive.inspection.raw_plan, name=archive.name
    )
    program = backend.create_codegen().restore(
        archive.inspection.raw_plan,
        description,
        archive.inspection.sources[backend.name],
        dt=archive.settings.dt,
        prune_unused=archive.settings.prune_unused,
    )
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
                    "casadi_block", "completed", message=str(d["path"]), details=d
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
        description = ModelDescription.from_plan(
            archive.inspection.raw_plan, name=archive.name
        )
        program = backend.create_codegen().restore(
            archive.inspection.raw_plan,
            description,
            archive.inspection.sources["torch"],
            dt=archive.settings.dt,
            prune_unused=archive.settings.prune_unused,
        )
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
        from ..artifacts import ArtifactFile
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
        description = ModelDescription.from_plan(
            archive.inspection.raw_plan, name=archive.name
        )
        defaults = _default_parameters(archive, description)

        def native_default_p() -> NumpyArray:
            return defaults.copy()

        functions = load_native_functions(
            archive.artifact.file(ArtifactFile.NATIVE_MODULE),
            description,
            batch_size=batch,
            default_p_fn=native_default_p,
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
        from ..artifacts import ArtifactFile
        from ..codegen.casadi.functions import restore_casadi_function_set

        description = ModelDescription.from_plan(
            archive.inspection.raw_plan, name=archive.name
        )
        casadi_defaults = _default_parameters(archive, description)

        def casadi_default_p() -> CasadiDMArray:
            return casadi_backend.runtime_factory().array(
                casadi_defaults, (description.spaces["p"].total_size,)
            )

        casadi_functions = restore_casadi_function_set(
            archive.artifact.files,
            casadi_default_p,
        )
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
