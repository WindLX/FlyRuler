"""F-16 标称质量、惯量与有界相对扰动。"""

from __future__ import annotations

import fly_ruler_core as fr
import numpy as np
from fly_ruler_std.libs.units import Inertia, Mass
from pydantic import BaseModel, ConfigDict, Field, model_validator

__all__ = ["F16MassConfig", "F16Mass"]


class F16MassConfig(BaseModel):
    """标称质量、FRD 重心惯量与局部相对扰动上界。

    Attributes:
        model_config: 冻结局部结构并拒绝未知字段的 Pydantic 校验策略。
        mass: 标称质量，kg，有限正数。
        inertia: 对称正定惯量张量，kg*m^2，行主序 3×3。
        relative_limit: 质量和六个惯量分量的相对扰动上界，范围 (0, 0.5]。
    """

    model_config = ConfigDict(frozen=True, extra="forbid", allow_inf_nan=False)
    mass: float = Field(default=Mass.slug_to_kg(636.94), gt=0.0)
    inertia: tuple[
        tuple[float, float, float],
        tuple[float, float, float],
        tuple[float, float, float],
    ] = (
        (Inertia.slug_ft2_to_kg_m2(9496.0), 0.0, -Inertia.slug_ft2_to_kg_m2(982.0)),
        (0.0, Inertia.slug_ft2_to_kg_m2(55814.0), 0.0),
        (
            -Inertia.slug_ft2_to_kg_m2(982.0),
            0.0,
            Inertia.slug_ft2_to_kg_m2(63100.0),
        ),
    )
    relative_limit: float = Field(default=0.5, gt=0.0, le=0.5)

    @model_validator(mode="after")
    def validate_inertia(self) -> F16MassConfig:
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


@fr.block(config=F16MassConfig)
def F16Mass(cfg: F16MassConfig) -> None:
    """对质量和对称惯量施加有界相对不确定度。

    ``inertia_unc`` 顺序为 ``[xx, yy, zz, xy, xz, yz]``；镜像分量共享同一
    扰动，因此 FRD 惯量张量保持对称。假定配置上界使张量保持正定。

    Args:
        cfg: F-16 配置，提供标称惯量与相对不确定度上界。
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

    nominal = cfg.inertia
    ixx = nominal[0][0] * (1.0 + inertia_unc[0])
    iyy = nominal[1][1] * (1.0 + inertia_unc[1])
    izz = nominal[2][2] * (1.0 + inertia_unc[2])
    ixy = nominal[0][1] * (1.0 + inertia_unc[3])
    ixz = nominal[0][2] * (1.0 + inertia_unc[4])
    iyz = nominal[1][2] * (1.0 + inertia_unc[5])
    inertia = fr.math.matrix([[ixx, ixy, ixz], [ixy, iyy, iyz], [ixz, iyz, izz]])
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
                [iyy * izz - iyz**2, ixz * iyz - ixy * izz, ixy * iyz - ixz * iyy],
                [ixz * iyz - ixy * izz, ixx * izz - ixz**2, ixy * ixz - ixx * iyz],
                [ixy * iyz - ixz * iyy, ixy * ixz - ixx * iyz, ixx * iyy - ixy**2],
            ]
        )
        / determinant
    )
    mass = fr.math.vector([cfg.mass * (1.0 + mass_unc[0])])

    fr.output("mass", mass, dim=(1,), unit="kg", description="Uncertain aircraft mass")
    fr.output(
        "inertia",
        inertia,
        dim=(3, 3),
        unit="kg*m^2",
        description="Uncertain symmetric FRD inertia",
    )
    fr.output(
        "inertia_inv",
        inertia_inv,
        dim=(3, 3),
        unit="1/(kg*m^2)",
        description="Inverse uncertain inertia",
    )

    fr.effect("mass", mass, unit="kg", description="实际质量")
    fr.effect("inertia", inertia, unit="kg*m^2", description="实际惯量")
