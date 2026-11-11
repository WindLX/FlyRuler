"""F-16 控制执行机构块。"""

from __future__ import annotations

from fly_ruler_core.api.types import BlockHandle
from fly_ruler_std.blocks.actuator import SimpleActuator, SimpleActuatorConfig

from fr_f16.config import F16ControlLimits


def F16Actuator(limits: F16ControlLimits, name: str = "actuator") -> BlockHandle:
    """创建一阶推力/升降舵/副翼/方向舵执行机构动力学。

    通道顺序固定为 ``[thrust_N, elevator_rad, aileron_rad, rudder_rad]``。
    增益、速率限制和位置限制都来自同一份配置，饱和与状态积分交由 std 的
    ``SimpleActuator``。

    Args:
        limits: 控制限幅配置，含位置上下限 ``[N, rad, rad, rad]``、速率和增益。
        name: 子系统实例名，默认为 ``"actuator"``。

    Returns:
        std ``SimpleActuator`` 子系统句柄。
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
