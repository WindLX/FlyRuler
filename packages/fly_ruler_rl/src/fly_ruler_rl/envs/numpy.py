from __future__ import annotations

import fly_ruler_core as fr
import numpy as np
from fly_ruler_core import CompiledModel, NumpyArray

from .base import FlyRulerEnv, scalar_runtime


class NumpyEnv(FlyRulerEnv[NumpyArray]):
    """单环境 NumPy backend."""

    def __init__(self, model: CompiledModel[NumpyArray]):
        if model.backend is not fr.backends.numpy:
            raise TypeError(
                f"NumpyEnv requires numpy backend, got {model.backend.name}"
            )
        runtime = scalar_runtime(
            model, lambda value: np.asarray(value, dtype=np.float64)
        )
        super().__init__(runtime, array_type=np.ndarray)
