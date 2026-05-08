"""
Unit tests for coordinates module.
"""

import math

import numpy as np
import pytest

from fly_ruler_std.backends import NumpyBackend
from fly_ruler_std.libs.coordinates import (
    Frame,
    TransformState,
    CoordinateTransformer,
    body_vel_to_aero,
    aero_to_body_vel,
    body_vel_to_flight_path,
    ned_position_to_geodetic,
    geodetic_to_ned_position,
    down_to_altitude,
)
from fly_ruler_std.libs.rotation import Quaternion


class TestFrameEnum:
    """Tests for Frame enum."""

    def test_frame_values(self):
        """Test Frame enum values."""
        assert Frame.NED is not None
        assert Frame.BODY is not None
        assert Frame.STABILITY is not None
        assert Frame.WIND is not None


class TestTransformState:
    """Tests for TransformState."""

    def test_transform_state_creation(self):
        """Test creating TransformState."""
        q_bn = Quaternion.identity(NumpyBackend)
        state = TransformState(
            q_bn=q_bn, alpha_rad=np.array(0.1), beta_rad=np.array(0.05)
        )
        assert state.alpha_rad == 0.1
        assert state.beta_rad == 0.05

    def test_transform_state_optional(self):
        """Test TransformState with optional fields."""
        q_bn = Quaternion.identity(NumpyBackend)
        state = TransformState(q_bn=q_bn)
        assert state.alpha_rad is None
        assert state.beta_rad is None


class TestCoordinateTransformer:
    """Tests for CoordinateTransformer."""

    def test_transform_same_frame(self):
        """Test transform from frame to itself returns same vector."""
        transformer = CoordinateTransformer(NumpyBackend)
        v = NumpyBackend.vector([1.0, 2.0, 3.0])
        state = TransformState(q_bn=Quaternion.identity(NumpyBackend))

        result = transformer.transform(v, Frame.BODY, Frame.BODY, state)
        np.testing.assert_array_almost_equal(np.array(result), [1.0, 2.0, 3.0])

    def test_body_to_ned_transform(self):
        """Test body to NED coordinate transform."""
        transformer = CoordinateTransformer(NumpyBackend)

        # Identity quaternion means body == NED
        q_id = Quaternion.identity(NumpyBackend)
        v_body = NumpyBackend.vector([1.0, 0.0, 0.0])
        state = TransformState(q_bn=q_id)

        result = transformer.transform(v_body, Frame.BODY, Frame.NED, state)
        np.testing.assert_array_almost_equal(
            np.array(result), [1.0, 0.0, 0.0], decimal=5
        )

    def test_ned_to_body_transform(self):
        """Test NED to body coordinate transform."""
        transformer = CoordinateTransformer(NumpyBackend)

        # Identity quaternion
        q_id = Quaternion.identity(NumpyBackend)
        v_ned = NumpyBackend.vector([0.0, 1.0, 0.0])
        state = TransformState(q_bn=q_id)

        result = transformer.transform(v_ned, Frame.NED, Frame.BODY, state)
        np.testing.assert_array_almost_equal(
            np.array(result), [0.0, 1.0, 0.0], decimal=5
        )


class TestBodyVelToAero:
    """Tests for body_vel_to_aero conversion."""

    def test_straight_level_flight(self):
        """Test at zero angle of attack and sideslip."""
        uvw = NumpyBackend.vector([100.0, 0.0, 0.0])
        V_tas, alpha, beta = body_vel_to_aero(NumpyBackend, uvw)

        assert float(V_tas) == pytest.approx(100.0, rel=1e-5)
        assert float(alpha) == pytest.approx(0.0, abs=1e-6)
        assert float(beta) == pytest.approx(0.0, abs=1e-6)

    def test_with_aoa(self):
        """Test with non-zero angle of attack."""
        # u=100, w=100 -> alpha = atan2(100, 100) = 45 deg
        uvw = NumpyBackend.vector([100.0, 0.0, 100.0])
        V_tas, alpha, beta = body_vel_to_aero(NumpyBackend, uvw)

        expected_V = math.sqrt(100**2 + 100**2)
        assert float(V_tas) == pytest.approx(expected_V, rel=1e-5)
        assert float(alpha) == pytest.approx(math.pi / 4, rel=1e-4)

    def test_with_sideslip(self):
        """Test with non-zero sideslip angle."""
        # u=100, v=100 -> beta = atan2(100, 100) = 45 deg
        uvw = NumpyBackend.vector([100.0, 100.0, 0.0])
        V_tas, alpha, beta = body_vel_to_aero(NumpyBackend, uvw)

        expected_V = math.sqrt(100**2 + 100**2)
        assert float(V_tas) == pytest.approx(expected_V, rel=1e-5)
        assert float(beta) == pytest.approx(math.pi / 4, rel=1e-4)


