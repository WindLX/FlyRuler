"""Propulsion Block tests."""

from __future__ import annotations

import fly_ruler_core as fr
import numpy as np

from __MODEL_PACKAGE__.blocks import Propulsion, PropulsionConfig


def _compile(builder: fr.PyIrBuilder) -> fr.CompiledModel:
    return fr.Compiler(
        fr.CompilerSpec(backend=fr.backends.numpy, integrator="euler", dt=0.01)
    ).compile(builder)


def test_propulsion_accelerates_toward_throttle_command() -> None:
    @fr.system
    def System() -> None:
        throttle = fr.input("throttle", (1,))
        propulsion = Propulsion(PropulsionConfig(max_thrust_n=20.0), name="propulsion")
        throttle >> propulsion.throttle
        fr.export(force_body=propulsion.force_body)

    builder = System(name="Root")
    if not isinstance(builder, fr.PyIrBuilder):
        raise TypeError("System must build a top-level system")
    model = _compile(builder)
    x0 = model.x.build({"Root.propulsion::thrust_fraction": np.zeros(1)})
    x1, _xd, y, _effects = model.discrete_fn(
        0.0,
        x0,
        model.xd.build(),
        model.u.build({"Root::throttle": np.ones(1)}),
        model.p.default(),
    )

    state = model.x.read(x1, by="path")
    output = model.y.read(y, by="path")
    assert state["Root.propulsion::thrust_fraction"][0] > 0.0
    assert output["Root::force_body"][0] > 0.0
