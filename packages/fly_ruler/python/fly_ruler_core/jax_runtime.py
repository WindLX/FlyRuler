"""可选 JAX 后端的进程启动配置。

JAX 在导入时选择设备并初始化 GPU 分配器。FlyRuler 因此把配置与
`CompilerSpec` 分开暴露，并且只在导入 JAX 之前通过有文档的 JAX 环境
变量应用它。
"""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from typing import Literal

type JaxPlatform = Literal["cpu", "gpu", "tpu"]
"""JAX 平台字面量。"""
type JaxAllocator = Literal["default", "platform", "bfc", "cuda_async"]
"""JAX 显存分配器字面量。"""


@dataclass(frozen=True, slots=True)
class JaxRuntimePolicy:
    """显式的进程级 JAX 初始化选项。

    Args:
        platforms: 允许的 JAX 平台，默认 None 表示不设置。
        preallocate: 是否预分配 GPU 显存，默认 None 表示不设置。
        memory_fraction: 可用的显存比例，默认 None 表示不设置。
        allocator: 显存分配器，默认 None 表示不设置。
        enable_x64: 是否启用 64 位浮点，默认 None 表示不设置，沿用 JAX
            的 float32 默认值或用户已有的进程设置。

    Note:
        取值为 `None` 表示 FlyRuler 不触碰对应的环境变量，这对已经掌管
        设备策略的启动器与集群调度器很重要。普通 JAX 使用无需配置；只有
        需要 float64 时才显式设置 `enable_x64=True`，并在首次导入 JAX 前应用。
    """

    platforms: tuple[JaxPlatform, ...] | None = None
    """允许的 JAX 平台。"""
    preallocate: bool | None = None
    """是否预分配 GPU 显存。"""
    memory_fraction: float | None = None
    """可用的显存比例。"""
    allocator: JaxAllocator | None = None
    """显存分配器。"""
    enable_x64: bool | None = None
    """显式双精度开关；None 不修改进程配置，JAX 默认使用 float32。"""


def configure_jax_runtime(policy: JaxRuntimePolicy) -> None:
    """在当前进程导入 JAX 之前应用运行时策略。

    Args:
        policy: 要应用的 JAX 初始化选项。

    Raises:
        ValueError: platforms 为空或重复、memory_fraction 不在 (0, 1]、
            或者 allocator 与 preallocate、memory_fraction 同时设置。
        RuntimeError: 当前进程已经导入 JAX。

    Note:
        JAX 导入之后再修改设备或分配器不会生效，因此本函数在导入后直接报错，
        而不是假装配置成功。只有显式设置的字段会写入环境变量，其余由启动器
        掌控的设置保持不变。
    """

    if policy.platforms is not None:
        if not policy.platforms:
            raise ValueError("platforms must contain at least one platform")
        if len(set(policy.platforms)) != len(policy.platforms):
            raise ValueError("platforms cannot contain duplicates")
    if policy.memory_fraction is not None and not 0.0 < policy.memory_fraction <= 1.0:
        raise ValueError("memory_fraction must be in the interval (0, 1]")
    if policy.allocator not in (None, "default") and (
        policy.preallocate is not None or policy.memory_fraction is not None
    ):
        raise ValueError(
            "allocator cannot be combined with preallocate or memory_fraction; "
            "choose one allocator policy"
        )
    if "jax" in sys.modules or any(name.startswith("jax.") for name in sys.modules):
        raise RuntimeError(
            "JAX runtime policy must be configured before importing jax or "
            "compiling the JAX backend."
        )

    if policy.platforms is not None:
        os.environ["JAX_PLATFORMS"] = ",".join(policy.platforms)
    if policy.preallocate is not None:
        os.environ["XLA_PYTHON_CLIENT_PREALLOCATE"] = str(policy.preallocate).lower()
    if policy.memory_fraction is not None:
        os.environ["XLA_PYTHON_CLIENT_MEM_FRACTION"] = str(policy.memory_fraction)
    if policy.allocator is not None:
        os.environ["XLA_PYTHON_CLIENT_ALLOCATOR"] = policy.allocator
    if policy.enable_x64 is not None:
        os.environ["JAX_ENABLE_X64"] = str(policy.enable_x64).lower()


__all__ = [
    "JaxPlatform",
    "JaxAllocator",
    "JaxRuntimePolicy",
    "configure_jax_runtime",
]
