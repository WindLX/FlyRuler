"""
标准大气模型 (US Standard Atmosphere 1976)。

所有方法返回 ``fr.Signal`` 表达式，可在 ``@fr.block`` 中直接使用。
"""

import fly_ruler_core as fr


def atmos76(altitude: fr.Signal):
    """
    US Standard Atmosphere 1976 (简化到对流层/平流层过渡)。

    Args:
        altitude: 几何高度 (m)

    Returns:
        dict with keys: density, pressure, temperature, speed_of_sound,
                        pressure_ratio, density_ratio, temp_ratio
    """
    R = 287.05287
    gamma = 1.4
    RE = 6356766.0
    T0 = 288.15
    P0 = 101325.0
    rho0 = 1.225
    L = -0.0065

    H = (RE * altitude) / (RE + altitude)
    H_clamped = fr.math.clip(H, 0.0, 11000.0)
    T = T0 + L * H_clamped

    theta = T / T0
    exponent = -9.80665 / (R * L)
    delta = theta**exponent
    sigma = delta / theta

    return {
        "density": rho0 * sigma,
        "pressure": P0 * delta,
        "temperature": T,
        "speed_of_sound": fr.math.sqrt(gamma * R * T),
        "pressure_ratio": delta,
        "density_ratio": sigma,
        "sqrt_density_ratio": fr.math.sqrt(sigma),
        "temp_ratio": theta,
    }
