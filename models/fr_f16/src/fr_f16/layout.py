"""F-16 物理通道与可重定位路径，不缓存 SDK 向量偏移。"""

from dataclasses import dataclass
from types import MappingProxyType
from typing import Final

__all__ = ["F16Paths", "U_INDEX", "U_DIM", "D_DIM", "Y_INDEX", "Y_DIM", "N_DIM"]
U_INDEX: Final = MappingProxyType(
    {"thrust": 0, "elevator": 1, "aileron": 2, "rudder": 3}
)
"""输入控制通道，单位 N、rad、rad、rad。"""
U_DIM: Final = 4
"""物理控制通道数。"""
D_DIM: Final = 4
"""Dryden 激励通道数。"""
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
        "alpha": 15,
        "beta": 16,
        "tas": 17,
        "qbar": 18,
        "thrust": 19,
        "elevator": 20,
        "aileron": 21,
        "rudder": 22,
    }
)
"""23 路物理观测的语义下标；包含实际作动器状态，不包含命令。"""
Y_DIM: Final = 23
"""单个 clean_y/y 的长度。"""
N_DIM: Final = Y_DIM
"""标准化测量噪声通道数。"""


@dataclass(frozen=True)
class _XPaths:
    """x 空间的语义路径。"""

    pos_ned: str
    vel_body: str
    quat: str
    omega_body: str
    actuator_position: str
    lef: str
    lef_feedback: str
    dryden_u: str
    dryden_v: str
    dryden_w: str
    dryden_p: str
    dryden_q: str
    dryden_r: str


@dataclass(frozen=True)
class _UPaths:
    """u 空间的语义路径。"""

    command: str
    disturbance: str
    noise: str


@dataclass(frozen=True)
class _YPaths:
    """y 空间的语义路径。"""

    clean: str
    measurement: str
    moment_aero: str
    control_actual: str


@dataclass(frozen=True)
class _PPaths:
    """p 空间的语义路径。"""

    mass: str
    inertia: str
    coefficient: str
    thrust: str
    wind_speed: str
    wind_direction: str
    turbulence: str
    ground_down: str
    dryden_speed_low: str
    dryden_scale_high: str


@dataclass(frozen=True)
class _EffectsPaths:
    """effects 空间的语义路径。"""

    force_aero: str
    moment_aero: str
    coefficients: str
    mach: str
    qbar_pa: str
    ps_pa: str
    tas: str
    alpha: str
    beta: str
    mass: str
    inertia: str
    thrust_force: str
    wind_uvw: str
    wind_omega: str
    wind_steady: str
    wind_gust: str
    force_gravity: str
    force_total: str
    moment_total: str
    ground_force_body: str
    ground_moment_body: str
    ground_penetrations: str
    ground_normal_forces: str
    ground_longitudinal_forces: str
    ground_lateral_forces: str
    ground_contact_count: str


@dataclass(frozen=True)
class F16Paths:
    """实例路径与独立的父系统 I/O 根。

    Attributes:
        root: 物理实例路径，例如 Root.aircraft。
        io_root: 转接标准 u/d/n/y/clean_y 的父路径，省略则使用 root。
    """

    root: str = "Root"
    io_root: str | None = None

    @property
    def x(self) -> _XPaths:
        """返回 x 空间完整路径。"""
        return _XPaths(
            pos_ned=self.root + ".eom::pos_ned",
            vel_body=self.root + ".eom::vel_body",
            quat=self.root + ".eom::quat",
            omega_body=self.root + ".eom::omega_body",
            actuator_position=self.root + ".actuator::position",
            lef=self.root + ".lef::lef",
            lef_feedback=self.root + ".lef::feedback_state",
            dryden_u=self.root + ".wind.dryden::u_gw",
            dryden_v=self.root + ".wind.dryden::v_gw",
            dryden_w=self.root + ".wind.dryden::w_gw",
            dryden_p=self.root + ".wind.dryden::p_gw",
            dryden_q=self.root + ".wind.dryden::q_gw",
            dryden_r=self.root + ".wind.dryden::r_gw",
        )

    @property
    def u(self) -> _UPaths:
        """返回 u 空间完整路径。"""
        return _UPaths(
            command=(self.root if self.io_root is None else self.io_root) + "::u",
            disturbance=(self.root if self.io_root is None else self.io_root) + "::d",
            noise=(self.root if self.io_root is None else self.io_root) + "::n",
        )

    @property
    def y(self) -> _YPaths:
        """返回 y 空间完整路径。"""
        return _YPaths(
            clean=(self.root if self.io_root is None else self.io_root) + "::clean_y",
            measurement=(self.root if self.io_root is None else self.io_root) + "::y",
            moment_aero=(self.root if self.io_root is None else self.io_root)
            + "::moment_aero",
            control_actual=(self.root if self.io_root is None else self.io_root)
            + "::control_actual",
        )

    @property
    def p(self) -> _PPaths:
        """返回 p 空间完整路径。"""
        return _PPaths(
            mass=self.root + ".mass::mass_unc",
            inertia=self.root + ".mass::inertia_unc",
            coefficient=self.root + ".aero::coefficient_unc",
            thrust=self.root + ".propulsion::thrust_unc",
            wind_speed=self.root + ".wind.params::wind_speed",
            wind_direction=self.root + ".wind.params::wind_direction",
            turbulence=self.root + ".wind.params::turbulence_level",
            ground_down=self.root + ".ground.params::ground_down",
            dryden_speed_low=self.root + ".wind.dryden::wind_speed_low",
            dryden_scale_high=self.root + ".wind.dryden::scale_length_high",
        )

    @property
    def effects(self) -> _EffectsPaths:
        """返回 effects 空间完整路径。"""
        return _EffectsPaths(
            force_aero=self.root + ".aero::force_body",
            moment_aero=self.root + ".aero::moment_body",
            coefficients=self.root + ".aero::coefficients",
            mach=self.root + ".aero::mach",
            qbar_pa=self.root + ".aero::qbar_pa",
            ps_pa=self.root + ".aero::ps_pa",
            tas=self.root + ".aero::tas",
            alpha=self.root + ".aero::alpha",
            beta=self.root + ".aero::beta",
            mass=self.root + ".mass::mass",
            inertia=self.root + ".mass::inertia",
            thrust_force=self.root + ".propulsion::force_body",
            wind_uvw=self.root + ".wind::uvw",
            wind_omega=self.root + ".wind::omega",
            wind_steady=self.root + ".wind::steady",
            wind_gust=self.root + ".wind::gust",
            force_gravity=self.root + "::force_gravity",
            force_total=self.root + "::force_total",
            moment_total=self.root + "::moment_total",
            ground_force_body=self.root + "::ground_force_body",
            ground_moment_body=self.root + "::ground_moment_body",
            ground_penetrations=self.root + "::ground_penetrations",
            ground_normal_forces=self.root + "::ground_normal_forces",
            ground_longitudinal_forces=self.root + "::ground_longitudinal_forces",
            ground_lateral_forces=self.root + "::ground_lateral_forces",
            ground_contact_count=self.root + "::ground_contact_count",
        )
