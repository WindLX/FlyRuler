"""提供 NumPy、JAX 和 CasADi 的内置执行提供者。"""

from __future__ import annotations

from fly_ruler_core.artifacts.target import TargetProgram
from fly_ruler_core.model._initial import _pack_initial, _resolve_defaults

from .backend import (
    CasadiDMArray,
    JaxArray,
    NumpyArray,
    _CasADiDMRuntime,
    _JAXRuntime,
    _NumPyRuntime,
)
from .bound import BoundProgram
from .protocols import BackendRuntime, RuntimeOps
from .python import _bind_source

__all__ = ["numpy", "jax", "casadi"]


def _numpy_ops() -> type[RuntimeOps[NumpyArray]]:
    """按需加载 NumPy 的数组打包操作，不创建运行模型。"""

    return _NumPyRuntime


def _jax_ops() -> type[RuntimeOps[JaxArray]]:
    """选择 JAX 数组打包操作；具体可选依赖在首次数组操作时加载。"""

    return _JAXRuntime


def _casadi_ops() -> type[RuntimeOps[CasadiDMArray]]:
    """选择数值 DM 数组操作，不把符号类型当作原生数值结果。"""

    return _CasADiDMRuntime


def _bind_casadi(target: TargetProgram[object]) -> BoundProgram[CasadiDMArray]:
    """读取已保存图及默认值并绑定数值和符号入口，不请求原提供者重新构图。"""
    from fly_ruler_core.artifacts.casadi import _read_graph

    from .casadi import _bind_graph

    program = target.program
    defaults = _pack_initial(
        program.description.spaces["p"],
        _resolve_defaults(program.plan.param_defaults, program.assets),
    )

    def default_p() -> CasadiDMArray:
        """按参数空间维数创建新的 DM 默认向量，不复用可写调用状态。"""
        return _casadi_ops().array(
            defaults, (program.description.spaces["p"].total_size,)
        )

    functions = _bind_graph(_read_graph(target.artifact.files), default_p)
    return BoundProgram(functions.numeric, functions)


numpy: BackendRuntime[NumpyArray] = BackendRuntime("numpy", _numpy_ops, _bind_source)
"""绑定已保存 NumPy 目标的内置执行提供者。"""
jax: BackendRuntime[JaxArray] = BackendRuntime("jax", _jax_ops, _bind_source)
"""绑定已保存 JAX 目标的内置执行提供者。"""
casadi: BackendRuntime[CasadiDMArray] = BackendRuntime(
    "casadi",
    _casadi_ops,
    _bind_casadi,
)
"""绑定已保存 CasADi 目标的内置执行提供者。"""
