"""Trim specification data structures."""

from __future__ import annotations

from typing import Any, Literal, TypeAlias

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, model_validator

ConstraintValue: TypeAlias = float | np.ndarray
OptionalConstraintValue: TypeAlias = ConstraintValue | None
BoundValue: TypeAlias = float | np.ndarray | None


class TrimSpec(BaseModel):
    """
    配平目标规格，类似 Simulink 的 trim tool。

    通过 CompiledModel 的 x_keys / u_keys / y_keys 路径
    精确引用任意 block 的任意端口。

    使用方式:
        spec = TrimSpec(
            state_derivative={"rigid_body_6dof.vel_body": [0, 0, 0]},
            input_bounds={"actuator.command": (-20, 20)},
            state_value={"rigid_body_6dof.pos_ned[2]": -1000.0},
        )
    """

    # --- 固定值约束 (= target) ---
    model_config = ConfigDict(arbitrary_types_allowed=True)

    state_value: dict[str, OptionalConstraintValue] = Field(
        default_factory=dict,
        description="状态固定值约束: {key: value}。\
            如果 value 为 None 则该状态完全自由。",
    )
    input_value: dict[str, OptionalConstraintValue] = Field(
        default_factory=dict,
        description="输入固定值约束: {key: value}",
    )
    output_value: dict[str, OptionalConstraintValue] = Field(
        default_factory=dict,
        description="输出固定值约束: {key: value}",
    )
    param_value: dict[str, ConstraintValue] = Field(
        default_factory=dict,
        description="固定参数值: {key: value}。未指定参数使用 CompiledModel 默认值。",
    )

    # --- 导数约束 ---
    state_derivative: dict[str, ConstraintValue] = Field(
        default_factory=dict,
        description=(
            "状态导数值约束 (默认 0 表示稳态): "
            "{key: target_value}。只有在此字典中出现的 key 才会被约束。"
        ),
    )

    # --- 范围约束 (lb, ub) ---
    state_bounds: dict[str, tuple[BoundValue, BoundValue]] = Field(
        default_factory=dict,
        description="状态范围约束: {key: (lb, ub)}。None 表示无界。",
    )
    input_bounds: dict[str, tuple[BoundValue, BoundValue]] = Field(
        default_factory=dict,
        description="输入范围约束: {key: (lb, ub)}",
    )
    output_bounds: dict[str, tuple[BoundValue, BoundValue]] = Field(
        default_factory=dict,
        description="输出范围约束: {key: (lb, ub)}",
    )

    # --- 初始猜测 ---
    initial_guess: dict[str, ConstraintValue | list[float]] = Field(
        default_factory=dict,
        description=(
            "用户指定的初始猜测值，格式同 state_value。"
            "未指定的维度的使用零初始化。"
            "也可指定输入值: {'actuator.command': [0.1, 0.2]}"
        ),
    )

    # --- 目标函数 ---
    objective_weights: dict[Literal["u", "x_dot"], float] = Field(
        default_factory=lambda: {"u": 1e-2, "x_dot": 1e-2},  # type: ignore[arg-type]
        description="目标函数权重: u (控制输入) 和 x_dot (未约束导数)",
    )

    # --- 求解器 ---
    solver_name: str = Field(
        default="ipopt", description="CasADi NLP 求解器名称 (ipopt, sqpmethod 等)"
    )
    solver_opts: dict[str, Any] = Field(
        default_factory=dict,
        description="求解器选项字典，会与默认值合并。",
    )

    @model_validator(mode="after")
    def _validate_keys_hint(self) -> "TrimSpec":
        """仅提供文档提示，实际校验在 TrimSolver 中完成。"""
        return self
