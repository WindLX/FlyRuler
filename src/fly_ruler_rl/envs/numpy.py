from __future__ import annotations

from typing import Any

import fly_ruler_core as fr
import numpy as np
from fly_ruler_core import Backend, CompiledModel
from fly_ruler_core.artifacts import StepFn

from .base import FlyRulerEnv, _one_step


class NumpyEnv(FlyRulerEnv[np.ndarray]):
    """单环境 NumPy backend."""

    def __init__(self, model: CompiledModel[np.ndarray]):
        if model.backend is not fr.backends.numpy:
            raise TypeError(
                f"NumpyEnv requires numpy backend, got {model.backend.name}"
            )
        super().__init__(model, array_type=np.ndarray)

    def _init_fns(
        self, model: CompiledModel[Any]
    ) -> tuple[StepFn[np.ndarray], Any, Backend[np.ndarray]]:
        def discrete_step(
            t: Any,
            x: np.ndarray,
            xd: np.ndarray,
            u: np.ndarray,
            p: np.ndarray,
        ) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
            return _one_step(model.discrete_fn, t, x, xd, u, p)

        return model.continuous_fn, discrete_step, fr.backends.numpy
