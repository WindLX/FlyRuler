"""确定性的 23 通道传感器与局部噪声配置。"""

from __future__ import annotations

import fly_ruler_core as fr
import numpy as np
from fly_ruler_std.libs.units import Pressure
from pydantic import BaseModel, ConfigDict, Field, field_validator

from ..layout import Y_DIM

__all__ = ["F16SensorNoiseConfig", "F16Sensor"]


class F16SensorNoiseConfig(BaseModel):
    """固定 23 通道传感器向量的一倍标准差尺度。

    模型计算 ``measurement = truth + std * sample``，内部从不生成随机数。
    位置/速度使用 NED；欧拉角、陀螺和比力遵循 FRD 约定。控制量顺序为推力、
    升降舵、副翼和方向舵，混合单位 ``[N, rad, rad, rad]``。

    Attributes:
        position_std: NED 位置标准差 ``[m]``，3 元非负。
        velocity_std: NED 速度标准差 ``[m/s]``，3 元非负。
        euler_std: 欧拉角标准差 ``[rad]``，3 元非负。
        gyro_std: 陀螺标准差 ``[rad/s]``，3 元非负。
        specific_force_std: 比力标准差 ``[m/s^2]``，3 元非负。
        alpha_std: 迎角标准差 ``[rad]``，非负。
        beta_std: 侧滑角标准差 ``[rad]``，非负。
        tas_std: 真空速标准差 ``[m/s]``，非负。
        qbar_std: 动压标准差 ``[Pa]``，非负。
        control_std: 控制量标准差 ``[N, rad, rad, rad]``，4 元非负。
    """

    model_config = ConfigDict(frozen=True, extra="forbid", allow_inf_nan=False)
    """冻结噪声尺度，不在模型内随机采样。"""
    position_std: tuple[float, ...] = (0.05, 0.05, 0.10)
    velocity_std: tuple[float, ...] = (0.02,) * 3
    euler_std: tuple[float, ...] = (0.002,) * 3
    gyro_std: tuple[float, ...] = (0.001,) * 3
    specific_force_std: tuple[float, ...] = (0.02,) * 3
    alpha_std: float = Field(default=float(np.deg2rad(0.125)), ge=0.0)
    beta_std: float = Field(default=float(np.deg2rad(0.125)), ge=0.0)
    tas_std: float = Field(default=0.5, ge=0.0)
    qbar_std: float = Field(default=Pressure.psi_to_pa(0.00028), ge=0.0)
    control_std: tuple[float, ...] = (0.0, *(float(np.deg2rad(0.01)),) * 3)

    @field_validator(
        "position_std",
        "velocity_std",
        "euler_std",
        "gyro_std",
        "specific_force_std",
    )
    @classmethod
    def validate_vector3_std(cls, value: tuple[float, ...]) -> tuple[float, ...]:
        """校验三元传感器标准差为有限非负值。

        Args:
            value: 待校验的 3 元标准差列表。

        Returns:
            校验通过时原样返回该列表。

        Raises:
            ValueError: 长度不是 3，或存在非有限值或负值。
        """
        if len(value) != 3 or any(
            not np.isfinite(item) or item < 0.0 for item in value
        ):
            raise ValueError(
                "sensor vector standard deviations must contain 3 finite, "
                "nonnegative values"
            )
        return value

    @field_validator("control_std")
    @classmethod
    def validate_control_std(cls, value: tuple[float, ...]) -> tuple[float, ...]:
        """校验四元控制标准差为有限非负值。

        Args:
            value: 待校验的 4 元标准差列表。

        Returns:
            校验通过时原样返回该列表。

        Raises:
            ValueError: 长度不是 4，或存在非有限值或负值。
        """
        if len(value) != 4 or any(
            not np.isfinite(item) or item < 0.0 for item in value
        ):
            raise ValueError("control_std must contain 4 nonnegative finite values")
        return value

    def flat_std(self) -> list[float]:
        """按公开的 23 通道 ``clean_y/y`` 顺序返回尺度。

        Returns:
            位置、速度、欧拉角、陀螺、比力、迎角、侧滑角、TAS、动压与控制的
            23 元拼接列表。
        """

        return [
            *self.position_std,
            *self.velocity_std,
            *self.euler_std,
            *self.gyro_std,
            *self.specific_force_std,
            self.alpha_std,
            self.beta_std,
            self.tas_std,
            self.qbar_std,
            *self.control_std,
        ]


@fr.block(config=F16SensorNoiseConfig)
def F16Sensor(cfg: F16SensorNoiseConfig) -> None:
    """组装真值并叠加外部提供的标准化噪声。

    通道顺序为位置、NED 速度、欧拉角、陀螺、比力、迎角、侧滑角、TAS、动压
    和实际控制量。采样、随机种子、零偏与相关性由调用方负责，不隐藏为模型状态。

    Args:
        cfg: 23 通道一倍标准差尺度配置。
    """

    position = fr.input("position", (3,), unit="m")
    velocity = fr.input("velocity", (3,), unit="m/s")
    euler = fr.input("euler", (3,), unit="rad")
    gyro = fr.input("gyro", (3,), unit="rad/s")
    specific_force = fr.input("specific_force", (3,), unit="m/s^2")
    alpha = fr.input("alpha", (1,), unit="rad")
    beta = fr.input("beta", (1,), unit="rad")
    tas = fr.input("tas", (1,), unit="m/s")
    qbar = fr.input("qbar", (1,), unit="Pa")
    control = fr.input(
        "control",
        (4,),
        description="Actual [thrust_N, elevator_rad, aileron_rad, rudder_rad]",
    )
    noise = fr.input(
        "noise",
        (Y_DIM,),
        description="Standardized noise in the fixed 23-channel layout",
    )

    clean = fr.math.concatenate(
        [
            position,
            velocity,
            euler,
            gyro,
            specific_force,
            alpha,
            beta,
            tas,
            qbar,
            control,
        ]
    )
    measurement = clean + noise * fr.math.vector(cfg.flat_std())
    fr.output("clean_y", clean, dim=(Y_DIM,), description="Clean F-16 sensor vector")
    fr.output(
        "measurement",
        measurement,
        dim=(Y_DIM,),
        description="Noisy F-16 sensor vector",
    )
