"""确定性的 23 通道 F-16 观测模型。"""

from fly_ruler_core import api as fr

from fr_f16.config import F16SensorNoiseConfig

SENSOR_DIM = 23
"""观测向量的通道数：位置、速度、欧拉角、角速度、比力各 3 路，加 5 个标量。"""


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
        (SENSOR_DIM,),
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
    fr.output(
        "clean_y", clean, dim=(SENSOR_DIM,), description="Clean F-16 sensor vector"
    )
    fr.output(
        "measurement",
        measurement,
        dim=(SENSOR_DIM,),
        description="Noisy F-16 sensor vector",
    )
