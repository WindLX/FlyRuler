"""Tests for coordinates module (numpy/Signal dispatch)."""

import math

import numpy as np
import pytest

from fly_ruler_std.numeric.coordinates import (
    aero_to_body_vel,
    body_vel_to_aero,
    body_vel_to_flight_path,
    geodetic_to_ned_position,
    ned_position_to_geodetic,
    ned_to_body,
)
from fly_ruler_std.numeric.rotation import Quaternion


class TestBodyVelToAero:
    def test_straight_level(self):
        V, alpha, _ = body_vel_to_aero(np.array([100.0, 0.0, 0.0]))
        assert np.atleast_1d(V).item() == pytest.approx(100.0)
        assert np.atleast_1d(alpha).item() == pytest.approx(0.0, abs=1e-6)

    def test_with_aoa(self):
        _, alpha, _ = body_vel_to_aero(np.array([100.0, 0.0, 100.0]))
        assert np.atleast_1d(alpha).item() == pytest.approx(math.pi / 4, rel=1e-4)

    def test_roundtrip(self):
        orig = np.array([100.0, 10.0, -5.0])
        V, a, b = body_vel_to_aero(orig)
        np.testing.assert_array_almost_equal(
            np.array(aero_to_body_vel(V, a, b)), orig, decimal=5
        )


class TestFlightPath:
    def test_level(self):
        gamma, _ = body_vel_to_flight_path(np.array([100.0, 0.0, 0.0]))
        assert np.atleast_1d(gamma).item() == pytest.approx(0.0, abs=1e-6)


class TestNedGeodetic:
    def test_zero_displacement(self):
        ref = np.array([40.0, -74.0, 100.0])
        result = ned_position_to_geodetic(np.array([0.0, 0.0, 0.0]), ref)
        np.testing.assert_array_almost_equal(np.array(result).flatten(), ref, decimal=5)

    def test_roundtrip(self):
        lla = np.array([40.5, -74.0, 1000.0])
        ref = np.array([40.0, -74.0, 100.0])
        pos = geodetic_to_ned_position(lla, ref)
        recovered = ned_position_to_geodetic(pos, ref)
        np.testing.assert_array_almost_equal(
            np.array(recovered).flatten(), lla, decimal=4
        )


class TestBodyNed:
    def test_identity(self):
        q_id = Quaternion.identity()
        v = np.array([1.0, 0.0, 0.0])
        v_b = ned_to_body(q_id, v)
        np.testing.assert_array_almost_equal(np.array(v_b), v, decimal=5)
