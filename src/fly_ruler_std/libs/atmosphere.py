from __future__ import annotations

from typing import Generic, NamedTuple, Type

from fly_ruler_core.core import MathBackend, Symbol


class Atmosphere(Generic[Symbol], NamedTuple):
    """
    Standard Atmosphere Properties.
    """

    density: Symbol  # rho [kg/m^3]
    pressure: Symbol  # p [Pa]
    temperature: Symbol  # T [K]
    speed_of_sound: Symbol  # a [m/s]

    # Ratios (Dimensionless)
    pressure_ratio: Symbol  # delta = p / p0
    density_ratio: Symbol  # sigma = rho / rho0
    sqrt_density_ratio: Symbol  # sqrt(sigma)
    temp_ratio: Symbol  # theta = T / T0

    @classmethod
    def atmos76(
        cls, backend: Type[MathBackend[Symbol]], altitude: Symbol
    ) -> Atmosphere[Symbol]:
        """
        US Standard Atmosphere 1976 (Simplified to Troposphere/Stratosphere transition).
        Valid roughly up to 20km
        (implementation focuses on Troposphere < 11km model usually).

        Args:
            altitude: Geopotential altitude (H) in meters.
                      (Note: Input is often Geometric (h), but for <20km H ~= h)
        """
        # Constants (SI units)
        R = 287.05287  # Gas constant for air, J/(kg·K)
        gamma = 1.4  # Ratio of specific heats
        g0 = 9.80665  # Gravitational acceleration, m/s^2
        RE = 6356766.0  # Earth radius, m

        # Sea level conditions
        T0 = 288.15  # Sea level temperature, K
        P0 = 101325.0  # Sea level pressure, Pa
        h0 = 0.0  # Sea level geopotential altitude, m
        rho0 = 1.225  # Sea level density, kg/m^3

        # Conversion factor for lapse rate
        L = -0.0065  # Temperature lapse rate, K/m (troposphere)

        # Convert geometric altitude to geopotential altitude
        # H = (RE * h) / (RE + h)
        # Assuming input altitude is already close enough or performing conversion:
        H = (RE * altitude) / (RE + altitude)

        # Clamp to Troposphere logic for stability in this simple version
        # (Real 76 model has logic for Stratosphere, here we simplify or clamp)
        H_clamped = backend.clip(H, 0.0, 11000.0)

        # Calculate temperature at altitude
        T = T0 + L * (H_clamped - h0)

        # Temperature ratio
        theta = T / T0

        # Pressure Ratio (Delta)
        # delta = (1 + L*H/T0) ^ (-g0 / (R*L))
        exponent = -g0 / (R * L)
        delta = theta**exponent

        # Density Ratio (Sigma) = Delta / Theta
        sigma = delta / theta
        sqrt_sigma = backend.sqrt(sigma)

        # Dimensional values
        p = P0 * delta
        rho = rho0 * sigma
        a = backend.sqrt(gamma * R * T)

        return Atmosphere(
            density=rho,
            pressure=p,
            temperature=T,
            speed_of_sound=a,
            pressure_ratio=delta,
            density_ratio=sigma,
            sqrt_density_ratio=sqrt_sigma,
            temp_ratio=theta,
        )
