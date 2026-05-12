from __future__ import annotations

from typing import Any

import numpy as np
from fly_ruler_core import CompiledModel
from fly_ruler_std.backends import NumpyBackend

from .env import FlyRulerEnv


class NumpyEnv(FlyRulerEnv[np.ndarray]):
    """单环境 NumPy backend（直接使用 NumpyBackend 编译的模型）."""

    def __init__(self, model: CompiledModel[np.ndarray]):
        if model.backend is not NumpyBackend:
            raise TypeError(
                f"NumpyEnv requires NumpyBackend, got {model.backend.__name__}"
            )
        super().__init__(model, array_type=np.ndarray)

    def _init_step_fn(self, model: CompiledModel[Any]) -> tuple[Any, Any]:
        return model.discrete_fn, model.backend
