"""保留 Tensor 计算图的 PyTorch 标量和批量环境。"""

from __future__ import annotations

from fly_ruler_core import TorchArray, TorchModel

from .base import (
    FlyRulerEnv,
    FlyRulerVectorizedEnv,
    batch_runtime,
    scalar_runtime,
)


class TorchEnv(FlyRulerEnv[TorchArray]):
    """直接执行 PyTorch 模型，连续多步保持自动微分依赖。"""

    def __init__(self, model: TorchModel):
        """封装已配置设备和精度的标量模型。

        Args:
            model: 使用 `TorchTarget` 编译的模型。
        """
        import torch

        runtime = scalar_runtime(model, lambda value: model.backend.array(value, ()))
        super().__init__(runtime, array_type=torch.Tensor)


class TorchVectorizedEnv(FlyRulerVectorizedEnv[TorchArray]):
    """共用固定批大小视图的 PyTorch 向量环境。"""

    def __init__(self, model: TorchModel, num_envs: int):
        """创建模型的轻量批量视图并封装为环境。

        Args:
            model: 使用 `TorchTarget` 编译的标量模型。
            num_envs: 并行环境数量，必须大于零。
        """
        import torch

        batch = model.batched(batch_size=num_envs)
        runtime = batch_runtime(batch, lambda value: model.backend.array(value, ()))
        super().__init__(runtime, num_envs=num_envs, array_type=torch.Tensor)
