"""Leading-edge flap dynamics with SI inputs and radian state."""

from __future__ import annotations

import fly_ruler_core as fr

from fr_f16.model import DEG_TO_RAD, RAD_TO_DEG, pyf16_atmos_si


@fr.block
def LeadingEdgeFlap() -> None:
    """pyf16 leading-edge-flap actuator and feedback dynamics."""

    altitude = fr.input("altitude", (1,), unit="m")
    velocity = fr.input("velocity", (1,), unit="m/s")
    alpha = fr.input("alpha", (1,), unit="rad")

    lef = fr.state("lef", (1,), unit="rad")
    feedback_state = fr.state("feedback_state", (1,), unit="deg")

    alpha_deg = alpha[0] * RAD_TO_DEG
    atmosphere = pyf16_atmos_si(altitude[0], velocity[0])
    feedback = feedback_state[0] + 2.0 * alpha_deg
    feedback_state_dot = (alpha_deg - feedback) * 7.25
    command_deg = 1.45 + 1.38 * feedback - 9.05 * atmosphere.qbar_pa / atmosphere.ps_pa
    command_deg = fr.math.clip(command_deg, 0.0, 25.0)
    command_rad = command_deg * DEG_TO_RAD
    lef_dot = fr.math.clip(
        (command_rad - lef[0]) / 0.136, -25.0 * DEG_TO_RAD, 25.0 * DEG_TO_RAD
    )

    fr.output("lef_out", lef, dim=(1,), unit="rad")
    fr.output("lef_deg", fr.math.vector([lef[0] * RAD_TO_DEG]), dim=(1,), unit="deg")
    fr.output("lef_command", fr.math.vector([command_rad]), dim=(1,), unit="rad")
    fr.dynamics(
        {
            lef: fr.math.vector([lef_dot]),
            feedback_state: fr.math.vector([feedback_state_dot]),
        }
    )
