"""
Unit tests for units conversion module.
"""

import math

import numpy as np

from fly_ruler_std.libs.units import Angle, Force, Length, Mass, Pressure, Speed


class TestLengthConversions:
    """Tests for length conversions."""

    def test_ft_to_m(self):
        """Test feet to meters conversion."""
        result = Length.ft_to_m(1.0)
        np.testing.assert_allclose(result, 0.3048, rtol=1e-10)

    def test_m_to_ft(self):
        """Test meters to feet conversion."""
        result = Length.m_to_ft(0.3048)
        np.testing.assert_allclose(result, 1.0, rtol=1e-10)

    def test_ft_m_roundtrip(self):
        """Test feet-meters roundtrip."""
        original = 100.0
        result = Length.m_to_ft(Length.ft_to_m(original))
        np.testing.assert_allclose(result, original, rtol=1e-10)

    def test_in_to_m(self):
        """Test inches to meters conversion."""
        result = Length.in_to_m(1.0)
        np.testing.assert_allclose(result, 0.0254, rtol=1e-10)

    def test_nmi_to_m(self):
        """Test nautical miles to meters conversion."""
        result = Length.nmi_to_m(1.0)
        np.testing.assert_allclose(result, 1852.0, rtol=1e-10)

    def test_m_to_nmi(self):
        """Test meters to nautical miles conversion."""
        result = Length.m_to_nmi(1852.0)
        np.testing.assert_allclose(result, 1.0, rtol=1e-10)


class TestSpeedConversions:
    """Tests for speed conversions."""

    def test_kts_to_mps(self):
        """Test knots to m/s conversion."""
        result = Speed.kts_to_mps(1.0)
        expected = 1852.0 / 3600.0  # ≈ 0.5144
        np.testing.assert_allclose(result, expected, rtol=1e-10)

    def test_mps_to_kts(self):
        """Test m/s to knots conversion."""
        result = Speed.mps_to_kts(1852.0 / 3600.0)
        np.testing.assert_allclose(result, 1.0, rtol=1e-10)

    def test_fps_to_mps(self):
        """Test ft/s to m/s conversion."""
        result = Speed.fps_to_mps(1.0)
        np.testing.assert_allclose(result, 0.3048, rtol=1e-10)

    def test_mps_to_fps(self):
        """Test m/s to ft/s conversion."""
        result = Speed.mps_to_fps(0.3048)
        np.testing.assert_allclose(result, 1.0, rtol=1e-10)

    def test_kmh_to_mps(self):
        """Test km/h to m/s conversion."""
        result = Speed.kmh_to_mps(3.6)
        np.testing.assert_allclose(result, 1.0, rtol=1e-10)


class TestMassConversions:
    """Tests for mass conversions."""

    def test_lbm_to_kg(self):
        """Test pound-mass to kg conversion."""
        result = Mass.lbm_to_kg(1.0)
        np.testing.assert_allclose(result, 0.45359237, rtol=1e-10)

    def test_kg_to_lbm(self):
        """Test kg to pound-mass conversion."""
        result = Mass.kg_to_lbm(0.45359237)
        np.testing.assert_allclose(result, 1.0, rtol=1e-10)

    def test_kg_lbm_roundtrip(self):
        """Test kg-pound-mass roundtrip."""
        original = 100.0
        result = Mass.kg_to_lbm(Mass.lbm_to_kg(original))
        np.testing.assert_allclose(result, original, rtol=1e-10)

    def test_slug_to_kg(self):
        """Test slugs to kg conversion."""
        result = Mass.slug_to_kg(1.0)
        np.testing.assert_allclose(result, 14.5939029, rtol=1e-6)

    def test_kg_to_slug(self):
        """Test kg to slugs conversion."""
        result = Mass.kg_to_slug(14.5939029)
        np.testing.assert_allclose(result, 1.0, rtol=1e-6)

    def test_weight_to_mass(self):
        """Test weight (lbf) to mass (slugs) conversion."""
        result = Mass.weight_lbs_to_mass_slugs(32.174)
        np.testing.assert_allclose(result, 1.0, rtol=1e-4)


class TestForceConversions:
    """Tests for force conversions."""

    def test_lbf_to_n(self):
        """Test pound-force to Newtons conversion."""
        result = Force.lbf_to_n(1.0)
        np.testing.assert_allclose(result, 4.4482216152605, rtol=1e-6)

    def test_n_to_lbf(self):
        """Test Newtons to pound-force conversion."""
        result = Force.n_to_lbf(4.4482216152605)
        np.testing.assert_allclose(result, 1.0, rtol=1e-6)


class TestPressureConversions:
    """Tests for pressure conversions."""

    def test_psi_to_pa(self):
        """Test psi to Pascal conversion."""
        result = Pressure.psi_to_pa(1.0)
        np.testing.assert_allclose(result, 6894.75729, rtol=1e-5)

    def test_pa_to_psi(self):
        """Test Pascal to psi conversion."""
        result = Pressure.pa_to_psi(6894.75729)
        np.testing.assert_allclose(result, 1.0, rtol=1e-5)

    def test_atm_to_pa(self):
        """Test atmospheres to Pascal conversion."""
        result = Pressure.atm_to_pa(1.0)
        np.testing.assert_allclose(result, 101325.0, rtol=1e-10)

    def test_pa_to_atm(self):
        """Test Pascal to atmospheres conversion."""
        result = Pressure.pa_to_atm(101325.0)
        np.testing.assert_allclose(result, 1.0, rtol=1e-10)

    def test_atm_roundtrip(self):
        """Test atmospheres-Pascal roundtrip."""
        original = 5.0
        result = Pressure.pa_to_atm(Pressure.atm_to_pa(original))
        np.testing.assert_allclose(result, original, rtol=1e-10)

    def test_psi_roundtrip(self):
        """Test psi-Pascal roundtrip."""
        original = 100.0
        result = Pressure.pa_to_psi(Pressure.psi_to_pa(original))
        np.testing.assert_allclose(result, original, rtol=1e-5)


class TestAngleConversions:
    """Tests for angle conversions."""

    def test_deg_to_rad(self):
        """Test degrees to radians conversion."""
        result = Angle.deg_to_rad(180.0)
        np.testing.assert_allclose(result, math.pi, rtol=1e-10)

    def test_rad_to_deg(self):
        """Test radians to degrees conversion."""
        result = Angle.rad_to_deg(math.pi)
        np.testing.assert_allclose(result, 180.0, rtol=1e-10)

    def test_deg_rad_roundtrip(self):
        """Test degrees-radians roundtrip."""
        original = 45.0
        result = Angle.rad_to_deg(Angle.deg_to_rad(original))
        np.testing.assert_allclose(result, original, rtol=1e-10)


class TestVectorConversions:
    """Test that conversions work with numpy arrays."""

    def test_length_vector(self):
        """Test length conversion with vector input."""
        feet = np.array([1.0, 2.0, 3.0])
        meters = Length.ft_to_m(feet)
        expected = np.array([0.3048, 0.6096, 0.9144])
        np.testing.assert_allclose(meters, expected, rtol=1e-10)

    def test_angle_vector(self):
        """Test angle conversion with vector input."""
        degrees = np.array([0.0, 90.0, 180.0, 270.0, 360.0])
        radians = Angle.deg_to_rad(degrees)
        expected = np.array([0.0, math.pi / 2, math.pi, 3 * math.pi / 2, 2 * math.pi])
        np.testing.assert_allclose(radians, expected, rtol=1e-10)
