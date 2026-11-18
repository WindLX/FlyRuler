"""四旋翼通道语义与可重定位路径，不缓存 SDK 向量偏移。"""

from dataclasses import dataclass
from types import MappingProxyType
from typing import Final

__all__ = ["QuadPaths", "ROTOR_ORDER", "U_DIM", "WIND_DIM", "Y_DIM", "Y_INDEX", "N_DIM"]

ROTOR_ORDER: Final = ("FR", "RL", "FL", "RR")
"""四元素旋翼数组顺序：右前、左后、左前、右后。"""
U_DIM: Final = len(ROTOR_ORDER)
"""归一化电机指令通道数。"""
WIND_DIM: Final = 3
"""NED 外部风通道数。"""
Y_INDEX: Final = MappingProxyType(
    {
        "north": 0,
        "east": 1,
        "down": 2,
        "velocity_north": 3,
        "velocity_east": 4,
        "velocity_down": 5,
        "roll": 6,
        "pitch": 7,
        "yaw": 8,
        "p": 9,
        "q": 10,
        "r": 11,
        "specific_force_x": 12,
        "specific_force_y": 13,
        "specific_force_z": 14,
        "rpm_fr": 15,
        "rpm_rl": 16,
        "rpm_fl": 17,
        "rpm_rr": 18,
    }
)
"""固定物理通道：m、m/s、rad、rad/s、m/s²、rpm；y 与 clean_y 顺序相同。"""
Y_DIM: Final = len(Y_INDEX)
"""单个物理观测向量长度；不包含命令。"""
N_DIM: Final = Y_DIM
"""标准化传感器噪声通道数，与物理观测逐项对应。"""


@dataclass(frozen=True)
class _StatePaths:
    """刚体与电机连续状态路径。"""

    pos_ned: str
    vel_body: str
    quat: str
    omega_body: str
    motor_rpms: str


@dataclass(frozen=True)
class _InputPaths:
    """外部命令、风与噪声路径。"""

    command: str
    wind: str
    noise: str


@dataclass(frozen=True)
class _OutputPaths:
    """物理测量与无噪声观测路径。"""

    measurement: str
    clean: str


@dataclass(frozen=True)
class _ParameterPaths:
    """运行时参数路径。"""

    mass: str
    inertia: str
    thrust: str
    drag: str
    torque: str
    gravity: str
    ground_down: str


@dataclass(frozen=True)
class _EffectPaths:
    """独立诊断路径，子组件拥有的量不在根重复声明。"""

    mass: str
    inertia: str
    wind_body: str
    air_velocity_body: str
    aero_force: str
    aero_moment: str
    ground_force_body: str
    ground_moment_body: str
    ground_penetrations: str
    ground_normal_forces: str
    ground_longitudinal_forces: str
    ground_lateral_forces: str
    ground_contact_count: str


@dataclass(frozen=True)
class QuadPaths:
    """四旋翼实例和公开 I/O 的路径目录。

    Attributes:
        root: 物理实例路径，默认 Root；嵌套时例如 Root.aircraft。
        io_root: 父系统转接公开输入输出时的路径，省略则与 root 相同。

    Note:
        路径不随模型显示名称推测；状态大小与切空间大小由 SDK 布局读取。
        当前没有离散状态，使用 model.xd.build() 保留父系统默认值。
    """

    root: str = "Root"
    io_root: str | None = None

    @property
    def x(self) -> _StatePaths:
        """返回连续状态的完整路径。"""
        return _StatePaths(
            self.root + ".rb::pos_ned",
            self.root + ".rb::vel_body",
            self.root + ".rb::quat",
            self.root + ".rb::omega_body",
            self.root + ".rotor::motor_rpms",
        )

    @property
    def u(self) -> _InputPaths:
        """返回命令、风与噪声的完整路径。"""
        root = self.root if self.io_root is None else self.io_root
        return _InputPaths(
            root + "::motor_cmds", root + "::wind_ned", root + "::sensor_noise"
        )

    @property
    def y(self) -> _OutputPaths:
        """返回物理观测的完整路径。"""
        root = self.root if self.io_root is None else self.io_root
        return _OutputPaths(root + "::y", root + "::clean_y")

    @property
    def p(self) -> _ParameterPaths:
        """返回质量、载荷、重力与地面运行时参数路径。"""
        return _ParameterPaths(
            self.root + ".mass::mass_unc",
            self.root + ".mass::inertia_unc",
            self.root + ".aero::thrust_unc",
            self.root + ".aero::drag_unc",
            self.root + ".aero::torque_unc",
            self.root + ".gravity::g0",
            self.root + ".ground.params::ground_down",
        )

    @property
    def effects(self) -> _EffectPaths:
        """返回各所有者声明的诊断路径。"""
        return _EffectPaths(
            self.root + "::mass",
            self.root + "::inertia",
            self.root + "::wind_body",
            self.root + "::air_velocity_body",
            self.root + ".aero::force_body",
            self.root + ".aero::moment_body",
            self.root + "::ground_force_body",
            self.root + "::ground_moment_body",
            self.root + "::ground_penetrations",
            self.root + "::ground_normal_forces",
            self.root + "::ground_longitudinal_forces",
            self.root + "::ground_lateral_forces",
            self.root + "::ground_contact_count",
        )
