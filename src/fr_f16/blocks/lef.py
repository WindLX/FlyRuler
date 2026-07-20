"""Leading-edge flap dynamics with SI inputs and radian state."""

from __future__ import annotations

import fly_ruler_core as fr
from fly_ruler_std.libs.units import Angle

from fr_f16.config import F16Config
from fr_f16.model import AtmosResult, atmos76_si, pyf16_atmos_si


def _atmosphere(
    cfg: F16Config, altitude_m: fr.Signal, tas_mps: fr.Signal
) -> AtmosResult:
    if cfg.atmosphere == "pyf16":
        return pyf16_atmos_si(altitude_m, tas_mps)
    if cfg.atmosphere == "atmos76":
        return atmos76_si(altitude_m, tas_mps)
    raise ValueError(f"unsupported F-16 atmosphere model: {cfg.atmosphere}")


@fr.block
def LeadingEdgeFlap(cfg: F16Config) -> None:
    """Preserve the pyf16 leading-edge-flap feedback and actuator dynamics.

    Public air-data inputs are SI/radian, but the empirical feedback law uses
    degrees and the original qbar/static-pressure ratio. The stored LEF state
    remains radians; ``feedback_state`` remains degrees to avoid changing the
    source law's numerical state definition.
    """

    altitude = fr.input("altitude", (1,), unit="m")
    velocity = fr.input("velocity", (1,), unit="m/s")
    alpha = fr.input("alpha", (1,), unit="rad")

    lef = fr.state("lef", (1,), unit="rad")
    feedback_state = fr.state("feedback_state", (1,), unit="deg")

    # The reference feedback combines a filtered alpha term with the current
    # alpha before forming the scheduled flap command.
    alpha_deg = alpha[0] * Angle.RAD_TO_DEG
    atmosphere = _atmosphere(cfg, altitude[0], velocity[0])
    feedback = feedback_state[0] + 2.0 * alpha_deg
    feedback_state_dot = (alpha_deg - feedback) * 7.25
    command_deg = 1.45 + 1.38 * feedback - 9.05 * atmosphere.qbar_pa / atmosphere.ps_pa
    command_deg = fr.math.clip(command_deg, 0.0, 25.0)
    command_rad = command_deg * Angle.DEG_TO_RAD
    # First-order 0.136 s actuator with the pyf16 25 deg/s rate limit.
    lef_dot = fr.math.clip(
        (command_rad - lef[0]) / 0.136,
        -25.0 * Angle.DEG_TO_RAD,
        25.0 * Angle.DEG_TO_RAD,
    )

    fr.output("lef_out", lef, dim=(1,), unit="rad")
    fr.output(
        "lef_deg", fr.math.vector([lef[0] * Angle.RAD_TO_DEG]), dim=(1,), unit="deg"
    )
    fr.output("lef_command", fr.math.vector([command_rad]), dim=(1,), unit="rad")
    fr.dynamics(
        {
            lef: fr.math.vector([lef_dot]),
            feedback_state: fr.math.vector([feedback_state_dot]),
        }
    )
