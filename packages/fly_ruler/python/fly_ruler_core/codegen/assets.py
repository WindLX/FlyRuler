"""声明资产清单：归档与目标派生共用来源，数值仍由 PAYLOADS 持有。"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from fly_ruler_core._core import PyCompiledPlan
from fly_ruler_core.codegen.expressions import PlanExpressions
from fly_ruler_core.model.payloads import PAYLOADS, AssetArrays, PayloadRef


@dataclass(frozen=True)
class AssetManifest:
    """只保存引用及角色；不复制运行表，也不推断可变矩阵结构。"""

    references: Mapping[str, PayloadRef]
    literals: Mapping[str, PayloadRef]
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
        """归档扫描完整计划；后端传入执行切片和活资源完成同源选择。"""
        if expressions is None:
            expressions = PlanExpressions(plan, prune_unused=False)
        literals = PAYLOADS.references(
            tuple(
                node.value for node, _ in expressions.walk() if node.kind == "literal"
            )
        )
        references = PAYLOADS.references(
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
        return PAYLOADS.collect(
            tuple(self.references.values()), assets=self.source_arrays
        )
