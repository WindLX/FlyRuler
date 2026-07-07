"""
NativeCompiledModel — C++ backed variant of CompiledModel.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol, cast

import numpy as np
from fly_ruler_core import CompiledModel
from fly_ruler_core.artifacts import ConstrainFn, DiscreteFn, StepFn
from numpy.typing import DTypeLike, NDArray

NativeArray = NDArray[np.float64]


class _NativeModule(Protocol):
    def continuous_fn(
        self,
        t: NativeArray,
        x: NativeArray,
        xd: NativeArray,
        u: NativeArray,
        p: NativeArray,
    ) -> tuple[NativeArray, NativeArray, NativeArray, NativeArray]: ...

    def discrete_fn(
        self,
        t: NativeArray,
        x: NativeArray,
        xd: NativeArray,
        u: NativeArray,
        p: NativeArray,
    ) -> tuple[NativeArray, NativeArray, NativeArray, NativeArray]: ...

    def constrain_fn(
        self,
        t: NativeArray,
        x: NativeArray,
        xd: NativeArray,
        u: NativeArray,
        p: NativeArray,
    ) -> NativeArray: ...


def _ensure_array(x: Any, dtype: DTypeLike = np.float64) -> NativeArray:
    """Ensure *x* is a C-contiguous NumPy array of the requested dtype."""
    if isinstance(x, np.ndarray):
        return cast(NativeArray, np.ascontiguousarray(x, dtype=dtype))
    return cast(NativeArray, np.ascontiguousarray(np.asarray(x, dtype=dtype)))


@dataclass
class NativeCompiledModel:
    """Wrapper for a CompiledModel whose executable functions are backed by
    a native C++ module generated from CasADi C code.

    This mirrors the core ``CompiledModel`` interface but delegates the
    three callable functions to a compiled extension module.
    """

    # Core model (provides plan, variable spaces, dt, etc.)
    model: CompiledModel[Any]
    native_module: _NativeModule
    build_info: dict[str, Any] = field(repr=False, compare=False, default_factory=dict)

    # Callable wrappers
    continuous_fn: StepFn[NativeArray] = field(init=False, repr=False)
    discrete_fn: DiscreteFn[NativeArray] = field(init=False, repr=False)
    constrain_fn: ConstrainFn[NativeArray] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        def continuous_fn(
            t0: Any,
            x0: NativeArray,
            xd0: NativeArray,
            u: NativeArray,
            p: NativeArray,
        ) -> tuple[NativeArray, NativeArray, NativeArray, NativeArray]:
            return self.native_module.continuous_fn(
                _ensure_array(t0),
                _ensure_array(x0),
                _ensure_array(xd0),
                _ensure_array(u),
                _ensure_array(p),
            )

        def discrete_fn(
            t0: Any,
            x0: NativeArray,
            xd0: NativeArray,
            u: NativeArray,
            p: NativeArray,
        ) -> tuple[NativeArray, NativeArray, NativeArray, NativeArray]:
            return self.native_module.discrete_fn(
                _ensure_array(t0),
                _ensure_array(x0),
                _ensure_array(xd0),
                _ensure_array(u),
                _ensure_array(p),
            )

        def constrain_fn(
            t0: Any,
            x0: NativeArray,
            xd0: NativeArray,
            u: NativeArray,
            p: NativeArray,
        ) -> NativeArray:
            return self.native_module.constrain_fn(
                _ensure_array(t0),
                _ensure_array(x0),
                _ensure_array(xd0),
                _ensure_array(u),
                _ensure_array(p),
            )

        self.continuous_fn = continuous_fn
        self.discrete_fn = discrete_fn
        self.constrain_fn = constrain_fn

    # Forward all other attributes to the underlying CompiledModel
    def __getattr__(self, name: str) -> Any:
        return getattr(self.model, name)
