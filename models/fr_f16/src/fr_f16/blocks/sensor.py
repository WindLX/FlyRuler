"""Deterministic 23-channel F-16 observation model."""

import fly_ruler_core as fr

from fr_f16.config import F16SensorNoiseConfig

SENSOR_DIM = 23


@fr.block
def F16Sensor(cfg: F16SensorNoiseConfig) -> None:
    """Assemble truth and add externally supplied standardized noise.

    Layout is position, NED velocity, Euler, gyro, specific force, alpha, beta,
    TAS, qbar and actual controls. Sampling, random seeds, bias and correlation
    remain caller responsibilities rather than hidden model state.
    """

    position = fr.input("position", (3,), unit="m")
    velocity = fr.input("velocity", (3,), unit="m/s")
    euler = fr.input("euler", (3,), unit="rad")
    gyro = fr.input("gyro", (3,), unit="rad/s")
    specific_force = fr.input("specific_force", (3,), unit="m/s^2")
    alpha = fr.input("alpha", (1,), unit="rad")
    beta = fr.input("beta", (1,), unit="rad")
    tas = fr.input("tas", (1,), unit="m/s")
    qbar = fr.input("qbar", (1,), unit="Pa")
    control = fr.input(
        "control",
        (4,),
        description="Actual [thrust_N, elevator_rad, aileron_rad, rudder_rad]",
    )
    noise = fr.input(
        "noise",
        (SENSOR_DIM,),
        description="Standardized noise in the fixed 23-channel layout",
    )

    clean = fr.math.concatenate(
        [
            position,
            velocity,
            euler,
            gyro,
            specific_force,
            alpha,
            beta,
            tas,
            qbar,
            control,
        ]
    )
    measurement = clean + noise * fr.math.vector(cfg.flat_std())
    fr.output(
        "clean_y", clean, dim=(SENSOR_DIM,), description="Clean F-16 sensor vector"
    )
    fr.output(
        "measurement",
        measurement,
        dim=(SENSOR_DIM,),
        description="Noisy F-16 sensor vector",
    )
