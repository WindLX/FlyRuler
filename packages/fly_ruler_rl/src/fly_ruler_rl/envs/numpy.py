from __future__ import annotations

from typing import Any, cast

import fly_ruler_core as fr
import numpy as np
from fly_ruler_core import Backend, CompiledModel
from fly_ruler_core.artifacts import StepFn

from .base import FlyRulerEnv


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
        return (
            cast(StepFn[np.ndarray], model.continuous_fn),
            cast(StepFn[np.ndarray], model.discrete_fn),
            fr.backends.numpy,
        )
