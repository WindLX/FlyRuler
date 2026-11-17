"""物理观测顺序与可重定位的完整路径，不缓存 SDK 切片。"""

from dataclasses import dataclass

__all__ = ["AircraftPaths"]


@dataclass(frozen=True)
class AircraftPaths:
    """模型实例 root 与父级公开 io_root 可独立指定。"""

    root: str = "Root"
    io_root: str | None = None

    @property
    def position(self) -> str:
        """NED 位置，m，形状 (3,)。"""
        return self.root + ".eom::pos_ned"

    @property
    def velocity(self) -> str:
        """FRD 速度，m/s，形状 (3,)。"""
        return self.root + ".eom::vel_body"

    @property
    def quaternion(self) -> str:
        """BODY→NED scalar-first 姿态，形状 (4,)。"""
        return self.root + ".eom::quat"

    @property
    def angular_rate(self) -> str:
        """FRD 角速率，rad/s，形状 (3,)。"""
        return self.root + ".eom::omega_body"

    @property
    def thrust_fraction(self) -> str:
        """推进滞后状态，归一化，形状 (1,)。"""
        return self.root + ".propulsion::thrust_fraction"

    @property
    def mass(self) -> str:
        """刚体与重力共享质量参数，kg，形状 (1,)。"""
        return self.root + ".mass::mass_kg"

    @property
    def command(self) -> str:
        """公开归一化油门，形状 (1,)。"""
        return (self.root if self.io_root is None else self.io_root) + "::throttle"

    @property
    def measurement(self) -> str:
        """y 的13通道：NED位置3/NED速度3/四元数4/FRD角速率3。"""
        return (self.root if self.io_root is None else self.io_root) + "::y"
