"""Simplified F-16 axial propulsion load with runtime uncertainty."""

import fly_ruler_core as fr

from fr_f16.config import F16UncertaintyConfig


@fr.block
def F16Propulsion(cfg: F16UncertaintyConfig) -> None:
    """Convert actuator thrust into an FRD +X force.

    The pyf16 plant exposes thrust directly rather than modeling spool dynamics.
    ``thrust_unc`` therefore represents a bounded relative delivered-thrust
    error downstream of the actuator state.
    """

    thrust = fr.input("thrust", (1,), unit="N", description="Actuator thrust state")
    thrust_unc = fr.math.clip(
        fr.param(
            "thrust_unc",
            (1,),
            default=[0.0],
            description="Relative delivered-thrust uncertainty",
        ),
        -cfg.relative_limit,
        cfg.relative_limit,
    )
    fr.output(
        "force_body",
        fr.math.vector([thrust[0] * (1.0 + thrust_unc[0]), 0.0, 0.0]),
        dim=(3,),
        unit="N",
        description="Propulsion force in FRD body axes",
    )
