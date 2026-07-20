"""Deterministic 19-channel observation vector with externally driven noise."""

import fly_ruler_core as fr

from fr_quad.config import SensorNoiseConfig

SENSOR_DIM = 19
POSITION_SLICE = slice(0, 3)
VELOCITY_SLICE = slice(3, 6)
EULER_SLICE = slice(6, 9)
GYRO_SLICE = slice(9, 12)
SPECIFIC_FORCE_SLICE = slice(12, 15)
RPM_SLICE = slice(15, 19)


@fr.block
def QuadSensor(cfg: SensorNoiseConfig) -> None:
    """Return clean truth and truth plus scaled standardized noise.

    The input ``noise`` should contain zero-mean unit-variance samples when a
    Gaussian interpretation is desired.  Supplying zeros makes the observation
    deterministic.  Sampling rate, correlation, bias and random seed all remain
    responsibilities of the caller rather than hidden state in this block.
    """

    position = fr.input("position", (3,), unit="m")
    velocity = fr.input("velocity", (3,), unit="m/s")
    euler = fr.input("euler", (3,), unit="rad")
    gyro = fr.input("gyro", (3,), unit="rad/s")
    specific_force = fr.input("specific_force", (3,), unit="m/s^2")
    rpm = fr.input("rpm", (4,), unit="rpm")
    noise = fr.input(
        "noise",
        (SENSOR_DIM,),
        description="Standardized sensor noise in the documented 19-channel layout",
    )

    # Public layout: NED position, NED velocity, FRD Euler/gyro/specific force,
    # then the four rotor speeds in the model's fixed motor order.
    clean = fr.math.concatenate([position, velocity, euler, gyro, specific_force, rpm])
    measurement = clean + noise * fr.math.vector(cfg.flat_std())
    fr.output("clean_y", clean, dim=(SENSOR_DIM,), description="Clean sensor vector")
    fr.output(
        "measurement",
        measurement,
        dim=(SENSOR_DIM,),
        description="Noisy sensor vector",
    )