class TestAeroToBodyVel:
    """Tests for aero_to_body_vel conversion."""

    def test_roundtrip(self):
        """Test aero_to_body_vel -> body_vel_to_aero roundtrip."""
        original_uvw = NumpyBackend.vector([100.0, 10.0, -5.0])
        V_tas, alpha, beta = body_vel_to_aero(NumpyBackend, original_uvw)
        recovered_uvw = aero_to_body_vel(NumpyBackend, V_tas, alpha, beta)

        np.testing.assert_array_almost_equal(
            np.array(recovered_uvw), np.array(original_uvw), decimal=5
        )


class TestBodyVelToFlightPath:
    """Tests for body_vel_to_flight_path conversion."""

    def test_level_flight(self):
        """Test level flight (gamma = 0)."""
        uvw = NumpyBackend.vector([100.0, 0.0, 0.0])
        gamma, chi = body_vel_to_flight_path(NumpyBackend, uvw)

        assert float(gamma) == pytest.approx(0.0, abs=1e-6)
        assert float(chi) == pytest.approx(0.0, abs=1e-6)

    def test_climbing_flight(self):
        """Test climbing flight (negative w = climbing in NED)."""
        # w = -50 (climbing), u = 100
        uvw = NumpyBackend.vector([100.0, 0.0, -50.0])
        gamma, chi = body_vel_to_flight_path(NumpyBackend, uvw)

        # gamma = atan2(50, 100) = atan2(0.5)
        expected_gamma = math.atan2(50.0, 100.0)
        assert float(gamma) == pytest.approx(expected_gamma, rel=1e-4)


class TestDownToAltitude:
    """Tests for down_to_altitude conversion."""

    def test_down_to_altitude(self):
        """Test converting NED Down to Altitude."""
        down = NumpyBackend.scalar(1000.0)
        altitude = down_to_altitude(NumpyBackend, down)
        assert float(altitude) == pytest.approx(-1000.0)

    def test_zero(self):
        """Test zero conversion."""
        down = NumpyBackend.scalar(0.0)
        altitude = down_to_altitude(NumpyBackend, down)
        assert float(altitude) == pytest.approx(0.0)


class TestNedToGeodetic:
    """Tests for NED to Geodetic conversion."""

    def test_ned_position_to_geodetic_zero(self):
        """Test zero displacement gives same coordinates."""
        pos_ned = NumpyBackend.vector([0.0, 0.0, 0.0])
        ref_lla = NumpyBackend.vector([40.0, -74.0, 100.0])

        result = ned_position_to_geodetic(NumpyBackend, pos_ned, ref_lla)
        np.testing.assert_array_almost_equal(
            np.array(result), np.array(ref_lla), decimal=5
        )

    def test_ned_position_to_geodetic_north(self):
        """Test moving North increases latitude."""
        # Move 1000m North
        pos_ned = NumpyBackend.vector([1000.0, 0.0, 0.0])
        ref_lla = NumpyBackend.vector([40.0, -74.0, 100.0])

        result = ned_position_to_geodetic(NumpyBackend, pos_ned, ref_lla)
        # Latitude should increase
        assert float(result[0]) > 40.0


class TestGeodeticToNed:
    """Tests for Geodetic to NED conversion."""

    def test_geodetic_to_ned_roundtrip(self):
        """Test geodetic -> NED -> geodetic roundtrip."""
        lla = NumpyBackend.vector([40.5, -74.0, 1000.0])
        ref_lla = NumpyBackend.vector([40.0, -74.0, 100.0])

        pos_ned = geodetic_to_ned_position(NumpyBackend, lla, ref_lla)
        recovered_lla = ned_position_to_geodetic(NumpyBackend, pos_ned, ref_lla)

        np.testing.assert_array_almost_equal(
            np.array(recovered_lla), np.array(lla), decimal=4
        )


class TestWGS84Constants:
    """Tests for WGS84 constants."""

    def test_wgs84_constants_exist(self):
        """Test that WGS84 constants are defined."""
        from fly_ruler_std.libs.coordinates import WGS84_A, WGS84_F

        assert WGS84_A == pytest.approx(6378137.0)
        assert WGS84_F == pytest.approx(1 / 298.257223563)
