"""配平规格数据结构。"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Literal

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, model_validator

type ConstraintValue = float | np.ndarray
type OptionalConstraintValue = ConstraintValue | None
type BoundValue = float | np.ndarray | None


class TrimSpec(BaseModel):
    """配平目标规格，类似 Simulink 的 trim tool。

    通过 `CompiledModel` 的 `x.keys` / `u.keys` / `y.keys` 完整路径精确引用任意
    block 的任意端口，不接受短名称。

    Examples:
        ```python
        spec = TrimSpec(
            state_derivative={"Root.rigid_body::vel_body": [0, 0, 0]},
            input_bounds={"Root::command": (-20, 20)},
            state_value={"Root.rigid_body::pos_ned": [0, 0, -1000]},
        )
        ```
    """

    # --- 固定值约束 (= target) ---
    model_config = ConfigDict(arbitrary_types_allowed=True)
    """pydantic 模型配置，允许约束值使用任意数组类型。"""

    state_value: Mapping[str, OptionalConstraintValue] = Field(
        default_factory=dict,
        description="状态固定值约束: {完整状态路径: value}。\
            如果 value 为 None 则该状态完全自由。",
    )
    """状态固定值约束 `{完整状态路径: 值}`；值为 `None` 表示该状态完全自由。"""

    input_value: Mapping[str, OptionalConstraintValue] = Field(
        default_factory=dict,
        description="输入固定值约束: {完整输入路径: value}",
    )
    """输入固定值约束 `{完整输入路径: 值}`；值为 `None` 表示该输入完全自由。"""

    output_value: Mapping[str, OptionalConstraintValue] = Field(
        default_factory=dict,
        description="输出固定值约束: {完整输出路径: value}",
    )
    """输出固定值约束 `{完整输出路径: 值}`；值为 `None` 表示该输出完全自由。"""

    param_value: Mapping[str, ConstraintValue] = Field(
        default_factory=dict,
        description="固定参数值: {完整参数路径: value}。未指定参数使用默认值。",
    )
    """固定参数值 `{完整参数路径: 值}`；未指定的参数使用编译时的默认值。"""

    # --- 导数约束 ---
    state_derivative: Mapping[str, ConstraintValue] = Field(
        default_factory=dict,
        description=(
            "状态导数值约束 (默认 0 表示稳态): "
            "{完整状态路径: target_value}。只有出现的路径才会被约束。"
        ),
    )
    """状态导数目标 `{完整状态路径: 目标值}`，只有出现的路径才会被约束。"""

    # --- 范围约束 (lb, ub) ---
    state_bounds: Mapping[str, tuple[BoundValue, BoundValue]] = Field(
        default_factory=dict,
        description="状态范围约束: {完整状态路径: (lb, ub)}。None 表示无界。",
    )
    """状态范围约束 `{完整状态路径: (下界, 上界)}`，`None` 表示该侧无界。"""

    input_bounds: Mapping[str, tuple[BoundValue, BoundValue]] = Field(
        default_factory=dict,
        description="输入范围约束: {完整输入路径: (lb, ub)}",
    )
    """输入范围约束 `{完整输入路径: (下界, 上界)}`，`None` 表示该侧无界。"""

    output_bounds: Mapping[str, tuple[BoundValue, BoundValue]] = Field(
        default_factory=dict,
        description="输出范围约束: {完整输出路径: (lb, ub)}",
    )
    """输出范围约束 `{完整输出路径: (下界, 上界)}`，`None` 表示该侧无界。"""

    # --- 初始猜测 ---
    initial_guess: Mapping[str, ConstraintValue | list[float]] = Field(
        default_factory=dict,
        description=(
            "用户指定的初始猜测值，格式同 state_value。"
            "未指定的 Euclidean 维度使用零初始化，SO3 状态使用 identity。"
            "也可指定输入值: {'Root::command': [0.1, 0.2]}"
        ),
    )
    """初始猜测 `{完整路径: 值}`，格式同 `state_value`；未指定的 Euclidean 维度
    零初始化，SO3 状态使用 identity。"""

    # --- 目标函数 ---
    objective_weights: Mapping[Literal["u", "x_dot"], float] = Field(
        default_factory=lambda: {"u": 1e-2, "x_dot": 1e-2},  # type: ignore[arg-type]
        description="目标函数权重: u (控制输入) 和 x_dot (未约束导数)",
    )
    """目标函数权重，键 `u` 对应输入项、`x_dot` 对应未约束导数项。"""

    # --- 求解器 ---
    solver_name: str = Field(
        default="ipopt", description="CasADi NLP 求解器名称 (ipopt, sqpmethod 等)"
    )
    """CasADi NLP 求解器名称，例如 `ipopt`、`sqpmethod`。"""

    solver_opts: Mapping[str, Any] = Field(
        default_factory=dict,
        description="求解器选项字典，会与默认值合并。",
    )
    """求解器选项，与默认选项合并后传给 CasADi。"""

    @model_validator(mode="after")
    def _validate_keys_hint(self) -> TrimSpec:
        """仅提供文档提示，实际校验在 TrimSolver 中完成。"""
        return self


__all__ = [
    "ConstraintValue",
    "OptionalConstraintValue",
    "BoundValue",
    "TrimSpec",
]
