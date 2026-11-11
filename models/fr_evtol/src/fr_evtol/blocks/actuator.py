"""eVTOL 执行机构块。

本模块只把控制限幅封装成 std 的四通道 `SimpleActuator`，不含推进、气动力
与旋翼控制分配。
"""

from __future__ import annotations

from fly_ruler_core.api.types import BlockHandle
from fly_ruler_std.blocks.actuator import SimpleActuator, SimpleActuatorConfig

from fr_evtol.config import eVTOLControlLimits


def eVTOLActuator(limits: eVTOLControlLimits, name: str = "actuator") -> BlockHandle:
    """创建四通道 SI 执行机构块。

    Args:
        limits: 控制限幅配置，提供四通道上下限、速率与增益；通道顺序为
            [thrust_N, ele_rad, ail_rad, rud_rad]。
        name: 块名称，默认 "actuator"。

    Returns:
        配置好的 `SimpleActuator` 实例：维度 4，初始位置为
        [limits.thrust_cmd_limit_bottom, 0, 0, 0]，且不暴露参数。
    """

    return SimpleActuator(
        name,
        SimpleActuatorConfig(
            adim=4,
            is_trim=False,
            gain=limits.gains,
            rate_limit=limits.rates,
            position_lower=limits.lower,
            position_upper=limits.upper,
            initial_position=[limits.thrust_cmd_limit_bottom, 0.0, 0.0, 0.0],
            expose_params=False,
        ),
    )
