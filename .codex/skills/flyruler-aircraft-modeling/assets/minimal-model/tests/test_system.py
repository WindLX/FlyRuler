"""Top-level system tests."""

from __future__ import annotations

import fly_ruler_core as fr
import numpy as np

from __MODEL_PACKAGE__.config import AircraftConfig
from __MODEL_PACKAGE__.system import AircraftSystem, build_initial_state


def _compile(cfg: AircraftConfig) -> fr.CompiledModel[np.ndarray]:
    builder = AircraftSystem(cfg, name="Root")
    if not isinstance(builder, fr.PyIrBuilder):
        raise TypeError("AircraftSystem must build a top-level system")
    return fr.Compiler(
        fr.CompilerSpec(backend=fr.backends.numpy, integrator="euler", dt=0.01)
    ).compile(builder)


def test_system_compiles_and_uses_path_keyed_initial_state() -> None:
    model = _compile(AircraftConfig())
    x0 = build_initial_state(model)

    assert x0.shape == (14,)
    assert "Root.eom::quat" in model.x.keys
    assert "Root::throttle" in model.u.keys


def test_zero_throttle_accelerates_down_in_ned() -> None:
    model = _compile(AircraftConfig())
    _x, _xd, y, _effects = model.discrete_fn(
        0.0,
        build_initial_state(model),
        model.xd.build(),
        model.u.build({"Root::throttle": np.zeros(1)}),
        model.p.default(),
    )

    outputs = model.y.read(y, by="path")
    assert outputs["Root::vel_ned"][2] > 0.0
