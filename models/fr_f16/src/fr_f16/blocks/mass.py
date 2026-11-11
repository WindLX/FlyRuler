"""FRD 机体系下可运行时调整的 F-16 质量特性。"""

from fly_ruler_core import api as fr

from fr_f16.config import F16Config


@fr.block(config=F16Config)
def F16Mass(cfg: F16Config) -> None:
    """对质量和对称惯量施加有界相对不确定度。

    ``inertia_unc`` 顺序为 ``[xx, yy, zz, xy, xz, yz]``；镜像分量共享同一
    扰动，因此 FRD 惯量张量保持对称。假定配置上界使张量保持正定。

    Args:
        cfg: F-16 配置，提供标称惯量与相对不确定度上界。
    """

    limit = cfg.uncertainty.relative_limit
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

    nominal = cfg.constants.inertia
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
    mass = fr.math.vector([cfg.constants.mass * (1.0 + mass_unc[0])])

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
