"""外部驱动噪声的确定性 19 通道观测向量。"""

from fly_ruler_core import api as fr

from fr_quad.config import SensorNoiseConfig

SENSOR_DIM = 19
"""观测向量的通道数：位置、速度、欧拉角、角速度、比力各 3 路，加 4 路转速。"""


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
        (SENSOR_DIM,),
        description="Standardized sensor noise in the documented 19-channel layout",
    )

    # Public layout: NED position, NED velocity, FRD Euler/gyro/specific force,
    # then the four rotor speeds in the model's fixed motor order.
    clean = fr.math.concatenate([position, velocity, euler, gyro, specific_force, rpm])
    measurement = clean + noise * fr.math.vector(cfg.flat_std())
    fr.output("clean_y", clean, dim=(SENSOR_DIM,), description="Clean sensor vector")
    fr.output(
        "measurement",
        measurement,
        dim=(SENSOR_DIM,),
        description="Noisy sensor vector",
    )
