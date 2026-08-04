from __future__ import annotations

from typing import Any, cast

import casadi as ca
import fly_ruler_core as fr
import numpy as np
from fly_ruler_core import Backend, CompiledModel
from fly_ruler_core.artifacts import StepFn
from fly_ruler_core.codegen import NativeCodegenSpec, codegen

from .base import FlyRulerEnv, FlyRulerVectorizedEnv


class CasADiEnv(FlyRulerEnv[np.ndarray]):
    """单环境 CasADi backend，通过 codegen 生成 native numpy 代码."""

    def __init__(
        self,
        model: CompiledModel[ca.SX],
        codegen_config: NativeCodegenSpec | None = None,
    ):
        if model.backend is not fr.backends.casadi:
            raise TypeError(
                f"CasADiEnv requires casadi backend, got {model.backend.name}"
            )
        self._codegen_config = codegen_config
        super().__init__(model, array_type=np.ndarray)

    def _init_fns(
        self, model: CompiledModel[Any]
    ) -> tuple[StepFn[np.ndarray], Any, Backend[np.ndarray]]:
        config = (
            self._codegen_config
            if self._codegen_config is not None
            else NativeCodegenSpec(batch_size=1)
        )
        native_model = codegen(model, config)

        return (
            cast(StepFn[np.ndarray], native_model.continuous_fn),
            cast(StepFn[np.ndarray], native_model.discrete_fn),
            fr.backends.numpy,
        )


class CasADiVectorizedEnv(FlyRulerVectorizedEnv[np.ndarray]):
    """向量化 CasADi backend，通过 codegen + OpenMP 批量执行."""

    def __init__(
        self,
        model: CompiledModel[ca.SX],
        num_envs: int,
        codegen_config: NativeCodegenSpec | None = None,
    ):
        if model.backend is not fr.backends.casadi:
            raise TypeError(
                f"CasADiVectorizedEnv requires casadi backend, got {model.backend.name}"
            )
        self._codegen_config = codegen_config
        super().__init__(model, num_envs=num_envs, array_type=np.ndarray)

    def _init_fns(
        self, model: CompiledModel[Any]
    ) -> tuple[StepFn[np.ndarray], Any, Backend[np.ndarray]]:
        config = (
            self._codegen_config
            if self._codegen_config is not None
            else NativeCodegenSpec(batch_size=self._num_envs)
        )
        native_model = codegen(model, config)

        return (
            cast(StepFn[np.ndarray], native_model.continuous_fn),
            cast(StepFn[np.ndarray], native_model.discrete_fn),
            fr.backends.numpy,
        )
