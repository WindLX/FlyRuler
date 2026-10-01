"""FlyRuler eVTOL 模型的配置定义。

本模块只声明机体常量、控制限幅与初始条件，供执行机构与刚体方程装配使用；
推进与气动力尚未接入，旋翼控制分配也还没有实现。公开量统一采用 SI 单位：
位置 m、速度 m/s、姿态为 scalar-first 四元数、力 N、力矩 N·m。
"""

from __future__ import annotations

import numpy as np
from fly_ruler_std.libs.units import Angle, Length
from pydantic import BaseModel, Field


class eVTOLPlantConstants(BaseModel):
    """eVTOL 的质量、几何、惯量与推进常量，全部采用 SI 单位。

    Attributes:
        mass: 整机质量，单位 kg，默认 20.97。
        b: 机翼展长，单位 m，默认 2.930。
        s: 机翼参考面积，单位 m²，默认 0.97402。
        c: 平均气动弦长，单位 m，默认 0.341。
        inertia: 3×3 惯量张量，单位 kg·m²，对角项为 4.1/6.2/8.7；惯量积取
            `Ixz = 0.1`，矩阵非对角元按航空惯例写成 `-Ixz = -0.1`，与
            `fr_f16`、`fr_gtm` 的写法一致。
        inertia_inv: 3×3 惯量逆矩阵，单位 1/(kg·m²)；默认空列表，由
            `model_post_init` 对 `inertia` 求逆后填入。
        Cp: 模型系数，无量纲，默认 2。
        alpha0: 迎角常量，单位 rad，默认 15°。
        M: 模型系数，无量纲，默认 30。
        tau_eng: 发动机一阶滞后时间常数，单位 s，默认 1/6。
        D: 5 个旋翼的直径，单位 m，默认依次为 24/24/24/24/20 in 的换算值。
        Tmax: 5 个旋翼的最大推力，单位 N，默认依次为
            9.466/9.466/9.466/9.466/11.501 kgf 的换算值。
        Tmin: 5 个旋翼的最小推力，单位 N，默认全为 0。
        CT: 5 个旋翼的推力系数，无量纲，默认全为 0.9。
        RPMMax: 最大转速，单位 rpm；默认 None 表示推进数据缺失、暂不可用。

    Note:
        `inertia_inv` 由 `model_post_init` 在构造时自动求逆填充；单独改写
        `inertia` 会使两者不一致。

        `Tmax`/`Tmin` 直接以 N 给出，足以定义推力上下限；`CT` 与 `D` 是尚未接入
        的「转速→推力」路径所需的系数，`RPMMax = None` 表示该路径暂不可用。因此
        该字段组合自洽：直接读取 `Tmax`/`Tmin` 的消费者不依赖 `RPMMax`，只有走
        转速换算的消费者才需要显式设置 `RPMMax`。
    """

    mass: float = 20.97  # kg
    b: float = 2.930  # m
    s: float = 0.97402  # m^2
    c: float = 0.341  # m
    # Ixx = 4.1 kg*m^2, Iyy = 6.2 kg*m^2, Izz = 8.7 kg*m^2, Ixz = 0.1 kg*m^2
    # 矩阵非对角元取 `-Ixz = -0.1`（航空惯例，与 fr_f16、fr_gtm 一致）
    inertia: list[list[float]] = Field(
        default_factory=lambda: [
            [4.1, 0.0, -0.1],
            [0.0, 6.2, 0.0],
            [-0.1, 0.0, 8.7],
        ]
    )
    inertia_inv: list[list[float]] = Field(default_factory=list)
    Cp: float = 2
    alpha0: float = Angle.deg_to_rad(15)
    M: float = 30
    # Engine
    tau_eng: float = 1 / 6
    D: list[float] = Field(
        default_factory=lambda: list(
            map(Length.in_to_m, [24.0, 24.0, 24.0, 24.0, 20.0])
        )
    )
    Tmax: list[float] = Field(
        default_factory=lambda: [
            9.466 * 9.8,
            9.466 * 9.8,
            9.466 * 9.8,
            9.466 * 9.8,
            11.501 * 9.8,
        ]
    )
    Tmin: list[float] = Field(default_factory=lambda: [0.0] * 5)
    CT: list[float] = Field(default_factory=lambda: [0.9] * 5)
    RPMMax: float | None = None

    def model_post_init(self, __context: object) -> None:
        """在字段初始化后填充惯量逆矩阵。

        Note:
            仅当 `inertia_inv` 为空时执行求逆，显式传入的 `inertia_inv` 不会
            被覆盖。
        """
        if not self.inertia_inv:
            self.inertia_inv = np.linalg.inv(np.asarray(self.inertia)).tolist()


