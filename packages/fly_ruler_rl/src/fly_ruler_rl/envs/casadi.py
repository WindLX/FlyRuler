from __future__ import annotations

import fly_ruler_core as fr
import numpy as np
from fly_ruler_core import (
    BatchModel,
    CasadiModel,
    Compiler,
    NativeModel,
    NumpyArray,
)
from fly_ruler_core.targets import NativeBatchTarget, NativeTarget

from .base import FlyRulerEnv, FlyRulerVectorizedEnv, batch_runtime, scalar_runtime


class CasADiEnv(FlyRulerEnv[NumpyArray]):
    """单环境 CasADi backend，通过 codegen 生成 native numpy 代码."""

    def __init__(
        self,
        model: CasadiModel,
        target: NativeTarget | None = None,
        compiler: Compiler | None = None,
    ):
        if model.backend is not fr.backends.casadi:
            raise TypeError(
                f"CasADiEnv requires casadi backend, got {model.backend.name}"
            )
        native_compiler = Compiler() if compiler is None else compiler
        native_target = NativeTarget() if target is None else target
        native_model: NativeModel = native_compiler.convert(model, target=native_target)
        runtime = scalar_runtime(
            native_model,
            lambda value: np.asarray(value, dtype=np.float64),
            owner=native_model._runtime_owner,
        )
        super().__init__(runtime, array_type=np.ndarray)


class CasADiVectorizedEnv(FlyRulerVectorizedEnv[NumpyArray]):
    """向量化 CasADi backend，通过 codegen + OpenMP 批量执行."""

    def __init__(
        self,
        model: CasadiModel,
        num_envs: int,
        target: NativeBatchTarget | None = None,
        compiler: Compiler | None = None,
    ):
        if model.backend is not fr.backends.casadi:
            raise TypeError(
                f"CasADiVectorizedEnv requires casadi backend, got {model.backend.name}"
            )
        native_target = (
            NativeBatchTarget(batch_size=num_envs) if target is None else target
        )
        if native_target.batch_size != num_envs:
            raise ValueError(
                f"target batch size {native_target.batch_size} does not match "
                f"num_envs {num_envs}"
            )
        native_compiler = Compiler() if compiler is None else compiler
        native_model: BatchModel = native_compiler.convert(model, target=native_target)
        super().__init__(
            batch_runtime(
                native_model,
                lambda value: np.asarray(value, dtype=np.float64),
            ),
            num_envs=num_envs,
            array_type=np.ndarray,
        )
