"""可在运行时调整的质量特性，用于鲁棒性与蒙特卡洛研究。"""

from __future__ import annotations

import fly_ruler_core as fr
import numpy as np
from pydantic import BaseModel, ConfigDict, Field, model_validator

__all__ = ["MassConfig", "MassProperties"]


class MassConfig(BaseModel):
    """标称质量、FRD 重心惯量与局部相对扰动上界。

    Attributes:
        model_config: 冻结局部结构并拒绝未知字段的 Pydantic 校验策略。
        mass: 标称质量，kg，有限正数。
        inertia: 对称正定惯量张量，kg*m^2，行主序 3×3。
        relative_limit: 质量和六个惯量分量的相对扰动上界，范围 (0, 0.5]。
    """

    model_config = ConfigDict(frozen=True, extra="forbid", allow_inf_nan=False)
    mass: float = Field(default=1.612868879, gt=0.0)
    inertia: tuple[
        tuple[float, float, float],
        tuple[float, float, float],
        tuple[float, float, float],
    ] = (
        (0.00937366, -0.00011772, 0.00007083),
        (-0.00011772, 0.01175506, -0.00011032),
        (0.00007083, -0.00011032, 0.01753355),
    )
    relative_limit: float = Field(default=0.5, gt=0.0, le=0.5)

    @model_validator(mode="after")
    def validate_inertia(self) -> MassConfig:
        """拒绝非对称或非正定惯量。

        Returns:
            通过局部物理校验的配置。

        Raises:
            ValueError: 惯量非有限、非对称或非正定。
        """
        inertia = np.asarray(self.inertia)
        if not np.all(np.isfinite(inertia)):
            raise ValueError("inertia must contain finite values")
        if not np.allclose(inertia, inertia.T):
            raise ValueError("inertia must be symmetric")
        if np.min(np.linalg.eigvalsh(inertia)) <= 0.0:
            raise ValueError("inertia must be positive definite")
        return self


@fr.block(config=MassConfig)
def MassProperties(cfg: MassConfig) -> None:
    """按相对扰动缩放标称质量与惯量，并给出解析逆张量。

    六个惯量扰动对应 FRD 对称张量的独立分量；镜像的非对角项共享同一个扰动，
    从而保持对称性。该块假定配置的不确定度上界足够小，使缩放后的张量仍正定。

    Args:
        cfg: 局部质量配置，提供标称质量、惯量与扰动上界。

    Note:
        运行时参数：`mass_unc` 为 `(1,)` 无量纲相对质量扰动，`inertia_unc` 为
        `(6,)` 相对惯量扰动 `[xx, yy, zz, xy, xz, yz]`，两者都裁剪到
        `±relative_limit`（默认 0.5）。

        输出端口：`mass` 为 `(1,)` 不确定质量（kg）；`inertia` 为 `(3, 3)`
        不确定对称惯量矩阵（kg*m^2）；`inertia_inv` 为 `(3, 3)` 逆惯量矩阵
        （1/(kg*m^2)）。
    """

    limit = cfg.relative_limit
    mass_unc = fr.math.clip(
        fr.param(
            "mass_unc", (1,), default=[0.0], description="Relative mass uncertainty"
        ),
        -limit,
        limit,
    )
    inertia_unc = fr.math.clip(
        fr.param(
            "inertia_unc",
            (6,),
            default=[0.0] * 6,
            description="Relative inertia uncertainty [xx, yy, zz, xy, xz, yz]",
        ),
        -limit,
        limit,
    )

    # Apply element-wise relative perturbations while preserving symmetry.
    nominal = cfg.inertia
    ixx = nominal[0][0] * (1.0 + inertia_unc[0])
    iyy = nominal[1][1] * (1.0 + inertia_unc[1])
    izz = nominal[2][2] * (1.0 + inertia_unc[2])
    ixy = nominal[0][1] * (1.0 + inertia_unc[3])
    ixz = nominal[0][2] * (1.0 + inertia_unc[4])
    iyz = nominal[1][2] * (1.0 + inertia_unc[5])
    inertia = fr.math.matrix([[ixx, ixy, ixz], [ixy, iyy, iyz], [ixz, iyz, izz]])
    # Closed-form inverse keeps the expression portable across NumPy, JAX,
    # CasADi and native code generation backends.
    determinant = (
        ixx * iyy * izz
        + 2.0 * ixy * ixz * iyz
        - ixx * iyz**2
        - iyy * ixz**2
        - izz * ixy**2
    )
    inertia_inv = (
        fr.math.matrix(
            [
                [
                    iyy * izz - iyz**2,
                    ixz * iyz - ixy * izz,
                    ixy * iyz - ixz * iyy,
                ],
                [
                    ixz * iyz - ixy * izz,
                    ixx * izz - ixz**2,
                    ixy * ixz - ixx * iyz,
                ],
                [
                    ixy * iyz - ixz * iyy,
                    ixy * ixz - ixx * iyz,
                    ixx * iyy - ixy**2,
                ],
            ]
        )
        / determinant
    )
    mass = fr.math.vector([cfg.mass * (1.0 + mass_unc[0])])

    fr.output("mass", mass, dim=(1,), unit="kg", description="Uncertain mass")
    fr.output(
        "inertia",
        inertia,
        dim=(3, 3),
        unit="kg*m^2",
        description="Uncertain symmetric inertia matrix",
    )
    fr.output(
        "inertia_inv",
        inertia_inv,
        dim=(3, 3),
        unit="1/(kg*m^2)",
        description="Inverse uncertain inertia matrix",
    )
