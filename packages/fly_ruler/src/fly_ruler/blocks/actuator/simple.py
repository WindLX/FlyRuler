from __future__ import annotations

from typing import Type
import numpy as np
from pydantic import Field

from fly_ruler.core import MathBackend, Mou, Block, BlockDefinition, BlockConfig
from ..registry import register


class _SimpleActuatorConfig(BlockConfig):
    adim: int = Field(1, gt=0, description="Actuator dimension")
    is_trim: bool = Field(False, description="Whether the actuator is in trimmed mode")


@register(category="Actuators")
class SimpleActuator(Block[Mou, _SimpleActuatorConfig]):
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
        backend: Type[MathBackend[Mou]],
        name: str = "actuator",
        *,
        config: _SimpleActuatorConfig,
    ):
        super().__init__(backend, name, is_direct_feedthrough=False, config=config)

    @classmethod
    def define(cls, config: _SimpleActuatorConfig) -> BlockDefinition:
        bd = (
            BlockDefinition()
            .declare_input("cmd", shape=(config.adim,), desc="Actuator command")
            .declare_output("pos", shape=(config.adim,), desc="Actuator position")
            .declare_state("pos", shape=(config.adim,), desc="Actuator position")
            .declare_param(
                "gain",
                shape=(config.adim,),
                default=np.ones((config.adim,)),
                desc="Actuator gain",
            )
            .declare_param(
                "rate_limit",
                shape=(config.adim,),
                default=np.ones((config.adim,)),
                desc="Actuator rate limit",
            )
            .declare_param(
                "position_lower",
                shape=(config.adim,),
                default=-np.array([np.inf] * config.adim),
                desc="Actuator position lower limit",
            )
            .declare_param(
                "position_upper",
                shape=(config.adim,),
                default=np.array([np.inf] * config.adim),
                desc="Actuator position upper limit",
            )
            .declare_param(
                "initial_position",
                shape=(config.adim,),
                default=np.zeros((config.adim,)),
                desc="Initial actuator position",
            )
        )
        return bd

    def initialize(self, p: dict[str, Mou]) -> dict[str, dict[str, Mou]]:
        init_pos = p["initial_position"]
        return {"x": {"pos": init_pos}}

    def compute_derivatives(
        self,
        t: Mou,
        x: dict[str, Mou],
        xd: dict[str, Mou],
        u: dict[str, Mou],
        p: dict[str, Mou],
    ):
        backend = self.backend

        val_cmd = u["cmd"]
        val_pos = x["pos"]

        gain = p["gain"]
        rate_limit = p["rate_limit"]
        position_lower = p["position_lower"]
        position_upper = p["position_upper"]
        is_trim = self.config.is_trim

        if is_trim:
            error = val_cmd - val_pos
            dpos = gain * error
        else:
            val_cmd = backend.clip(val_cmd, position_lower, position_upper)
            error = val_cmd - val_pos
            dpos = gain * error
            dpos = backend.clip(dpos, -rate_limit, rate_limit)

        return {"pos": dpos}

    def compute_outputs(
        self,
        t: Mou,
        x: dict[str, Mou],
        xd: dict[str, Mou],
        u: dict[str, Mou],
        p: dict[str, Mou],
    ):
        val_pos = x["pos"]
        return {"pos": val_pos}
