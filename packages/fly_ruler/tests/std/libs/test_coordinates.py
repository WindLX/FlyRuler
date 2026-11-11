"""Tests for coordinates module (numpy numeric verification)."""

import math

import numpy as np
import pytest
from fly_ruler_core import api as fr
from fly_ruler_core import compiler as compilation
from fly_ruler_core import runtime, targets


class TestBodyVelToAero:
    @staticmethod
    def _body_vel_to_aero(uvw):
        u, v, w = uvw[0], uvw[1], uvw[2]
        v_tas = math.sqrt(u**2 + v**2 + w**2)
        alpha = math.atan2(w, u)
        beta = math.atan2(v, math.sqrt(u**2 + w**2))
        return v_tas, alpha, beta

    @staticmethod
    def _aero_to_body_vel(v_tas, alpha, beta):
        ca, sa = math.cos(alpha), math.sin(alpha)
        cb, sb = math.cos(beta), math.sin(beta)
        return np.array([v_tas * ca * cb, v_tas * sb, v_tas * sa * cb])

    def test_straight_level(self):
        V, alpha, _ = self._body_vel_to_aero(np.array([100.0, 0.0, 0.0]))
        assert pytest.approx(100.0) == V
        assert alpha == pytest.approx(0.0, abs=1e-6)

    def test_with_aoa(self):
        _, alpha, _ = self._body_vel_to_aero(np.array([100.0, 0.0, 100.0]))
        assert alpha == pytest.approx(math.pi / 4, rel=1e-4)

    def test_roundtrip(self):
        orig = np.array([100.0, 10.0, -5.0])
        V, a, b = self._body_vel_to_aero(orig)
        np.testing.assert_array_almost_equal(
            np.array(self._aero_to_body_vel(V, a, b)), orig, decimal=5
        )


@pytest.mark.parametrize(
    "velocity", [[100, 0, 0], [0, 100, -10], [-100, 0, 10], [0, -100, 0], [0, 0, 0]]
)
def test_ned_vel_to_flight_path(velocity):
    from fly_ruler_std.libs.coordinates import ned_vel_to_flight_path

    @fr.system
    def FlightPath():
        vel = fr.input("vel", (3,))
        gamma, chi = ned_vel_to_flight_path(vel)
        fr.export(gamma=gamma, chi=chi)

    model_program = compilation.prepare(FlightPath.build("Root"))
    model_target = compilation.compile(model_program, target=targets.numpy)
    model = runtime.bind(model_target)
    result = model.continuous_fn(
        0,
        model.x.build(),
        model.xd.build(),
        model.u.build({"Root::vel": np.array(velocity)}),
        model.p.default(),
    )
    values = model.y.read(result.y, by="path")
    north, east, down = velocity
    assert values["Root::gamma"].item() == pytest.approx(
        math.atan2(-down, math.sqrt(north * north + east * east + 1e-6))
    )
    assert values["Root::chi"].item() == pytest.approx(math.atan2(east, north))


class TestNedGeodetic:
    _WGS84_A = 6378137.0
    _WGS84_F = 1.0 / 298.257223563
    _WGS84_E2 = 2 * _WGS84_F - _WGS84_F**2

    @classmethod
    def _ned_position_to_geodetic(cls, pos_ned, ref_lla):
        """Pure numpy implementation matching libs/coordinates.py logic."""
        n, e, d = pos_ned[0], pos_ned[1], pos_ned[2]
        lat0, lon0, h0 = ref_lla[0], ref_lla[1], ref_lla[2]
        lat0_rad = math.radians(lat0)
        sin_lat, cos_lat = math.sin(lat0_rad), math.cos(lat0_rad)
        temp = 1.0 - cls._WGS84_E2 * sin_lat**2
        sqrt_temp = math.sqrt(temp)
        rm = cls._WGS84_A * (1.0 - cls._WGS84_E2) / (temp * sqrt_temp)
        rn = cls._WGS84_A / sqrt_temp
        return np.array(
            [
                lat0 + math.degrees(n / (rm + h0)),
                lon0 + math.degrees(e / ((rn + h0) * cos_lat + 1e-9)),
                h0 - d,
            ]
        )

    @classmethod
    def _geodetic_to_ned_position(cls, lla, ref_lla):
        """Pure numpy implementation matching libs/coordinates.py logic."""
        lat, lon, h = lla[0], lla[1], lla[2]
        lat0, lon0, h0 = ref_lla[0], ref_lla[1], ref_lla[2]
        lat_rad = math.radians(lat)
        lat0_rad = math.radians(lat0)
        sin_lat, _cos_lat = math.sin(lat_rad), math.cos(lat_rad)
        sin_lat0, cos_lat0 = math.sin(lat0_rad), math.cos(lat0_rad)
        temp = 1.0 - cls._WGS84_E2 * sin_lat**2
        sqrt_temp = math.sqrt(temp)
        _rn = cls._WGS84_A / sqrt_temp
        temp0 = 1.0 - cls._WGS84_E2 * sin_lat0**2
        sqrt_temp0 = math.sqrt(temp0)
        rm0 = cls._WGS84_A * (1.0 - cls._WGS84_E2) / (temp0 * sqrt_temp0)
        rn0 = cls._WGS84_A / sqrt_temp0
        dlat = lat - lat0
        dlon = lon - lon0
        dn = (rm0 + h0) * math.radians(dlat)
        de = (rn0 + h0) * cos_lat0 * math.radians(dlon)
        dd = -(h - h0)
        return np.array([dn, de, dd])

    def test_zero_displacement(self):
        ref = np.array([40.0, -74.0, 100.0])
        result = self._ned_position_to_geodetic(np.array([0.0, 0.0, 0.0]), ref)
        np.testing.assert_array_almost_equal(np.array(result).flatten(), ref, decimal=5)

    def test_roundtrip(self):
        lla = np.array([40.5, -74.0, 1000.0])
        ref = np.array([40.0, -74.0, 100.0])
        pos = self._geodetic_to_ned_position(lla, ref)
        recovered = self._ned_position_to_geodetic(pos, ref)
        np.testing.assert_array_almost_equal(
            np.array(recovered).flatten(), lla, decimal=4
        )


class TestNedToBody:
    @staticmethod
    def _ned_to_body(q_bn, v_ned):
        """Pure numpy rotation using quaternion."""
        u = q_bn[1:4]
        s = q_bn[0]
        uv = np.cross(u, v_ned)
        uuv = np.cross(u, uv)
        return v_ned + (uv * s + uuv) * 2.0

    def test_identity(self):
        q_id = np.array([1.0, 0.0, 0.0, 0.0])
        v = np.array([1.0, 0.0, 0.0])
        v_b = self._ned_to_body(q_id, v)
        np.testing.assert_array_almost_equal(np.array(v_b), v, decimal=5)
