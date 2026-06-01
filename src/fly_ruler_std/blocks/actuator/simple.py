from __future__ import annotations

from typing import Type

from fly_ruler_core import (
    Block,
    BlockConfig,
    BlockDefinition,
    MathBackend,
    Symbol,
    SymbolGroup,
    System,
)
from pydantic import Field

from ..registry import register

_NO_LIMIT = 1.0e12


def _filled(size: int, value: float) -> list[float]:
    return [value] * size


class _SimpleActuatorConfig(BlockConfig):
    adim: int = Field(1, gt=0, description="Actuator dimension")
    is_trim: bool = Field(False, description="Whether the actuator is in trimmed mode")
    gain: list[float] | None = Field(
        None, description="Actuator gain (overrides default)"
    )
    rate_limit: list[float] | None = Field(
        None, description="Actuator rate limit (overrides default)"
    )
    position_lower: list[float] | None = Field(
        None, description="Actuator position lower limit"
    )
    position_upper: list[float] | None = Field(
        None, description="Actuator position upper limit"
    )
    initial_position: list[float] | None = Field(
        None, description="Initial actuator position"
    )


@register(category="Actuators")
class SimpleActuator(Block[_SimpleActuatorConfig, Symbol]):
    """
    简单执行器模型 Block。
    模拟执行器的动态响应特性。

    状态变量:
        pos: 执行器位置
    输入变量:
        cmd: 执行器命令信号
    """

    Config = _SimpleActuatorConfig

    def __init__(
        self,
        backend: Type[MathBackend[Symbol]],
        name: str = "actuator",
        *,
        parent: System,
        config: _SimpleActuatorConfig,
    ):
        super().__init__(
            backend=backend,
            name=name,
            parent=parent,
            config=config,
        )

    @classmethod
    def define(cls, config: _SimpleActuatorConfig) -> BlockDefinition:
        bd = (
            BlockDefinition()
            .declare_input("command", dim=(config.adim,), desc="Actuator command")
            .declare_output(
                "position_out",
                dim=(config.adim,),
                desc="Actuator position",
                source="state",
            )
            .declare_state(
                "position", dim=(config.adim,), desc="Actuator position state"
            )
            .declare_param(
                "gain",
                dim=(config.adim,),
                desc="Actuator gain",
                default=config.gain
                if config.gain is not None
                else _filled(config.adim, 1.0),
            )
            .declare_param(
                "rate_limit",
                dim=(config.adim,),
                desc="Actuator rate limit",
                default=config.rate_limit
                if config.rate_limit is not None
                else _filled(config.adim, _NO_LIMIT),
            )
            .declare_param(
                "position_lower",
                dim=(config.adim,),
                desc="Actuator position lower limit",
                default=config.position_lower
                if config.position_lower is not None
                else _filled(config.adim, -_NO_LIMIT),
            )
            .declare_param(
                "position_upper",
                dim=(config.adim,),
                desc="Actuator position upper limit",
                default=config.position_upper
                if config.position_upper is not None
                else _filled(config.adim, _NO_LIMIT),
            )
            .declare_param(
                "initial_position",
                dim=(config.adim,),
                desc="Initial actuator position",
                default=config.initial_position
                if config.initial_position is not None
                else _filled(config.adim, 0.0),
            )
        )
        return bd

    def compute_state_dep_outputs(
        self,
        t: Symbol,
        x: SymbolGroup,
        xd: SymbolGroup,
        p: SymbolGroup,
    ) -> SymbolGroup[Symbol]:
        return SymbolGroup(position_out=x.position)

    def compute_derivatives(
        self,
        t: Symbol,
        x: SymbolGroup,
        xd: SymbolGroup,
        u: SymbolGroup,
        p: SymbolGroup,
    ) -> SymbolGroup[Symbol]:
        backend = self.backend

        val_cmd = u.command
        val_pos = x.position

        gain = p.gain
        rate_limit = p.rate_limit
        position_lower = p.position_lower
        position_upper = p.position_upper

        if self.config.is_trim:
            error = val_cmd - val_pos
            dpos = gain * error
        else:
            val_cmd = backend.clip(val_cmd, position_lower, position_upper)
            error = val_cmd - val_pos
            dpos = gain * error
            dpos = backend.clip(dpos, -rate_limit, rate_limit)

        return SymbolGroup(position=dpos)

    def constrain_continuous_states(
        self,
        t: Symbol,
        x: SymbolGroup[Symbol],
        xd: SymbolGroup[Symbol],
        u: SymbolGroup[Symbol],
        p: SymbolGroup[Symbol],
    ) -> SymbolGroup[Symbol]:
        if self.config.is_trim:
            return x
        else:
            backend = self.backend
            position_lower = p.position_lower
            position_upper = p.position_upper

            return SymbolGroup(
                position=backend.clip(x.position, position_lower, position_upper)
            )
