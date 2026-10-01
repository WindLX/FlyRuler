from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from examples.fly_stick_f16 import VISUAL_MODEL_ID, build_proto_state
from fr_f16 import F16Config


@dataclass
class _Record:
    args: tuple[object, ...]
    values: dict[str, object]

    def __init__(self, *args: object, **values: object) -> None:
        self.args = args
        self.values = values


class _Attitude:
    @staticmethod
    def from_quaternion(value: tuple[float, ...]) -> tuple[float, ...]:
        return value


class _PropulsorKind:
    JET = 1


class _ProtoBoundary:
    Attitude = _Attitude
    ControlSurfaceState = _Record
    DerivedState = _Record
    PropulsorState = _Record
    PropulsorKind = _PropulsorKind

    @staticmethod
    def create_aircraft_state(**values: object) -> dict[str, object]:
        return values


def test_stick_projection_targets_f16_visual_and_new_attitude_contract() -> None:
    cfg = F16Config.default()
    control = np.array([52_000.0, 0.05, -0.08, 0.03])
    state = build_proto_state(
        _ProtoBoundary,
        {
            "Root::pos_ned": np.array([100.0, 20.0, -500.0]),
            "Root::vel_body": np.array([150.0, 2.0, -3.0]),
            "Root::vel_ned": np.array([145.0, 20.0, -8.0]),
            "Root::quat": np.array([1.0, 0.0, 0.0, 0.0]),
            "Root::omega_body": np.array([0.01, -0.02, 0.03]),
            "Root::control_actual": control,
            "Root::alpha": np.array([0.04]),
            "Root::beta": np.array([-0.01]),
            "Root::tas": np.array([150.0]),
            "Root::mach": np.array([0.45]),
            "Root::qbar_pa": np.array([12_000.0]),
            "Root::d_lef": np.array([0.02]),
        },
        cfg,
        origin_lat_deg=31.1434,
        origin_lon_deg=121.8052,
    )

    assert VISUAL_MODEL_ID == "f16_fighting_falcon"
    derived = state["derived"]
    assert isinstance(derived, _Record)
    assert "roll" not in derived.values
    assert "pitch" not in derived.values
    assert "yaw" not in derived.values
    propulsors = state["propulsors"]
    assert isinstance(propulsors, list)
    engine = propulsors[0]
    assert isinstance(engine, _Record)
    assert engine.values["thrust_newton"] == 52_000.0
    assert engine.values["index"] == 1
