"""提供 NumPy、JAX 和 CasADi 的内置执行提供者。"""

from __future__ import annotations

from fly_ruler_core.backend_spec import BackendRuntime, RuntimeOps
from fly_ruler_core.model._initial import _pack_initial, _resolve_defaults
from fly_ruler_core.model.program import TargetProgram
from fly_ruler_core.runtime.backend import CasadiDMArray, JaxArray, NumpyArray
from fly_ruler_core.runtime.bound import BoundProgram
from fly_ruler_core.runtime.python import bind_source


def _numpy_ops() -> type[RuntimeOps[NumpyArray]]:
    from fly_ruler_core.runtime.backend import NumPyRuntime

    return NumPyRuntime


def _jax_ops() -> type[RuntimeOps[JaxArray]]:
    from fly_ruler_core.runtime.backend import JAXRuntime

    return JAXRuntime


def _casadi_ops() -> type[RuntimeOps[CasadiDMArray]]:
    from fly_ruler_core.runtime.backend import CasADiDMRuntime

    return CasADiDMRuntime


def _bind_casadi(target: TargetProgram[object]) -> BoundProgram[CasadiDMArray]:
    from fly_ruler_core.artifacts.casadi import read_graph
    from fly_ruler_core.runtime.casadi import bind_graph

    program = target.program
    defaults = _pack_initial(
        program.description.spaces["p"],
        _resolve_defaults(program.plan.param_defaults, program.assets),
    )

    def default_p() -> CasadiDMArray:
        return _casadi_ops().array(
            defaults, (program.description.spaces["p"].total_size,)
        )

    functions = bind_graph(read_graph(target.artifact.files), default_p)
    return BoundProgram(functions.numeric, functions)


numpy: BackendRuntime[NumpyArray] = BackendRuntime("numpy", _numpy_ops, bind_source)
"""绑定已保存 NumPy 目标的内置执行提供者。"""
jax: BackendRuntime[JaxArray] = BackendRuntime("jax", _jax_ops, bind_source)
"""绑定已保存 JAX 目标的内置执行提供者。"""
casadi: BackendRuntime[CasadiDMArray] = BackendRuntime(
    "casadi",
    _casadi_ops,
    _bind_casadi,
)
"""绑定已保存 CasADi 目标的内置执行提供者。"""

__all__ = ["numpy", "jax", "casadi"]
