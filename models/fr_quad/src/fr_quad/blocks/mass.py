"""Runtime-adjustable mass properties for robustness and Monte Carlo studies."""

import fly_ruler_core as fr

from fr_quad.config import QuadRotorConfig


@fr.block
def MassProperties(cfg: QuadRotorConfig) -> None:
    """Scale nominal mass/inertia and provide an analytic inverse tensor.

    The six inertia perturbations correspond to the independent entries of a
    symmetric FRD tensor.  Mirrored off-diagonal terms share one perturbation so
    symmetry is preserved.  This block assumes the configured uncertainty bound
    is small enough to keep the resulting tensor positive definite.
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
