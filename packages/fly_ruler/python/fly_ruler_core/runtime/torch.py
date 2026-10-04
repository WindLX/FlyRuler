"""PyTorch 后端的扁平向量运行时操作。

Torch 张量可变，公开 ABI 明确要求组装阶段不修改调用方传入的张量：本模块所有
方法都返回新张量，或对已有张量的只读视图。`to_numpy` 是所有权边界，先
`detach()` 再同步到主机，因此只有显式的主机转换会断图；标量环境、批量视图与
反向传播继续共享同一张量图，直到调用方自己请求 NumPy 数组。

设备与精度属于每个模型：`configured_torch_runtime` 返回一个绑定具体
device/dtype 的 `RuntimeOps` 类，而不改写进程级默认值，因此同一进程可以同时存在
CPU/float32 与 CUDA/float64 的模型。模块导入本身不依赖可选数值库。
"""

from __future__ import annotations

from typing import Any, cast

import numpy as np

from ..backend_spec import RuntimeOps
from .backend import BuildValue, NumpyArray, TorchArray

_TORCH_DTYPES: dict[str, str] = {"float32": "float32", "float64": "float64"}


def _require_torch() -> Any:
    """惰性导入 PyTorch，缺失时给出安装提示。

    Returns:
        已导入的 `torch` 模块。

    Raises:
        ImportError: 未安装 torch extra 时抛出。
    """
    try:
        import torch
    except ImportError as exc:
        raise ImportError(
            "Backend 'torch' is not available. "
            "Install it with 'pip install fly-ruler[torch]'."
        ) from exc
    return torch


def _torch_dtype_for(torch: Any, dtype: str) -> Any:
    """把精度名解析为 `torch.dtype`。

    Args:
        torch: 已导入的 `torch` 模块。
        dtype: 精度名，取值 `"float32"` 或 `"float64"`。

    Returns:
        对应的 torch 精度对象。

    Raises:
        ValueError: 精度名不受支持时抛出。
    """
    if dtype not in _TORCH_DTYPES:
        raise ValueError(f"torch dtype must be 'float32' or 'float64', got {dtype!r}")
    return torch.float32 if dtype == "float32" else torch.float64


