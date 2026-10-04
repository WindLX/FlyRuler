from pathlib import Path
from typing import assert_type

import fly_ruler_core as fr
import numpy as np
from fly_ruler_core.artifacts import Artifact, ArtifactInfo, CodegenProject
from fly_ruler_core.backend_spec import Backend
from fly_ruler_core.runtime import OptimizationReport
from fly_ruler_core.runtime.backend import JaxArray, NumpyArray
from fly_ruler_core.runtime.batch import BatchModel
from fly_ruler_core.runtime.model import CasadiModel, CompiledModel, NativeModel
from numpy.typing import NDArray


def check_compiler_target_types(source: fr.PyIrBuilder) -> None:
    spec = fr.CompilerSpec(prune_unused=False)
    assert_type(spec.prune_unused, bool)
    compiler = fr.Compiler(spec)
    assert_type(compiler.compile(source), CasadiModel)
    numpy_model = compiler.compile(source, target=fr.targets.numpy)
    assert_type(numpy_model, CompiledModel[NumpyArray])
    assert_type(numpy_model.optimization, OptimizationReport)
    assert_type(numpy_model.settings.prune_unused, bool)
    assert_type(
        compiler.compile(source, target=fr.targets.jax), CompiledModel[JaxArray]
    )
    casadi_model = compiler.compile(source, target=fr.targets.casadi)
    assert_type(casadi_model, CasadiModel)
    assert_type(compiler.compile(source, target=fr.targets.NativeTarget()), NativeModel)
    assert_type(
        compiler.compile(source, target=fr.targets.NativeBatchTarget(1)),
        BatchModel[NumpyArray],
    )
    custom_backend: Backend[NDArray[np.float64]] = fr.backends.numpy
    custom_target: fr.targets.PythonTarget[NDArray[np.float64]] = (
        fr.targets.PythonTarget(custom_backend)
    )
    assert_type(
        compiler.compile(source, target=custom_target),
        CompiledModel[NDArray[np.float64]],
    )
    assert_type(
        compiler.convert(casadi_model, target=fr.targets.NativeTarget()), NativeModel
    )
    assert_type(
        compiler.convert(casadi_model, target=fr.targets.NativeBatchTarget(1)),
        BatchModel[NumpyArray],
    )
    assert_type(
        compiler.export(
            source,
            target=fr.targets.CppTarget(),
            output_dir=Path("cpp"),
        ),
        CodegenProject,
    )
    assert_type(
        compiler.export(
            casadi_model,
            target=fr.targets.Px4Target(),
            output_dir=Path("px4"),
        ),
        CodegenProject,
    )
    assert_type(compiler.save(casadi_model, output_dir=Path("bundle")), Artifact)
    assert_type(compiler.inspect(Path("bundle")), ArtifactInfo)
    assert_type(
        compiler.load(Path("bundle"), target=fr.targets.numpy),
        CompiledModel[NumpyArray],
    )
    assert_type(
        compiler.load(Path("bundle"), target=fr.targets.jax),
        CompiledModel[JaxArray],
    )
    assert_type(compiler.load(Path("bundle"), target=fr.targets.casadi), CasadiModel)
    assert_type(
        compiler.load(Path("bundle"), target=fr.targets.PythonTarget(custom_backend)),
        CompiledModel[NDArray[np.float64]],
    )
    assert_type(
        compiler.load(Path("bundle"), target=fr.targets.NativeTarget()), NativeModel
    )
    assert_type(
        compiler.load(Path("bundle"), target=fr.targets.NativeBatchTarget(1)),
        BatchModel[NumpyArray],
    )
