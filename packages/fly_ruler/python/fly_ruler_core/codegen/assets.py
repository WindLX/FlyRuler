"""目标资产清单：从计划选择引用，数值由显式模型资产拥有。"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from fly_ruler_core._core import PyCompiledPlan
from fly_ruler_core.codegen.expressions import PlanExpressions
from fly_ruler_core.model.assets import _PAYLOADS, AssetArrays, _PayloadRef


@dataclass(frozen=True)
class AssetManifest:
    """只保存引用及角色；不复制运行表，也不推断可变矩阵结构。"""

    references: Mapping[str, _PayloadRef]
    literals: Mapping[str, _PayloadRef]
    source_arrays: AssetArrays | None = None

    @classmethod
    def from_plan(
        cls,
        plan: PyCompiledPlan,
        *,
        expressions: PlanExpressions | None = None,
        resources: object | None = None,
        assets: AssetArrays | None = None,
    ) -> AssetManifest:
        """按完整计划或执行切片收集引用；外置数值从显式 assets 读取。"""
        if expressions is None:
            expressions = PlanExpressions(plan, prune_unused=False)
        literals = _PAYLOADS.references(
            tuple(
                node.value for node, _ in expressions.walk() if node.kind == "literal"
            )
        )
        references = _PAYLOADS.references(
            (
                plan.param_defaults,
                plan.state_defaults,
                plan.discrete_state_defaults,
                plan.resources if resources is None else resources,
            )
        )
        references.update(literals)
        return cls(references, literals, assets)

    def arrays(self) -> dict[str, NDArray[np.generic]]:
        """归档只写外置编码；inline 数值随 IR 保存。"""
        return _PAYLOADS.collect(
            tuple(self.references.values()), assets=self.source_arrays
        )