class eVTOLControlLimits(BaseModel):
    """四通道控制限幅，顺序为 [thrust_N, ele_rad, ail_rad, rud_rad]。

    Attributes:
        thrust_cmd_limit_top: 推力指令上限，单位 N，默认取 5 台旋翼最大推力之和
            `sum(Tmax)` ≈ 483.8 N，对应推重比约 2.35。
        thrust_cmd_limit_bottom: 推力指令下限，单位 N，默认取 5 台旋翼最小推力之和
            `sum(Tmin)` = 0 N。
        thrust_rate_limit: 推力变化速率上限，单位 N/s，默认取 2 倍整机最大推力
            （≈ 967.6 N/s），即约 0.5 s 走完 0→满推。
        ele_cmd_limit_top: 升降舵偏度上限，单位 rad，默认 25°。
        ele_cmd_limit_bottom: 升降舵偏度下限，单位 rad，默认 -25°。
        ele_rate_limit: 升降舵偏转速率上限，单位 rad/s，默认 60°/s。
        ail_cmd_limit_top: 副翼偏度上限，单位 rad，默认 21.5°。
        ail_cmd_limit_bottom: 副翼偏度下限，单位 rad，默认 -21.5°。
        ail_rate_limit: 副翼偏转速率上限，单位 rad/s，默认 80°/s。
        rud_cmd_limit_top: 方向舵偏度上限，单位 rad，默认 30°。
        rud_cmd_limit_bottom: 方向舵偏度下限，单位 rad，默认 -30°。
        rud_rate_limit: 方向舵偏转速率上限，单位 rad/s，默认 120°/s。
        alpha_limit_top: 迎角上限，单位 rad，默认 45°。
        alpha_limit_bottom: 迎角下限，单位 rad，默认 -20°。
        beta_limit_top: 侧滑角上限，单位 rad，默认 30°。
        beta_limit_bottom: 侧滑角下限，单位 rad，默认 -30°。

    Note:
        推力通道已按 `eVTOLPlantConstants` 的 20.97 kg 机体与 5 台旋翼推力重新
        标定：上限取 `sum(Tmax)`（推重比约 2.35），下限取 `sum(Tmin)`，速率上限
        取 2 倍最大推力每秒。升降舵、副翼与方向舵的角度限幅与 `gains` 仍沿用 F16
        示例初值；本机尚无气动舵面数据，暂不改动。
    """

    # 20.97 kg 级 eVTOL：整机最大推力 = 4 × 9.466 kgf + 11.501 kgf ≈ 483.8 N，
    # 推重比约 2.35；速率上限取 2 倍最大推力每秒，约 0.5 s 走完 0→满推。
    thrust_cmd_limit_top: float = (4.0 * 9.466 + 11.501) * 9.8
    thrust_cmd_limit_bottom: float = 0.0
    thrust_rate_limit: float = 2.0 * (4.0 * 9.466 + 11.501) * 9.8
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
        """四通道控制下限 [thrust_N, ele_rad, ail_rad, rud_rad]。

        Returns:
            长度为 4 的下限列表，单位依次为 N、rad、rad、rad。
        """
        return [
            self.thrust_cmd_limit_bottom,
            self.ele_cmd_limit_bottom,
            self.ail_cmd_limit_bottom,
            self.rud_cmd_limit_bottom,
        ]

    @property
    def upper(self) -> list[float]:
        """四通道控制上限 [thrust_N, ele_rad, ail_rad, rud_rad]。

        Returns:
            长度为 4 的上限列表，单位依次为 N、rad、rad、rad。
        """
        return [
            self.thrust_cmd_limit_top,
            self.ele_cmd_limit_top,
            self.ail_cmd_limit_top,
            self.rud_cmd_limit_top,
        ]

    @property
    def rates(self) -> list[float]:
        """四通道控制速率上限。

        Returns:
            长度为 4 的列表，单位依次为 N/s、rad/s、rad/s、rad/s。
        """
        return [
            self.thrust_rate_limit,
            self.ele_rate_limit,
            self.ail_rate_limit,
            self.rud_rate_limit,
        ]

    @property
    def gains(self) -> list[float]:
        """执行机构四通道增益。

        Returns:
            固定为 [1.0, 20.2, 20.2, 20.2] 的增益列表，沿用 F16 示例初值，
            尚未针对 eVTOL 标定。
        """
        return [1.0, 20.2, 20.2, 20.2]


