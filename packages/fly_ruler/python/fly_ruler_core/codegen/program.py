from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Generic, TypeVar

if TYPE_CHECKING:
    from ..ops import _CallRequirement
    from ..runtime.functions import CasadiFunctionSet, FlowFn, RuntimeFunctions
    from .casadi.blocks import BlockDecision
    from .python.analysis import _PythonPlanAnalysis

ArrayT = TypeVar("ArrayT")

type ResourceMap = Mapping[str, Mapping[str, object]]


@dataclass(frozen=True)
class BackendProgram(Generic[ArrayT]):
    """后端生成器返回的源码与可调用函数集合。

    Args:
        source_code: 可用于检查或恢复运行时的生成源码。
        runtime_functions: 后端原生数组类型上的函数集合。
        casadi_functions: 可选的数值、SX 和 MX 函数组；非 CasADi 后端为 `None`。
        flow_nonzero_fn: 可选的非零时长流内核，用于批量运行的内部时间分流。
    """

    source_code: str
    """可用于检查或恢复运行时的生成源码。"""
    runtime_functions: RuntimeFunctions[ArrayT]
    """后端原生数组类型上的函数集合。"""
    casadi_functions: CasadiFunctionSet | None = None
    """可选的数值、SX 和 MX 函数组；非 CasADi 后端为 `None`。"""
    flow_nonzero_fn: FlowFn[ArrayT] | None = None
    """批量执行使用的非零时长流内核；零时长由批量入口分流。"""
    _casadi_block_plan: tuple[BlockDecision, ...] = ()
    _analysis: _PythonPlanAnalysis | None = field(
        default=None, repr=False, compare=False
    )
    _operator_requirements: tuple[_CallRequirement, ...] = ()
