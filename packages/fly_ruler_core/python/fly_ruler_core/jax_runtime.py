"""Process-start configuration for the optional JAX backend.

JAX chooses devices and initializes its GPU allocator during import. FlyRuler
therefore exposes configuration separately from ``CompilerSpec`` and applies it
only through documented JAX environment variables before importing JAX.
"""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from typing import Literal

type JaxPlatform = Literal["cpu", "gpu", "tpu"]
type JaxAllocator = Literal["default", "platform", "bfc", "cuda_async"]


@dataclass(frozen=True, slots=True)
class JaxRuntimePolicy:
    """Explicit process-wide JAX initialization choices.

    ``None`` means that FlyRuler leaves the corresponding environment variable
    untouched. This is important for launchers and cluster schedulers that
    already own device policy.
    """

    platforms: tuple[JaxPlatform, ...] | None = None
    preallocate: bool | None = None
    memory_fraction: float | None = None
    allocator: JaxAllocator | None = None
    enable_x64: bool | None = None


def configure_jax_runtime(policy: JaxRuntimePolicy) -> None:
    """Apply a JAX policy before JAX is imported in the current process.

    The function fails after import instead of pretending that a late device or
    allocator change took effect. Only explicitly configured fields are set;
    all other launcher-owned environment settings remain unchanged.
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
