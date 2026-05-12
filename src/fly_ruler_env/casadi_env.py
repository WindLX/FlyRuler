from __future__ import annotations

from typing import Any

import casadi as ca
import numpy as np
from fly_ruler_core import CompiledModel
from fly_ruler_std.backends import CasADiBackend
from fly_ruler_std.codegen import CodegenConfig, codegen

from .env import FlyRulerEnv, FlyRulerVectorizedEnv


class CasADiEnv(FlyRulerEnv[np.ndarray]):
    """单环境 CasADi backend，通过 codegen 生成 native numpy 代码."""

    def __init__(
        self,
        model: CompiledModel[ca.SX],
        codegen_config: CodegenConfig | None = None,
    ):
        if model.backend is not CasADiBackend:
            raise TypeError(
                f"CasADiEnv requires CasADiBackend, got {model.backend.__name__}"
            )
        self._codegen_config = codegen_config
        super().__init__(model, array_type=np.ndarray)

    def _init_step_fn(self, model: CompiledModel[Any]) -> tuple[Any, Any]:
        config = (
            self._codegen_config
            if self._codegen_config is not None
            else CodegenConfig(batch_size=1)
        )
        native_model = codegen(model, config)
        return native_model.discrete_fn, native_model.backend


class CasADiVectorizedEnv(FlyRulerVectorizedEnv[np.ndarray]):
    """向量化 CasADi backend，通过 codegen + OpenMP 批量执行."""

    def __init__(
        self,
        model: CompiledModel[ca.SX],
        num_envs: int,
        codegen_config: CodegenConfig | None = None,
    ):
        if model.backend is not CasADiBackend:
            raise TypeError(
                "CasADiVectorizedEnv requires CasADiBackend, got "
                f"{model.backend.__name__}"
            )
        self._codegen_config = codegen_config
        super().__init__(model, num_envs=num_envs, array_type=np.ndarray)

    def _init_step_fn(self, model: CompiledModel[Any]) -> tuple[Any, Any]:
        config = (
            self._codegen_config
            if self._codegen_config is not None
            else CodegenConfig(vectorize=True, batch_size=self._num_envs)
        )
        native_model = codegen(model, config)
        return native_model.discrete_fn, native_model.backend
