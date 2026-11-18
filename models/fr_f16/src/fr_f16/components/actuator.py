"""F-16 四通道执行机构配置与 std 适配。"""

from __future__ import annotations

import numpy as np
from fly_ruler_core.api.types import BlockHandle
from fly_ruler_std.blocks.actuator import SimpleActuator, SimpleActuatorConfig
from fly_ruler_std.libs.units import Force
from pydantic import BaseModel, ConfigDict, model_validator

__all__ = ["F16ControlLimits", "F16Actuator"]


class F16ControlLimits(BaseModel):
    """SI 单位的控制限幅 ``[thrust_N, ele_rad, ail_rad, rud_rad]``。

    Attributes:
        thrust_cmd_limit_top: 推力上限 ``[N]``。
        thrust_cmd_limit_bottom: 推力下限 ``[N]``。
        thrust_rate_limit: 推力变化率上限 ``[N/s]``。
        ele_cmd_limit_top: 升降舵上限 ``[rad]``。
        ele_cmd_limit_bottom: 升降舵下限 ``[rad]``。
        ele_rate_limit: 升降舵速率上限 ``[rad/s]``。
        ail_cmd_limit_top: 副翼上限 ``[rad]``。
        ail_cmd_limit_bottom: 副翼下限 ``[rad]``。
        ail_rate_limit: 副翼速率上限 ``[rad/s]``。
        rud_cmd_limit_top: 方向舵上限 ``[rad]``。
        rud_cmd_limit_bottom: 方向舵下限 ``[rad]``。
        rud_rate_limit: 方向舵速率上限 ``[rad/s]``。
        lower: 四通道位置下限打包 ``[N, rad, rad, rad]``。
        upper: 四通道位置上限打包 ``[N, rad, rad, rad]``。
        rates: 四通道速率上限打包 ``[N/s, rad/s, rad/s, rad/s]``。
        gains: 四通道一阶执行机构增益打包。
    """

    model_config = ConfigDict(frozen=True, extra="forbid", allow_inf_nan=False)
    """冻结局部参数并拒绝非有限值与未知字段。"""

    thrust_cmd_limit_top: float = Force.lbf_to_n(19000.0)
    thrust_cmd_limit_bottom: float = Force.lbf_to_n(1000.0)
    thrust_rate_limit: float = Force.lbf_to_n(10000.0)
    ele_cmd_limit_top: float = np.deg2rad(25.0)
    ele_cmd_limit_bottom: float = np.deg2rad(-25.0)
    ele_rate_limit: float = np.deg2rad(60.0)
    ail_cmd_limit_top: float = np.deg2rad(21.5)
    ail_cmd_limit_bottom: float = np.deg2rad(-21.5)
    ail_rate_limit: float = np.deg2rad(80.0)
    rud_cmd_limit_top: float = np.deg2rad(30.0)
    rud_cmd_limit_bottom: float = np.deg2rad(-30.0)
    rud_rate_limit: float = np.deg2rad(120.0)

    @property
    def lower(self) -> list[float]:
        """返回四通道位置下限 ``[N, rad, rad, rad]``。

        Returns:
            顺序为推力、升降舵、副翼、方向舵的下限列表。
        """
        return [
            self.thrust_cmd_limit_bottom,
            self.ele_cmd_limit_bottom,
            self.ail_cmd_limit_bottom,
            self.rud_cmd_limit_bottom,
        ]

    @property
    def upper(self) -> list[float]:
        """返回四通道位置上限 ``[N, rad, rad, rad]``。

        Returns:
            顺序为推力、升降舵、副翼、方向舵的上限列表。
        """
        return [
            self.thrust_cmd_limit_top,
            self.ele_cmd_limit_top,
            self.ail_cmd_limit_top,
            self.rud_cmd_limit_top,
        ]

    @property
    def rates(self) -> list[float]:
        """返回四通道速率上限 ``[N/s, rad/s, rad/s, rad/s]``。

        Returns:
            顺序为推力、升降舵、副翼、方向舵的速率上限列表。
        """
        return [
            self.thrust_rate_limit,
            self.ele_rate_limit,
            self.ail_rate_limit,
            self.rud_rate_limit,
        ]

    @property
    def gains(self) -> list[float]:
        """返回四通道一阶执行机构增益。

        Returns:
            顺序为推力、升降舵、副翼、方向舵的增益 ``[1.0, 20.2, 20.2, 20.2]``。
        """
        return [1.0, 20.2, 20.2, 20.2]

    @model_validator(mode="after")
    def validate_limits(self) -> F16ControlLimits:
        """检查四个位置区间和正速率。

        Returns:
            通过检查的执行机构配置。

        Raises:
            ValueError: 下限不小于上限，或速率不为正。
        """
        if any(lo >= hi for lo, hi in zip(self.lower, self.upper, strict=True)):
            raise ValueError("actuator intervals must be increasing")
        if any(rate <= 0 for rate in self.rates):
            raise ValueError("actuator rates must be positive")
        return self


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
