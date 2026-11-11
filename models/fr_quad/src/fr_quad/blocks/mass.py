"""可在运行时调整的质量特性，用于鲁棒性与蒙特卡洛研究。"""

from fly_ruler_core import api as fr

from fr_quad.config import QuadRotorConfig


@fr.block(config=QuadRotorConfig)
def MassProperties(cfg: QuadRotorConfig) -> None:
    """按相对扰动缩放标称质量与惯量，并给出解析逆张量。

    六个惯量扰动对应 FRD 对称张量的独立分量；镜像的非对角项共享同一个扰动，
    从而保持对称性。该块假定配置的不确定度上界足够小，使缩放后的张量仍正定。

    Args:
        cfg: 四旋翼配置，提供标称质量、标称惯量与不确定度上界。

    Note:
        运行时参数：`mass_unc` 为 `(1,)` 无量纲相对质量扰动，`inertia_unc` 为
        `(6,)` 相对惯量扰动 `[xx, yy, zz, xy, xz, yz]`，两者都裁剪到
        `±relative_limit`（默认 0.5）。

        输出端口：`mass` 为 `(1,)` 不确定质量（kg）；`inertia` 为 `(3, 3)`
        不确定对称惯量矩阵（kg*m^2）；`inertia_inv` 为 `(3, 3)` 逆惯量矩阵
        （1/(kg*m^2)）。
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
