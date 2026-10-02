"""fr_quad 的校验配置模型与 TOML 加载器。

除显式标注为 RPM/PWM 的量外，所有物理量使用 SI 单位；坐标类设置遵循 NED
世界轴与 FRD 机体轴。TOML 文件仍是可人工编辑的事实源，这些 Pydantic 模型只为
程序化使用提供默认值，并拒绝结构非法的配置。
"""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import rtoml
from fly_ruler_std.blocks.physics import (
    GroundContactConfig,
    GroundContactPointConfig,
)
from pydantic import BaseModel, Field, field_validator


def _default_ground_config() -> GroundContactConfig:
    """构造四旋翼使用的对称四点滑橇地面接触配置。

    Returns:
        启用接触的 `GroundContactConfig`，四个接触点相对重心前后、左右对称。
    """

    points = (
        ("front_right", [0.074, 0.093, 0.08]),
        ("rear_right", [-0.074, 0.093, 0.08]),
        ("front_left", [0.074, -0.093, 0.08]),
        ("rear_left", [-0.074, -0.093, 0.08]),
    )
    return GroundContactConfig(
        enabled=True,
        friction_velocity_scale=0.05,
        contacts=[
            GroundContactPointConfig(
                name=name,
                point_body=point,
                normal_stiffness=400.0,
                normal_damping=25.0,
                rolling_resistance_coefficient=0.8,
                lateral_friction_coefficient=0.8,
                max_normal_force=200.0,
            )
            for name, point in points
        ],
    )


class UncertaintyConfig(BaseModel):
    """运行时无量纲参数扰动的统一上界。

    扰动 `delta` 把标称值缩放为 `1 + delta`；实际参数端口由质量块与气动块声明。

    Attributes:
        relative_limit: 扰动绝对值上界，无量纲，取值 `(0, 0.5]`，默认 0.5。
    """

    relative_limit: float = Field(default=0.5, gt=0.0, le=0.5)


