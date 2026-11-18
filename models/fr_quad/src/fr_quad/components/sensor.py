"""外部驱动噪声的确定性 19 通道观测向量。"""

from __future__ import annotations

import math

import fly_ruler_core as fr
from pydantic import BaseModel, ConfigDict, field_validator

from fr_quad.layout import Y_DIM

__all__ = ["SensorNoiseConfig", "QuadSensor"]


class SensorNoiseConfig(BaseModel):
    """外部 19 通道噪声向量的 1σ 缩放系数。

    模型自身不生成随机值，而是接收标准化样本并按
    `measurement = truth + std * sample` 计算测量值。位置与速度位于 NED，
    欧拉角、陀螺与比力遵循 FRD 约定。

    Attributes:
        model_config: 冻结局部结构并拒绝未知字段的 Pydantic 校验策略。
        position_std: NED 位置 1σ，`(3,)`，m，逐元素非负，默认
            `[0.05, 0.05, 0.10]`。
        velocity_std: NED 速度 1σ，`(3,)`，m/s，逐元素非负，默认 `[0.02] * 3`。
        euler_std: FRD 欧拉角 1σ，`(3,)`，rad，逐元素非负，默认 `[0.002] * 3`。
        gyro_std: FRD 机体角速度 1σ，`(3,)`，rad/s，逐元素非负，默认
            `[0.001] * 3`。
        specific_force_std: FRD 比力 1σ，`(3,)`，m/s^2，逐元素非负，默认
            `[0.02] * 3`。
        rpm_std: 四个旋翼转速 1σ，`(4,)`，rpm，逐元素非负，默认 `[5.0] * 4`。
    """

    model_config = ConfigDict(
        frozen=True, extra="forbid", allow_inf_nan=False, validate_default=True
    )

    position_std: tuple[float, ...] = (0.05, 0.05, 0.1)
    velocity_std: tuple[float, ...] = (0.02,) * 3
    euler_std: tuple[float, ...] = (0.002,) * 3
    gyro_std: tuple[float, ...] = (0.001,) * 3
    specific_force_std: tuple[float, ...] = (0.02,) * 3
    rpm_std: tuple[float, ...] = (5.0,) * 4

    @field_validator(
        "position_std",
        "velocity_std",
        "euler_std",
        "gyro_std",
        "specific_force_std",
    )
    @classmethod
    def validate_vector3_std(cls, value: tuple[float, ...]) -> tuple[float, ...]:
        """校验三维标准差向量由 3 个有限的非负值组成。

        Args:
            value: 待校验的标准差 tuple。

        Returns:
            通过校验的原 tuple。

        Raises:
            ValueError: 长度不为 3，或存在非有限值、负值。
        """

        if len(value) != 3 or any(
            not math.isfinite(item) or item < 0.0 for item in value
        ):
            raise ValueError(
                "sensor vector standard deviations must be 3 nonnegative values"
            )
        return value

    @field_validator("rpm_std")
    @classmethod
    def validate_rpm_std(cls, value: tuple[float, ...]) -> tuple[float, ...]:
        """校验四个旋翼转速的标准差向量由 4 个有限的非负值组成。

        Args:
            value: 待校验的标准差 tuple。

        Returns:
            通过校验的原 tuple。

        Raises:
            ValueError: 长度不为 4，或存在非有限值、负值。
        """

        if len(value) != 4 or any(
            not math.isfinite(item) or item < 0.0 for item in value
        ):
            raise ValueError("rpm_std must contain 4 nonnegative values")
        return value

    def flat_std(self) -> list[float]:
        """按公开传感器向量顺序返回各通道标准差。

        Returns:
            `(19,)` 标准差列表，通道顺序为位置 `0:3`、速度 `3:6`、欧拉角
            `6:9`、角速度 `9:12`、比力 `12:15` 和旋翼转速 `15:19`。
        """

        return [
            *self.position_std,
            *self.velocity_std,
            *self.euler_std,
            *self.gyro_std,
            *self.specific_force_std,
            *self.rpm_std,
        ]


@fr.block(config=SensorNoiseConfig)
def QuadSensor(cfg: SensorNoiseConfig) -> None:
    """返回干净真值与叠加按标准差缩放的标准化噪声后的测量值。

    Args:
        cfg: 传感器噪声配置，提供 19 个通道各自的 1σ 标准差。

    Note:
        输入端口：`position` 为 `(3,)` m，`velocity` 为 `(3,)` m/s，`euler` 为
        `(3,)` rad，`gyro` 为 `(3,)` rad/s，`specific_force` 为 `(3,)` m/s^2，
        `rpm` 为 `(4,)` rpm（固定旋翼顺序），`noise` 为 `(19,)` 标准化样本。

        若希望按高斯解释，`noise` 应传入零均值、单位方差样本，全部取零则观测完全
        确定。采样率、相关性、零偏与随机种子都由调用方负责，该块不保存隐藏状态。

        输出端口 `clean_y` 与 `measurement` 均为 `(19,)`，通道顺序为 NED 位置
        `0:3`（m）、NED 速度 `3:6`（m/s）、FRD 欧拉角 `6:9`（rad）、FRD 机体
        角速度 `9:12`（rad/s）、FRD 比力 `12:15`（m/s^2）和四个旋翼转速
        `15:19`（rpm，固定旋翼顺序）。
    """

    position = fr.input("position", (3,), unit="m")
    velocity = fr.input("velocity", (3,), unit="m/s")
    euler = fr.input("euler", (3,), unit="rad")
    gyro = fr.input("gyro", (3,), unit="rad/s")
    specific_force = fr.input("specific_force", (3,), unit="m/s^2")
    rpm = fr.input("rpm", (4,), unit="rpm")
    noise = fr.input(
        "noise",
        (Y_DIM,),
        description="Standardized sensor noise in the documented 19-channel layout",
    )

    # Public layout: NED position, NED velocity, FRD Euler/gyro/specific force,
    # then the four rotor speeds in the model's fixed motor order.
    clean = fr.math.concatenate([position, velocity, euler, gyro, specific_force, rpm])
    measurement = clean + noise * fr.math.vector(cfg.flat_std())
    fr.output("clean_y", clean, dim=(Y_DIM,), description="Clean sensor vector")
    fr.output(
        "measurement",
        measurement,
        dim=(Y_DIM,),
        description="Noisy sensor vector",
    )
