"""NumPy 标量环境。"""

from __future__ import annotations

import numpy as np
from fly_ruler_core.runtime import providers
from fly_ruler_core.runtime.backend import NumpyArray
from fly_ruler_core.runtime.instance import RuntimeInstance

from .base import FlyRulerEnv, scalar_runtime


class NumpyEnv(FlyRulerEnv[NumpyArray]):
    """在 NumPy 后端上执行单个已编译模型环境。

    `reset` 使用模型状态声明的默认初值，未配置的状态由模型变量视图补零；每步
    通过模型的离散函数推进状态。该入口不导入或要求安装 JAX。
    """

    def __init__(self, model: RuntimeInstance[NumpyArray]):
        """封装 NumPy 编译模型。

        Args:
            model: 以 `targets.numpy` 编译的模型。

        Raises:
            TypeError: 模型 backend 不是标准 NumPy backend 时抛出。
        """
        if model.backend is not providers.numpy:
            raise TypeError(
                f"NumpyEnv requires numpy backend, got {model.backend.name}"
            )
        runtime = scalar_runtime(
            model, lambda value: np.asarray(value, dtype=np.float64)
        )
        super().__init__(runtime, array_type=np.ndarray)
