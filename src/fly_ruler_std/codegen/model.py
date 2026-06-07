"""
NativeCompiledModel — C++ backed variant of CompiledModel.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

import numpy as np
from fly_ruler_core import CompiledModel
from numpy.typing import DTypeLike


def _ensure_array(x: Any, dtype: DTypeLike = np.float64) -> np.ndarray:
    """Ensure *x* is a C-contiguous NumPy array of the requested dtype."""
    if isinstance(x, np.ndarray):
        return np.ascontiguousarray(x, dtype=dtype)
    return np.ascontiguousarray(np.asarray(x, dtype=dtype), dtype=dtype)


@dataclass
class NativeCompiledModel:
    """Wrapper for a CompiledModel whose executable functions are backed by
    a native C++ module generated from CasADi C code.

    This mirrors the core ``CompiledModel`` interface but delegates the
    three callable functions to a compiled extension module.
    """

    # Core model (provides plan, variable spaces, dt, etc.)
    model: CompiledModel
    native_module: Any
    build_info: dict[str, Any] = field(repr=False, compare=False, default_factory=dict)

    # Callable wrappers
    continuous_fn: Callable = field(init=False, repr=False)
    discrete_fn: Callable = field(init=False, repr=False)
    constrain_fn: Callable = field(init=False, repr=False)

    def __post_init__(self) -> None:
        def _wrap(fn: Callable) -> Callable:
            def wrapper(t: Any, x: Any, xd: Any, u: Any, p: Any) -> Any:
                return fn(
                    _ensure_array(t),
                    _ensure_array(x),
                    _ensure_array(xd),
                    _ensure_array(u),
                    _ensure_array(p),
                )

            return wrapper

        self.continuous_fn = _wrap(self.native_module.continuous_fn)
        self.discrete_fn = _wrap(self.native_module.discrete_fn)
        self.constrain_fn = _wrap(self.native_module.constrain_fn)

    # Forward all other attributes to the underlying CompiledModel
    def __getattr__(self, name: str) -> Any:
        return getattr(self.model, name)
