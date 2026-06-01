"""
NativeCompiledModel — C++ backed variant of CompiledModel.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

import numpy as np
from fly_ruler_core import CompiledModel
from numpy.typing import DTypeLike

from fly_ruler_std.backends import NumpyBackend


def _ensure_array(x: Any, dtype: DTypeLike = np.float64) -> np.ndarray:
    """Ensure *x* is a C-contiguous NumPy array of the requested dtype."""
    if isinstance(x, np.ndarray):
        return np.ascontiguousarray(x, dtype=dtype)
    return np.ascontiguousarray(np.asarray(x, dtype=dtype), dtype=dtype)


@dataclass
class NativeCompiledModel(CompiledModel[np.ndarray]):
    """CompiledModel whose ``continuous_fn``, ``discrete_fn`` and
    ``constrain_fn`` are implemented by a native C++ module generated
    from CasADi C code.

    All other fields (routing, layout, execution_plan, probe_layout, etc.)
    are identical to the original ``CompiledModel``.

    The ``backend`` is overridden to :class:`NumpyBackend` because the
    native functions return NumPy arrays.
    """

    build_info: dict[str, Any] = field(repr=False, compare=False)
    _native_module: Any = field(repr=False, compare=False)

    @classmethod
    def from_compiled_model(
        cls,
        compiled_model: CompiledModel[Any],
        native_module: Any,
        build_info: dict[str, Any],
    ) -> NativeCompiledModel:
        """Construct a NativeCompiledModel by wrapping an existing
        :class:`~fly_ruler_core.CompiledModel`.

        The three executable functions are wrapped with a thin Python shim
        that converts scalar inputs to C-contiguous NumPy arrays so that
        the pybind11 layer always receives well-formed buffers.
        """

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

        return cls(
            continuous_fn=_wrap(native_module.continuous_fn),
            discrete_fn=_wrap(native_module.discrete_fn),
            constrain_fn=_wrap(native_module.constrain_fn),
            routing=compiled_model.routing,
            layout=compiled_model.layout,
            execution_plan=compiled_model.execution_plan,
            probe_layout=compiled_model.probe_layout,
            execution_order=compiled_model.execution_order,
            block_map=compiled_model.block_map,
            block_interfaces=compiled_model.block_interfaces,
            signal_to_port=compiled_model.signal_to_port,
            system_ir=compiled_model.system_ir,
            port_metadata=compiled_model.port_metadata,
            topology=compiled_model.topology,
            param_defaults=compiled_model.param_defaults,
            dt=compiled_model.dt,
            backend=NumpyBackend,
            build_info=build_info,
            _native_module=native_module,
        )
