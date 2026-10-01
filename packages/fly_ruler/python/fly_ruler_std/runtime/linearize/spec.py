"""线性化规格定义。"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field, model_validator


class LinearizationSpec(BaseModel):
    """线性化规格。"""

    x_op: dict[str, float | list[float]] = Field(
        default_factory=dict,
        description="状态操作点 {完整状态路径: value}。未指定维度用零填充。",
    )
    """状态操作点 `{完整状态路径: 值}`，未指定的维度补零。"""

    u_op: dict[str, float | list[float]] = Field(
        default_factory=dict,
        description="输入操作点 {完整输入路径: value}。",
    )
    """输入操作点 `{完整输入路径: 值}`。"""

    p_override: dict[str, Any] = Field(
        default_factory=dict,
        description=(
            "参数覆盖值 {完整参数路径: value}（支持 scalar, list, 嵌套 list 等）。"
            "默认使用编译时的值。"
        ),
    )
    """参数覆盖 `{完整参数路径: 值}`，支持标量、列表与嵌套列表；默认使用编译时的值。"""

    x_keys: list[str] | None = Field(
        default=None, description="要线性化的完整状态路径。None = 全选。"
    )
    """要线性化的完整状态路径；`None` 表示全选。"""

    u_keys: list[str] | None = Field(
        default=None, description="要线性化的完整输入路径。None = 全选。"
    )
    """要线性化的完整输入路径；`None` 表示全选。"""

    y_keys: list[str] | None = Field(
        default=None, description="要线性化的完整输出路径。None = 全选。"
    )
    """要线性化的完整输出路径；`None` 表示全选。"""

    state_mapping: dict[str, str] = Field(
        default_factory=dict,
        description="状态变换: {完整状态路径: 完整输出路径}。",
    )
    """状态变换 `{完整状态路径: 完整输出路径}`。"""

    @model_validator(mode="after")
    def _validate_mapping_rules(self):
        """验证状态变换规则。"""
        if self.state_mapping:
            for x_key, y_key in self.state_mapping.items():
                if x_key == y_key:
                    raise ValueError(
                        f"state_mapping key and value must differ: {x_key}"
                    )
        return self


__all__ = [
    "LinearizationSpec",
]