class SensorNoiseConfig(BaseModel):
    """外部 19 通道噪声向量的 1σ 缩放系数。

    模型自身不生成随机值，而是接收标准化样本并按
    `measurement = truth + std * sample` 计算测量值。位置与速度位于 NED，
    欧拉角、陀螺与比力遵循 FRD 约定。

    Attributes:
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

    position_std: list[float] = Field(default_factory=lambda: [0.05, 0.05, 0.10])
    velocity_std: list[float] = Field(default_factory=lambda: [0.02] * 3)
    euler_std: list[float] = Field(default_factory=lambda: [0.002] * 3)
    gyro_std: list[float] = Field(default_factory=lambda: [0.001] * 3)
    specific_force_std: list[float] = Field(default_factory=lambda: [0.02] * 3)
    rpm_std: list[float] = Field(default_factory=lambda: [5.0] * 4)

    @field_validator(
        "position_std",
        "velocity_std",
        "euler_std",
        "gyro_std",
        "specific_force_std",
    )
    @classmethod
    def validate_vector3_std(cls, value: list[float]) -> list[float]:
        """校验三维标准差向量由 3 个有限的非负值组成。

        Args:
            value: 待校验的标准差列表。

        Returns:
            通过校验的原列表。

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
    def validate_rpm_std(cls, value: list[float]) -> list[float]:
        """校验四个旋翼转速的标准差向量由 4 个有限的非负值组成。

        Args:
            value: 待校验的标准差列表。

        Returns:
            通过校验的原列表。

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


class QuadRotorConfig(BaseModel):
    """完整的标称机体、动力与环境配置。

    旋翼索引数组一律使用 `[右前, 左后, 左前, 右后]` 顺序；模型为 FRD 轴下的
    X 型四旋翼。

    Attributes:
        pwm_to_rpm_breakpoints: PWM 到 RPM 标定表断点，`(10,)`，微秒级 PWM，升序。
        pwm_to_rpm_table: PWM 到 RPM 标定表取值，`(10,)`，rpm。
        rpm_to_thrust_breakpoints: RPM 到推力标定表断点，`(10,)`，rpm，升序。
        rpm_to_thrust_table: RPM 到推力标定表取值，`(10,)`，N。
        motor_time_constant: 一阶电机时间常数，s，默认 0.02。
        initial_rpm: 默认初始转速，rpm，默认 5271.2117152035735。
        cmd_min: 归一化指令下界，无量纲，默认 -1.0。
        cmd_max: 归一化指令上界，无量纲，默认 1.0。
        pwm_min: 指令下界对应的名义 PWM，默认 1000.0。
        pwm_max: 指令上界对应的名义 PWM，默认 2000.0。
        pwm_saturation_min: PWM 外推区间下界，默认 0.0。
        pwm_saturation_max: PWM 外推区间上界，默认 2400.0。
        thrust_saturation_max: 单旋翼标称推力上限，N，默认 13.72。
        arm_length: 重心到旋翼的水平距离，m，默认 0.205。
        rpm_to_rads_gain: RPM 到 rad/s 的换算增益 `2*pi/60`，默认
            0.104719755119660。
        z_torque_coefficient: 反扭矩系数 `k_Q`，N*m/(rad/s)^2，默认 1.779e-07。
        motor_directions: 四个旋翼反扭矩在机体 `+Z` 上的符号，默认
            `[1.0, 1.0, -1.0, -1.0]`。
        drag_coefficient: 等效轴向阻力系数，kg/m，默认 0.073。
        drag_speed_epsilon: 二次阻力导数的正则化速度尺度，m/s，必须大于 0，
            默认 1.0e-3。
        mass: 标称刚体质量，kg，默认 1.612868879。
        inertia: FRD 重心惯量张量，`(3, 3)`，kg*m^2，必须对称且正定。
        inertia_inv: 逆惯量张量，`(3, 3)`，1/(kg*m^2)；留空时由
            `model_post_init` 自动求逆。
        ground: 四点地面接触配置，默认见 `_default_ground_config`。
        uncertainty: 运行时参数扰动上界。
        sensor_noise: 19 通道传感器噪声 1σ 缩放。
    """

    # Static ESC/motor calibration.  Breakpoints are PWM-like microsecond
    # values and table values are mechanical revolutions per minute.
    pwm_to_rpm_breakpoints: list[float] = Field(
        default_factory=lambda: [
            1301.0,
            1347.0,
            1402.0,
            1459.0,
            1522.0,
            1591.0,
            1661.0,
            1702.0,
            1778.0,
            1932.0,
        ]
    )
    pwm_to_rpm_table: list[float] = Field(
        default_factory=lambda: [
            2847.0,
            3689.0,
            4585.0,
            5400.0,
            6400.0,
            7000.0,
            7800.0,
            8222.0,
            9300.0,
            10700.0,
        ]
    )
    rpm_to_thrust_breakpoints: list[float] = Field(
        default_factory=lambda: [
            2847.0,
            3689.0,
            4585.0,
            5400.0,
            6400.0,
            7000.0,
            7800.0,
            8222.0,
            9300.0,
            10700.0,
        ]
    )
    rpm_to_thrust_table: list[float] = Field(
        default_factory=lambda: [
            0.6664,
            1.4308,
            2.3422,
            3.3418,
            4.9098,
            5.929,
            7.399,
            7.6244,
            10.976,
            13.72,
        ]
    )
    # Symmetric first-order actuator dynamics and default state.
    motor_time_constant: float = 0.02  # s
    initial_rpm: float = 5271.2117152035735  # rpm = 552 rad/s
    # Normalized command interval and its affine nominal PWM interval.
    cmd_min: float = -1.0
    cmd_max: float = 1.0
    pwm_min: float = 1000.0
    pwm_max: float = 2000.0
    # Bounds are applied before PWM/RPM interpolation.  Values outside the
    # measured range intentionally permit extrapolation; the resulting target
    # RPM is then clamped nonnegative by the motor block.
    pwm_saturation_min: float = 0.0
    pwm_saturation_max: float = 2400.0
    # Nominal per-rotor thrust cap applied before runtime uncertainty scaling.
    thrust_saturation_max: float = 13.72  # N per rotor
    # Distance from center of mass to each rotor in the horizontal plane [m].
    arm_length: float = 0.205
    # Conversion from RPM to rad/s: 2*pi/60 [(rad/s)/rpm].
    rpm_to_rads_gain: float = 0.104719755119660
    # Q = direction*k_Q*omega^2; units N*m/(rad/s)^2.
    z_torque_coefficient: float = 1.779e-07
    # Sign of reaction torque acting on the airframe about body +Z.  These are
    # not actuator gains.  Motor order: FR, RL, FL, RR.
    motor_directions: list[float] = Field(
        default_factory=lambda: [1.0, 1.0, -1.0, -1.0]
    )
    # Effective axis-wise body-drag coefficient in F=-0.5*C*v*|v| [kg/m].
    drag_coefficient: float = 0.073
    # Velocity scale used only to regularize the derivative of quadratic drag.
    drag_speed_epsilon: float = Field(default=1.0e-3, gt=0.0)
    # Nominal rigid-body mass [kg] and FRD inertia about the center of mass
    # [kg*m^2].  Off-diagonal entries retain their algebraic matrix signs.
    mass: float = 1.612868879
    inertia: list[list[float]] = Field(
        default_factory=lambda: [
            [0.00937366, -0.00011772, 0.00007083],
            [-0.00011772, 0.01175506, -0.00011032],
            [0.00007083, -0.00011032, 0.01753355],
        ]
    )
    inertia_inv: list[list[float]] = Field(default_factory=list)
    ground: GroundContactConfig = Field(default_factory=_default_ground_config)
    uncertainty: UncertaintyConfig = Field(default_factory=lambda: UncertaintyConfig())
    sensor_noise: SensorNoiseConfig = Field(default_factory=lambda: SensorNoiseConfig())

    def model_post_init(self, __context: object) -> None:
        """校验模型计算依赖的不变量，并在未显式给出时推导逆惯量。

        Args:
            __context: Pydantic 传入的模型上下文，本实现不使用。

        Raises:
            ValueError: 标定、执行器、机体参数或惯量不满足模型约束时抛出。
        """

        finite_scalars = (
            self.motor_time_constant,
            self.initial_rpm,
            self.cmd_min,
            self.cmd_max,
            self.pwm_min,
            self.pwm_max,
            self.pwm_saturation_min,
            self.pwm_saturation_max,
            self.thrust_saturation_max,
            self.arm_length,
            self.rpm_to_rads_gain,
            self.z_torque_coefficient,
            self.drag_coefficient,
            self.drag_speed_epsilon,
            self.mass,
        )
        if not all(math.isfinite(value) for value in finite_scalars):
            raise ValueError("quad model scalar parameters must be finite")

        calibration_pairs = (
            (self.pwm_to_rpm_breakpoints, self.pwm_to_rpm_table, "PWM-to-RPM"),
            (self.rpm_to_thrust_breakpoints, self.rpm_to_thrust_table, "RPM-to-thrust"),
        )
        for axis, values, name in calibration_pairs:
            if len(axis) != len(values) or len(axis) < 2:
                raise ValueError(
                    f"{name} calibration axis and table must have equal length >= 2"
                )
            if not all(math.isfinite(value) for value in (*axis, *values)):
                raise ValueError(f"{name} calibration values must be finite")
            if any(
                right <= left for left, right in zip(axis[:-1], axis[1:], strict=True)
            ):
                raise ValueError(f"{name} calibration axis must be strictly increasing")

        if self.motor_time_constant <= 0.0:
            raise ValueError("motor_time_constant must be positive")
        if self.initial_rpm < 0.0:
            raise ValueError("initial_rpm must be nonnegative")
        if self.cmd_max <= self.cmd_min:
            raise ValueError("command interval must be increasing")
        if self.pwm_max <= self.pwm_min:
            raise ValueError("PWM interval must be increasing")
        if self.pwm_saturation_max <= self.pwm_saturation_min:
            raise ValueError("PWM saturation interval must be increasing")
        if self.thrust_saturation_max <= 0.0:
            raise ValueError("thrust_saturation_max must be positive")
        if self.arm_length <= 0.0:
            raise ValueError("arm_length must be positive")
        if self.rpm_to_rads_gain <= 0.0:
            raise ValueError("rpm_to_rads_gain must be positive")
        if self.z_torque_coefficient < 0.0:
            raise ValueError("z_torque_coefficient must be nonnegative")
        if self.drag_coefficient < 0.0:
            raise ValueError("drag_coefficient must be nonnegative")
        if self.drag_speed_epsilon <= 0.0:
            raise ValueError("drag_speed_epsilon must be positive")
        if self.mass <= 0.0:
            raise ValueError("mass must be positive")
        if len(self.motor_directions) != 4 or any(
            direction not in (-1.0, 1.0) for direction in self.motor_directions
        ):
            raise ValueError("motor_directions must contain four +1/-1 signs")
        inertia = np.asarray(self.inertia, dtype=np.float64)
        if inertia.shape != (3, 3):
            raise ValueError("inertia must have shape (3, 3)")
        if not np.all(np.isfinite(inertia)):
            raise ValueError("inertia must contain finite values")
        if not np.allclose(inertia, inertia.T):
            raise ValueError("inertia must be symmetric")
        if np.min(np.linalg.eigvalsh(inertia)) <= 0.0:
            raise ValueError("inertia must be positive definite")
        if not self.inertia_inv:
            self.inertia_inv = np.linalg.inv(inertia).tolist()
        else:
            inertia_inv = np.asarray(self.inertia_inv, dtype=np.float64)
            if inertia_inv.shape != (3, 3) or not np.all(np.isfinite(inertia_inv)):
                raise ValueError("inertia_inv must be a finite (3, 3) matrix")
            if not np.allclose(inertia @ inertia_inv, np.eye(3), rtol=1e-7, atol=1e-9):
                raise ValueError("inertia_inv must be the inverse of inertia")


def load_config(path: str | Path) -> QuadRotorConfig:
    """加载并校验一个 fr_quad TOML 文件。

    Args:
        path: TOML 文件路径，可为 `str` 或 `Path`。

    Returns:
        校验后的 `QuadRotorConfig`；未显式提供逆惯量时已由配置中的惯量求逆。

    Raises:
        FileNotFoundError: `path` 指向的文件不存在时由 `open` 抛出。
        KeyError: 缺少 `uav_model`/`fm_model` 必填小节或键时抛出。
        ValueError: 惯量形状、对称性或正定性校验失败时抛出。

    Note:
        惯量可以是行主序的九个元素扁平数组，也可以是嵌套 `3x3` 数组，加载时
        统一整形为 FRD `3x3` 张量。`ground`、`uncertainty` 与 `sensor_noise`
        小节可选，缺省时使用模型默认值；`uav_model` 与 `fm_model` 的必填键缺失
        会直接报错。

    Examples:
        ```python
        from fr_quad import load_config

        cfg = load_config("models/fr_quad/config.toml")
        ```
    """

    with open(path, "r", encoding="utf-8") as file:
        raw = rtoml.load(file.read())

    uav = raw["uav_model"]
    fm = raw["fm_model"]
    inertia = np.array(uav["inertia"], dtype=np.float64).reshape(3, 3)
    return QuadRotorConfig(
        pwm_to_rpm_breakpoints=fm["pwm_to_rpm_breakpoints"],
        pwm_to_rpm_table=fm["pwm_to_rpm_table"],
        rpm_to_thrust_breakpoints=fm["rpm_to_thrust_breakpoints"],
        rpm_to_thrust_table=fm["rpm_to_thrust_table"],
        motor_time_constant=fm["motor_time_constant"],
        initial_rpm=fm["initial_rpm"],
        cmd_min=fm["cmd_min"],
        cmd_max=fm["cmd_max"],
        pwm_min=fm["pwm_min"],
        pwm_max=fm["pwm_max"],
        pwm_saturation_min=fm["pwm_saturation_min"],
        pwm_saturation_max=fm["pwm_saturation_max"],
        thrust_saturation_max=fm["thrust_saturation_max"],
        arm_length=fm["arm_length"],
        rpm_to_rads_gain=fm["rpm_to_rads_gain"],
        z_torque_coefficient=fm["z_torque_coefficient"],
        motor_directions=fm["motor_directions"],
        drag_coefficient=fm["drag_coefficient"],
        drag_speed_epsilon=fm.get("drag_speed_epsilon", 1.0e-3),
        mass=uav["mass"],
        inertia=inertia.tolist(),
        ground=(
            GroundContactConfig.model_validate(raw["ground"])
            if "ground" in raw
            else _default_ground_config()
        ),
        uncertainty=UncertaintyConfig.model_validate(raw.get("uncertainty", {})),
        sensor_noise=SensorNoiseConfig.model_validate(raw.get("sensor_noise", {})),
    )
