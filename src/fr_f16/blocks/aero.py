"""F-16 HIFI aerodynamic load block."""

from __future__ import annotations

import fly_ruler_core as fr

from fr_f16.config import F16Config
from fr_f16.model import aero_loads


@fr.block
def F16Aero(cfg: F16Config) -> None:
    """Compute F-16 HIFI aerodynamic force and moment in SI units."""

    vel_body = fr.input("vel_body", (3,), unit="m/s")
    omega_body = fr.input("omega_body", (3,), unit="rad/s")
    altitude = fr.input("altitude", (1,), unit="m")
    control = fr.input(
        "control", (4,), description="[thrust_N, ele_rad, ail_rad, rud_rad]"
    )
    d_lef = fr.input("d_lef", (1,), unit="rad")

    loads = aero_loads(cfg, vel_body, omega_body, altitude[0], control, d_lef[0])

    fr.output("force_body", loads.force_body, dim=(3,), unit="N")
    fr.output("moment_body", loads.moment_body, dim=(3,), unit="N*m")
    fr.output("coefficients", loads.coefficients, dim=(6,))
    fr.output("mach", fr.math.vector([loads.mach]), dim=(1,))
    fr.output("qbar_pa", fr.math.vector([loads.qbar_pa]), dim=(1,), unit="Pa")
    fr.output("ps_pa", fr.math.vector([loads.ps_pa]), dim=(1,), unit="Pa")
    fr.output("tas", fr.math.vector([loads.tas]), dim=(1,), unit="m/s")
    fr.output("alpha", fr.math.vector([loads.alpha]), dim=(1,), unit="rad")
    fr.output("beta", fr.math.vector([loads.beta]), dim=(1,), unit="rad")
    fr.output(
        "alpha_deg",
        fr.math.vector([fr.math.degrees(loads.alpha)]),
        dim=(1,),
        unit="deg",
    )
    fr.output(
        "beta_deg", fr.math.vector([fr.math.degrees(loads.beta)]), dim=(1,), unit="deg"
    )
