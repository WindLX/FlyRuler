"""Frame conversion for externally supplied atmospheric wind."""

import fly_ruler_core as fr


@fr.block
def ExternalWind() -> None:
    """Convert NED wind velocity to FRD with the body-to-NED DCM transpose.

    ``wind_ned`` is the velocity of the air mass relative to the NED frame.
    The system later computes air-relative vehicle velocity as
    ``vel_body - wind_body``.
    """

    wind_ned = fr.input(
        "wind_ned", (3,), unit="m/s", description="Wind velocity in NED"
    )
    dcm = fr.input("dcm", (3, 3), description="Body-to-NED direction cosine matrix")
    fr.output(
        "wind_body",
        dcm.T @ wind_ned,
        dim=(3,),
        unit="m/s",
        description="Wind velocity in FRD body axes",
    )
