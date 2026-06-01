"""NumPy atmosphere utilities for offline calculations."""

from __future__ import annotations

import numpy as np


def atmos76(altitude):
    altitude = np.asarray(altitude, dtype=float)
    r = 287.05287
    gamma = 1.4
    re = 6356766.0
    t0 = 288.15
    p0 = 101325.0
    rho0 = 1.225
    lapse = -0.0065
    h = (re * altitude) / (re + altitude)
    h_clamped = np.clip(h, 0.0, 11000.0)
    temp = t0 + lapse * h_clamped
    theta = temp / t0
    exponent = -9.80665 / (r * lapse)
    delta = theta**exponent
    sigma = delta / theta
    return {
        "density": rho0 * sigma,
        "pressure": p0 * delta,
        "temperature": temp,
        "speed_of_sound": np.sqrt(gamma * r * temp),
        "pressure_ratio": delta,
        "density_ratio": sigma,
        "sqrt_density_ratio": np.sqrt(sigma),
        "temp_ratio": theta,
    }
