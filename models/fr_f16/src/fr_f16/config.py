"""SI、NED/FRD 的 FlyRuler F-16 模型校验配置。

所有公开量使用 SI 单位。HIFI 表保留原始 NASA/pyf16 坐标轴与单位，只在气动
查表边界做换算。运行时风、传感器噪声和不确定度输入都是确定性的：调用方显式
提供标准化样本或相对扰动。
"""

from __future__ import annotations

from typing import Literal

import numpy as np
from fly_ruler_std.blocks.physics import (
    GroundContactConfig,
    GroundContactPointConfig,
)
from fly_ruler_std.libs.units import (
    Force,
    Inertia,
    Length,
    Mass,
    Pressure,
    Speed,
)
from pydantic import BaseModel, Field, field_validator

F16AtmosphereModel = Literal["pyf16", "atmos76"]
"""大气模型选择：`pyf16` 复刻源模型实现，`atmos76` 使用 US Standard 1976。"""


class F16PlantConstants(BaseModel):
    """SI 单位的标称刚体与气动参考常数。

    惯量张量在 FRD 机体系下相对质心定义，非对角项保留矩阵的代数符号，
    而不是存储无符号的惯性积。

    Attributes:
        mass: 标称质量 ``[kg]``，须为正。
        b: 翼展 ``[m]``，须为正。
        s: 机翼参考面积 ``[m^2]``，须为正。
        c_bar: 平均气动弦长 ``[m]``，须为正。
        x_cg_r: 气动参考点纵向位置，以平均弦长归一化。
        x_cg: 实际质心纵向位置，以平均弦长归一化。
        inertia: 3x3 FRD 惯量张量 ``[kg*m^2]``。
        inertia_inv: 惯量逆矩阵 ``[1/(kg*m^2)]``，留空时由 ``inertia`` 求逆。
    """

    mass: float = Field(default=Mass.slug_to_kg(636.94), gt=0.0)  # kg
    b: float = Field(default=Length.ft_to_m(30.0), gt=0.0)  # Wing span [m].
    s: float = Field(default=Length.ft_to_m(1.0) ** 2 * 300.0, gt=0.0)  # Area [m^2].
    c_bar: float = Field(default=Length.ft_to_m(11.32), gt=0.0)  # Mean chord [m].
    x_cg_r: float = 0.35
    x_cg: float = 0.30
    inertia: list[list[float]] = Field(
        default_factory=lambda: [
            [Inertia.slug_ft2_to_kg_m2(9496.0), 0.0, -Inertia.slug_ft2_to_kg_m2(982.0)],
            [0.0, Inertia.slug_ft2_to_kg_m2(55814.0), 0.0],
            [
                -Inertia.slug_ft2_to_kg_m2(982.0),
                0.0,
                Inertia.slug_ft2_to_kg_m2(63100.0),
            ],
        ]
    )
    inertia_inv: list[list[float]] = Field(default_factory=list)

    def model_post_init(self, __context: object) -> None:
        """校验 FRD 惯量张量，并在未提供时求逆。

        Args:
            __context: pydantic 传入的初始化上下文，本方法不使用。

        Raises:
            ValueError: 惯量形状不是 3x3、含非有限值、不对称或非正定。
        """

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
        alpha_limit_top: 气动迎角上限 ``[rad]``。
        alpha_limit_bottom: 迎角下限 ``[rad]``。
        beta_limit_top: 侧滑角上限 ``[rad]``。
        beta_limit_bottom: 侧滑角下限 ``[rad]``。
        lower: 四通道位置下限打包 ``[N, rad, rad, rad]``。
        upper: 四通道位置上限打包 ``[N, rad, rad, rad]``。
        rates: 四通道速率上限打包 ``[N/s, rad/s, rad/s, rad/s]``。
        gains: 四通道一阶执行机构增益打包。
    """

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
    alpha_limit_top: float = np.deg2rad(45.0)
    alpha_limit_bottom: float = np.deg2rad(-20.0)
    beta_limit_top: float = np.deg2rad(30.0)
    beta_limit_bottom: float = np.deg2rad(-30.0)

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


class F16InitialCondition(BaseModel):
    """由通用 pyf16 算例换算得到的默认 SI 初始条件。

    ``pos_ned`` 使用 NED，``vel_body`` 使用 FRD。欧拉角只是便于人工编辑的
    初始化形式；编译后的状态存的是 ``quat`` 属性给出的标量在前 body-to-NED
    四元数。

    Attributes:
        pos_ned: NED 位置 ``[m]``。
        vel_body: FRD 机体系速度 ``[m/s]``。
        euler: 欧拉角 ``[rad]``，顺序 ``[roll, pitch, yaw]``。
        omega_body: FRD 机体角速度 ``[rad/s]``。
        control: 初始控制 ``[thrust_N, elevator_rad, aileron_rad, rudder_rad]``。
        quat: 由 ``euler`` 换算的标量在前 body-to-NED 四元数 ``[w, x, y, z]``。
    """

    pos_ned: list[float] = Field(
        default_factory=lambda: [0.0, 0.0, -Length.ft_to_m(10000.0)]
    )
    vel_body: list[float] = Field(
        default_factory=lambda: [Speed.fps_to_mps(500.0), 0.0, 0.0]
    )
    euler: list[float] = Field(default_factory=lambda: [0.0, 0.0, 0.0])
    omega_body: list[float] = Field(default_factory=lambda: [0.0, 0.0, 0.0])
    control: list[float] = Field(
        default_factory=lambda: [Force.lbf_to_n(1000.0), 0.0, 0.0, 0.0]
    )

    @property
    def quat(self) -> list[float]:
        """返回标量在前的 body-to-NED 四元数 ``[w, x, y, z]``。

        Returns:
            由 ``euler`` 换算得到的四元数列表，标量分量在首位。
        """
        phi, theta, psi = self.euler
        cp, sp = np.cos(phi * 0.5), np.sin(phi * 0.5)
        ct, st = np.cos(theta * 0.5), np.sin(theta * 0.5)
        cy, sy = np.cos(psi * 0.5), np.sin(psi * 0.5)
        return [
            float(cp * ct * cy + sp * st * sy),
            float(sp * ct * cy - cp * st * sy),
            float(cp * st * cy + sp * ct * sy),
            float(cp * ct * sy - sp * st * cy),
        ]


class F16WindConfig(BaseModel):
    """稳态风、风切变与 Dryden 默认值。

    ``wind_direction`` 是从 NED 正北顺时针量取的弧度。运行时参数可以在不重新
    编译的情况下调整风速、风向和湍流强度。Dryden 成形滤波器使用植物常数中
    配置的翼展，并在此保留低/高空标定参数。

    Attributes:
        runway_altitude: NED 参考跑道高度 ``[m]``。
        wind_speed: 参考稳态风速 ``[m/s]``，非负。
        wind_direction: 平均风向 ``[rad]``，从正北顺时针。
        turbulence_level: Dryden 湍流强度，取值范围 0~7。
        wind_speed_low: Dryden 低空风速输入 ``[m/s]``，须为正。
        scale_length_high: Dryden 高空尺度长度 ``[m]``，须为正。
    """

    runway_altitude: float = 0.0  # NED reference runway altitude [m].
    wind_speed: float = Field(default=0.0, ge=0.0)  # Reference steady wind [m/s].
    wind_direction: float = 0.0  # Mean wind direction [rad].
    turbulence_level: float = Field(default=0.0, ge=0.0, le=7.0)
    wind_speed_low: float = Field(
        default=15.0, gt=0.0
    )  # Dryden low-altitude input [m/s].
    scale_length_high: float = Field(default=533.4, gt=0.0)  # High-altitude scale [m].


class F16UncertaintyConfig(BaseModel):
    """运行时无量纲相对扰动共用的上界。

    每个不确定度 ``delta`` 都以 ``1 + delta`` 缩放标称量，编译后的模型把
    输入对称裁剪到 ``relative_limit``。

    Attributes:
        relative_limit: 相对扰动上界，取值范围 0~0.5 且须为正。
    """

    relative_limit: float = Field(default=0.5, gt=0.0, le=0.5)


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

    position_std: list[float] = Field(default_factory=lambda: [0.05, 0.05, 0.10])
    velocity_std: list[float] = Field(default_factory=lambda: [0.02] * 3)
    euler_std: list[float] = Field(default_factory=lambda: [0.002] * 3)
    gyro_std: list[float] = Field(default_factory=lambda: [0.001] * 3)
    specific_force_std: list[float] = Field(default_factory=lambda: [0.02] * 3)
    alpha_std: float = Field(default=float(np.deg2rad(0.125)), ge=0.0)
    beta_std: float = Field(default=float(np.deg2rad(0.125)), ge=0.0)
    tas_std: float = Field(default=0.5, ge=0.0)
    qbar_std: float = Field(default=Pressure.psi_to_pa(0.00028), ge=0.0)
    control_std: list[float] = Field(
        default_factory=lambda: [0.0, *([float(np.deg2rad(0.01))] * 3)]
    )

    @field_validator(
        "position_std",
        "velocity_std",
        "euler_std",
        "gyro_std",
        "specific_force_std",
    )
    @classmethod
    def validate_vector3_std(cls, value: list[float]) -> list[float]:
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
    def validate_control_std(cls, value: list[float]) -> list[float]:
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


class F16Config(BaseModel):
    """按物理子系统分组的顶层配置。

    Attributes:
        constants: 标称刚体与气动参考常数。
        limits: 控制限幅与速率。
        initial: 默认初始条件。
        wind: 风与 Dryden 配置。
        ground: 地面接触配置，默认按 JSBSim F-16A 起落架数据换算。
        uncertainty: 相对不确定度上界。
        sensor_noise: 23 通道传感器噪声尺度。
        atmosphere: 空气数据模型，``"pyf16"``（默认）或 ``"atmos76"``。
    """

    constants: F16PlantConstants = Field(default_factory=F16PlantConstants)
    limits: F16ControlLimits = Field(default_factory=F16ControlLimits)
    initial: F16InitialCondition = Field(default_factory=F16InitialCondition)
    wind: F16WindConfig = Field(default_factory=F16WindConfig)
    ground: GroundContactConfig = Field(
        default_factory=lambda: _build_ground_config(F16PlantConstants())
    )
    uncertainty: F16UncertaintyConfig = Field(default_factory=F16UncertaintyConfig)
    sensor_noise: F16SensorNoiseConfig = Field(default_factory=F16SensorNoiseConfig)
    atmosphere: F16AtmosphereModel = Field(
        default="pyf16",
        description=(
            "Air-data model. 'pyf16' preserves the original F-16 reference "
            "atmosphere; 'atmos76' uses fly_ruler_std.libs.atmosphere.atmos76."
        ),
    )

    @classmethod
    def default(cls, *, enable_ground: bool = False) -> "F16Config":
        """返回默认配置，可选择启用地面接触。

        Args:
            enable_ground: 为 ``True`` 时把 ``ground.enabled`` 置为真。

        Returns:
            新建的 ``F16Config`` 实例。
        """
        cfg = cls()
        cfg.ground.enabled = enable_ground
        return cfg


def _build_ground_config(
    constants: F16PlantConstants,
) -> GroundContactConfig:
    """把公开的 JSBSim F-16A 机轮与支柱数据换算到 FRD/SI。

    Args:
        constants: 植物常数，用于由全机重量反解静支撑载荷。

    Returns:
        含前轮和左右主轮的 ``GroundContactConfig``。
    """

    inch_to_m = Length.ft_to_m(1.0) / 12.0
    source_cg = np.array([-193.0, 0.0, -5.1])
    source_points = np.array(
        [
            [-299.6, 0.0, -72.0],
            [-158.6, -48.0, -71.6],
            [-158.6, 48.0, -71.6],
        ]
    )
    points_body = source_points - source_cg
    points_body[:, 0] *= -1.0
    points_body[:, 2] *= -1.0
    points_body *= inch_to_m
    force_per_length = Force.lbf_to_n(1.0) / Length.ft_to_m(1.0)
    stiffness = np.array([17_250.0, 37_500.0, 37_500.0]) * force_per_length
    damping = np.array([4_250.0, 7_500.0, 7_500.0]) * force_per_length
    weight = constants.mass * 9.80665
    support_matrix = np.vstack([np.ones(3), points_body[:, 0], points_body[:, 1]])
    static_loads = np.linalg.solve(support_matrix, np.array([weight, 0.0, 0.0]))
    names = ("nose", "main_left", "main_right")
    return GroundContactConfig(
        contacts=[
            GroundContactPointConfig(
                name=name,
                point_body=point.tolist(),
                normal_stiffness=float(wheel_stiffness),
                normal_damping=float(wheel_damping),
                rolling_resistance_coefficient=0.02,
                lateral_friction_coefficient=0.5,
                max_normal_force=float(10.0 * static_load),
            )
            for name, point, wheel_stiffness, wheel_damping, static_load in zip(
                names, points_body, stiffness, damping, static_loads, strict=True
            )
        ]
    )
