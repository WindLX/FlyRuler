"""
Unit tests for atmosphere module.
"""

import numpy as np

from fly_ruler_std.backends import NumpyBackend
from fly_ruler_std.libs.atmosphere import Atmosphere


class TestAtmosphere76:
    """Tests for US Standard Atmosphere 1976."""

    def test_sea_level_conditions(self):
        """Test atmosphere at sea level (altitude = 0)."""
        atm = Atmosphere.atmos76(NumpyBackend, NumpyBackend.scalar(0.0))

        # Sea level standard values
        np.testing.assert_allclose(atm.temperature, 288.15, rtol=1e-5)
        np.testing.assert_allclose(atm.pressure, 101325.0, rtol=1e-5)
        np.testing.assert_allclose(atm.density, 1.225, rtol=1e-3)
        np.testing.assert_allclose(atm.speed_of_sound, 340.29, rtol=1e-3)

    def test_sea_level_ratios(self):
        """Test atmosphere ratios at sea level."""
        atm = Atmosphere.atmos76(NumpyBackend, NumpyBackend.scalar(0.0))

        # At sea level, all ratios should be 1.0
        np.testing.assert_allclose(atm.temp_ratio, 1.0, rtol=1e-5)
        np.testing.assert_allclose(atm.pressure_ratio, 1.0, rtol=1e-5)
        np.testing.assert_allclose(atm.density_ratio, 1.0, rtol=1e-5)
        np.testing.assert_allclose(atm.sqrt_density_ratio, 1.0, rtol=1e-5)

    def test_1000m_altitude(self):
        """Test atmosphere at 1000m altitude."""
        atm = Atmosphere.atmos76(NumpyBackend, NumpyBackend.scalar(1000.0))

        # At 1000m: T ≈ 281.65K (T0 + L*H = 288.15 - 6.5 = 281.65)
        expected_temp = 288.15 - 0.0065 * 1000
        np.testing.assert_allclose(atm.temperature, expected_temp, rtol=1e-4)

        # Pressure and density should be lower than sea level
        assert float(atm.pressure) < 101325.0
        assert float(atm.density) < 1.225

    def test_5000m_altitude(self):
        """Test atmosphere at 5000m altitude (typical cruise altitude)."""
        atm = Atmosphere.atmos76(NumpyBackend, NumpyBackend.scalar(5000.0))

        # At 5000m: T ≈ 255.65K
        expected_temp = 288.15 - 0.0065 * 5000
        np.testing.assert_allclose(atm.temperature, expected_temp, rtol=1e-3)

        # Pressure should be about half of sea level
        assert 50000 < float(atm.pressure) < 60000

    def test_10000m_altitude(self):
        """Test atmosphere at 10000m altitude."""
        atm = Atmosphere.atmos76(NumpyBackend, NumpyBackend.scalar(10000.0))

        # At 10000m: T ≈ 223.15K
        expected_temp = 288.15 - 0.0065 * 10000
        np.testing.assert_allclose(atm.temperature, expected_temp, rtol=1e-3)

        # Pressure should be about 1/4 of sea level
        assert 20000 < float(atm.pressure) < 30000

    def test_temperature_decreases_with_altitude(self):
        """Test that temperature decreases with altitude in troposphere."""
        alt_low = Atmosphere.atmos76(NumpyBackend, NumpyBackend.scalar(1000.0))
        alt_high = Atmosphere.atmos76(NumpyBackend, NumpyBackend.scalar(5000.0))

        assert float(alt_high.temperature) < float(alt_low.temperature)

    def test_pressure_decreases_with_altitude(self):
        """Test that pressure decreases with altitude."""
        alt_low = Atmosphere.atmos76(NumpyBackend, NumpyBackend.scalar(1000.0))
        alt_high = Atmosphere.atmos76(NumpyBackend, NumpyBackend.scalar(5000.0))

        assert float(alt_high.pressure) < float(alt_low.pressure)

    def test_density_decreases_with_altitude(self):
        """Test that density decreases with altitude."""
        alt_low = Atmosphere.atmos76(NumpyBackend, NumpyBackend.scalar(1000.0))
        alt_high = Atmosphere.atmos76(NumpyBackend, NumpyBackend.scalar(5000.0))

        assert float(alt_high.density) < float(alt_low.density)

    def test_speed_of_sound_decreases_with_altitude(self):
        """Test that speed of sound decreases with altitude in troposphere."""
        alt_low = Atmosphere.atmos76(NumpyBackend, NumpyBackend.scalar(0.0))
        alt_high = Atmosphere.atmos76(NumpyBackend, NumpyBackend.scalar(10000.0))

        assert float(alt_high.speed_of_sound) < float(alt_low.speed_of_sound)

    def test_clamping_above_11km(self):
        """Test that altitude above 11km is clamped to troposphere values."""
        # At 11000m (at limit) and 15000m (above limit)
        atm_11km = Atmosphere.atmos76(NumpyBackend, NumpyBackend.scalar(11000.0))
        atm_15km = Atmosphere.atmos76(NumpyBackend, NumpyBackend.scalar(15000.0))
        atm_20km = Atmosphere.atmos76(NumpyBackend, NumpyBackend.scalar(20000.0))

        # Due to clamping, values at 15km and 20km should be close to 11km
        # (within tolerance due to geopotential altitude conversion)
        np.testing.assert_allclose(
            float(atm_15km.temperature), float(atm_11km.temperature), rtol=1e-2
        )
        np.testing.assert_allclose(
            float(atm_20km.temperature), float(atm_11km.temperature), rtol=1e-2
        )

        # All high altitude values should be equal (same clamped value)
        np.testing.assert_allclose(
            float(atm_15km.temperature), float(atm_20km.temperature), rtol=1e-5
        )

    def test_vector_input(self):
        """Test atmosphere with vector of altitudes."""
        altitudes = NumpyBackend.vector([0.0, 1000.0, 5000.0])
        atm = Atmosphere.atmos76(NumpyBackend, altitudes)

        # Should return vector outputs
        assert len(atm.temperature) == 3
        assert len(atm.pressure) == 3
        assert len(atm.density) == 3

        # First element should be sea level
        np.testing.assert_allclose(atm.temperature[0], 288.15, rtol=1e-5)