class TorchRuntime:
    """PyTorch 后端的扁平向量操作实现。

    具体设备与精度来自子类上的 `_torch_device`/`_torch_dtype`，因此工厂为每个模型
    生成一个绑定配置的子类。方法保持后端原生张量；只有 `array` 会按配置转换
    宿主值的精度，`to_numpy` 会断开自动微分图。
    """

    _torch_device: Any = None
    _torch_dtype: Any = None

    @classmethod
    def _tensor(cls, value: object) -> TorchArray:
        """把宿主值搬进配置好的张量，透传已有张量而保留梯度。"""
        torch = _require_torch()
        if isinstance(value, torch.Tensor):
            return cast(TorchArray, value)
        return cast(
            TorchArray,
            torch.asarray(value, dtype=cls._torch_dtype, device=cls._torch_device),
        )

    @classmethod
    def array(cls, data: BuildValue[TorchArray], shape: tuple[int, ...]) -> TorchArray:
        """把值构造为指定形状的张量。

        Args:
            data: 待转换的标量、序列、数组或张量；张量会保留梯度并迁移到配置设备。
            shape: 目标形状，元素按行主序填充。

        Returns:
            形状为 `shape`、类型为配置精度的张量。

        Raises:
            ValueError: 元素总数与 `shape` 的元素总数不一致时抛出。
        """
        torch = _require_torch()
        if isinstance(data, torch.Tensor):
            value = data.to(dtype=cls._torch_dtype, device=cls._torch_device)
        else:
            value = torch.asarray(
                data, dtype=cls._torch_dtype, device=cls._torch_device
            )
        expected_size = int(np.prod(shape, dtype=np.int64))
        if int(value.numel()) != expected_size:
            raise ValueError(
                f"expected {expected_size} values for shape {shape}, "
                f"got {int(value.numel())}"
            )
        return cast(TorchArray, value.reshape(shape))

    @classmethod
    def zeros(cls, shape: tuple[int, ...]) -> TorchArray:
        """构造指定形状的全零张量。

        Args:
            shape: 目标形状。

        Returns:
            形状为 `shape` 的全零张量。
        """
        torch = _require_torch()
        return cast(
            TorchArray,
            torch.zeros(shape, dtype=cls._torch_dtype, device=cls._torch_device),
        )

    @classmethod
    def flatten(cls, x: TorchArray) -> TorchArray:
        """把张量展平为行主序一维向量。

        Args:
            x: 待展平的张量。

        Returns:
            行主序一维张量。
        """
        return cls._tensor(x).reshape(-1)

    @classmethod
    def reshape(cls, x: TorchArray, shape: tuple[int, ...]) -> TorchArray:
        """按行主序把张量重塑为指定形状。

        Args:
            x: 待重塑的张量。
            shape: 目标形状，元素总数必须与 `x` 一致。

        Returns:
            形状为 `shape` 的张量。
        """
        torch = _require_torch()
        return cast(TorchArray, torch.reshape(cls._tensor(x), shape))

    @classmethod
    def slice(cls, x: TorchArray, start: int, stop: int) -> TorchArray:
        """取张量在 `[start, stop)` 区间上的一维切片。

        Args:
            x: 待切片的张量。
            start: 起始下标，包含该位置。
            stop: 结束下标，不包含该位置。

        Returns:
            切片得到的张量视图。
        """
        return cls._tensor(x)[start:stop]

    @classmethod
    def size(cls, x: TorchArray) -> int:
        """返回张量的元素总数。

        Args:
            x: 待统计的张量。

        Returns:
            元素总数，以 Python `int` 返回。
        """
        return int(cls._tensor(x).numel())

    @classmethod
    def concatenate(cls, arrays: list[TorchArray], axis: int = 0) -> TorchArray:
        """沿指定轴拼接多个张量。

        Args:
            arrays: 待拼接的张量列表，除拼接轴外形状必须一致。
            axis: 拼接轴，默认为 0。

        Returns:
            拼接后的张量。
        """
        torch = _require_torch()
        parts = [
            array if isinstance(array, torch.Tensor) else cls._tensor(array)
            for array in arrays
        ]
        return cast(TorchArray, torch.cat(parts, dim=axis))

    @classmethod
    def to_numpy(cls, data: BuildValue[TorchArray], *, copy: bool = True) -> NumpyArray:
        """把张量同步到宿主并转换为 NumPy 数组。

        先 `detach()` 断开自动微分图，再迁移到 CPU；`copy=True` 返回可写副本，
        满足记录与检查代码的所有权需求。

        Args:
            data: 待转换的张量或宿主值。
            copy: 是否强制复制，默认为 `True`。

        Returns:
            类型为 `float64`、按 C 顺序存储的 NumPy 数组。
        """
        if isinstance(data, np.ndarray):
            if copy:
                return np.array(data, dtype=np.float64, order="C", copy=True)
            return np.asarray(data, dtype=np.float64, order="C")
        torch = _require_torch()
        tensor = data if isinstance(data, torch.Tensor) else cls._tensor(data)
        host_value = tensor.detach().cpu().numpy()
        if copy:
            return np.array(host_value, dtype=np.float64, order="C", copy=True)
        return np.asarray(host_value, dtype=np.float64, order="C")


def configured_torch_runtime(
    device: str = "cpu", dtype: str = "float32"
) -> type[RuntimeOps[TorchArray]]:
    """返回绑定到指定设备与精度的 Torch 运行时操作类。

    Args:
        device: PyTorch 设备字符串，例如 `"cpu"`、`"cuda"`、`"cuda:0"`。
        dtype: 计算精度，取值 `"float32"` 或 `"float64"`。

    Returns:
        实现 `RuntimeOps` 的类；其方法返回该设备与精度上的张量，`to_numpy`
        返回 `float64` 宿主数组。

    Raises:
        ImportError: 未安装 torch 时抛出。
        ValueError: 精度名不受支持时抛出。
    """
    torch = _require_torch()
    torch_device = torch.device(device)
    torch_dtype = _torch_dtype_for(torch, dtype)

    class _ConfiguredTorchRuntime(TorchRuntime):
        """绑定单一 device/dtype 的 Torch 运行时。"""

        _torch_device = torch_device
        _torch_dtype = torch_dtype

    return cast(type[RuntimeOps[TorchArray]], _ConfiguredTorchRuntime)


__all__: list[str] = []
"""内部模块：`TorchRuntime` 与 `configured_torch_runtime` 仅供 backend 装配使用。"""
