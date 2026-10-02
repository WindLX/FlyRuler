"""Propulsion Block tests."""

from __future__ import annotations

import fly_ruler_core as fr
import numpy as np

from __MODEL_PACKAGE__.blocks import Propulsion, PropulsionConfig


def test_propulsion_accelerates_toward_throttle_command() -> None:
    @fr.system
    def System() -> None:
        throttle = fr.input("throttle", (1,))
        propulsion = Propulsion("propulsion", PropulsionConfig(max_thrust_n=20.0))
        throttle >> propulsion.throttle
        fr.export(force_body=propulsion.force_body)

    builder = System.build("Root")
    model = fr.Compiler(fr.CompilerSpec(integrator="euler", dt=0.01)).compile(builder)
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
