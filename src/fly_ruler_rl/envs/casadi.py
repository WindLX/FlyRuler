from __future__ import annotations

from typing import Any

import casadi as ca
import fly_ruler_core as fr
import numpy as np
from fly_ruler_core import Backend, CompiledModel
from fly_ruler_core.artifacts import StepFn
from fly_ruler_std.codegen import CodegenConfig, codegen

from .base import FlyRulerEnv, FlyRulerVectorizedEnv, _one_step


class CasADiEnv(FlyRulerEnv[np.ndarray]):
    """单环境 CasADi backend，通过 codegen 生成 native numpy 代码."""

    def __init__(
        self,
        model: CompiledModel[ca.SX],
        codegen_config: CodegenConfig | None = None,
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
            else CodegenConfig(batch_size=1)
        )
        native_model = codegen(model, config)

        def discrete_step(
            t: Any,
            x: np.ndarray,
            xd: np.ndarray,
            u: np.ndarray,
            p: np.ndarray,
        ) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
            return _one_step(native_model.discrete_fn, t, x, xd, u, p)

        return native_model.continuous_fn, discrete_step, fr.backends.numpy


class CasADiVectorizedEnv(FlyRulerVectorizedEnv[np.ndarray]):
    """向量化 CasADi backend，通过 codegen + OpenMP 批量执行."""

    def __init__(
        self,
        model: CompiledModel[ca.SX],
        num_envs: int,
        codegen_config: CodegenConfig | None = None,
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
            else CodegenConfig(vectorize=True, batch_size=self._num_envs)
        )
        native_model = codegen(model, config)

        def discrete_step(
            t: Any,
            x: np.ndarray,
            xd: np.ndarray,
            u: np.ndarray,
            p: np.ndarray,
        ) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
            return _one_step(native_model.discrete_fn, t, x, xd, u, p)

        return native_model.continuous_fn, discrete_step, fr.backends.numpy