class eVTOLInitialCondition(BaseModel):
    """默认初始条件，SI 单位，按 20.97 kg 级 eVTOL 地面静止设定。

    Attributes:
        pos_ned: NED 位置，单位 m，默认 [0, 0, 0]，即 NED 原点（地面）。
        vel_body: 机体系速度，单位 m/s，默认全为 0，即静止。
        euler: 欧拉角 [roll, pitch, yaw]，单位 rad，默认全为 0。
        omega_body: 机体系角速度 [p, q, r]，单位 rad/s，默认全为 0。
        control: 初始控制量 [thrust_N, ele_rad, ail_rad, rud_rad]，默认
            [m·g, 0, 0, 0]，即约 205.5 N 的悬停推力。

    Note:
        `control[0]` 取悬停推力 `m * g = 20.97 × 9.8 ≈ 205.5 N`，与
        `eVTOLPlantConstants` 的质量默认值一致；本机不沿用 F16 的 10000 ft、
        500 ft·s⁻¹ 巡航初值。
    """

    pos_ned: list[float] = Field(default_factory=lambda: [0.0, 0.0, 0.0])
    vel_body: list[float] = Field(default_factory=lambda: [0.0, 0.0, 0.0])
    euler: list[float] = Field(default_factory=lambda: [0.0, 0.0, 0.0])
    omega_body: list[float] = Field(default_factory=lambda: [0.0, 0.0, 0.0])
    control: list[float] = Field(default_factory=lambda: [20.97 * 9.8, 0.0, 0.0, 0.0])

    @property
    def quat(self) -> list[float]:
        """由 `euler` 按 ZYX 顺序换算的 scalar-first 四元数。

        Returns:
            长度为 4 的列表 [w, x, y, z]，由 [roll, pitch, yaw] 得到。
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


class eVTOLConfig(BaseModel):
    """eVTOL 顶层配置，汇总常量、限幅与初始条件。

    Attributes:
        constants: 机体与推进常量，默认取 `eVTOLPlantConstants`。
        limits: 四通道控制限幅，默认取 `eVTOLControlLimits`。
        initial: 初始条件，默认取 `eVTOLInitialCondition`。
    """

    constants: eVTOLPlantConstants = Field(default_factory=eVTOLPlantConstants)
    limits: eVTOLControlLimits = Field(default_factory=eVTOLControlLimits)
    initial: eVTOLInitialCondition = Field(default_factory=eVTOLInitialCondition)

    @classmethod
    def default(cls) -> "eVTOLConfig":
        """构造一份各字段均取默认值的配置。

        Returns:
            新的 `eVTOLConfig` 实例。
        """
        return cls()
