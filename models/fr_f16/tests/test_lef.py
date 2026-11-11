"""初值与运行时 LEF 调度通过同一物理接口验收。"""

import numpy as np
import pytest
from fly_ruler_core import ModelSettings, compiler, runtime, targets
from fly_ruler_core import api as fr

from fr_f16 import F16Config, F16System
from fr_f16.blocks import LeadingEdgeFlap
from fr_f16.system import initial_lef


def test_system_declares_its_configuration() -> None:
    assert F16System.Config is F16Config


@pytest.mark.parametrize("atmosphere", ["pyf16", "atmos76"])
def test_initial_lef_is_a_dynamic_equilibrium(atmosphere: str) -> None:
    cfg = F16Config.model_validate({"atmosphere": atmosphere})

    @fr.system
    def Plant() -> None:
        data = fr.input("data", (3,))
        lef = LeadingEdgeFlap("lef", cfg)
        data[:1] >> lef.altitude
        data[1:2] >> lef.velocity
        data[2:] >> lef.alpha
        fr.export(command=lef.lef_command)

    model = runtime.bind(
        compiler.compile(
            compiler.prepare(Plant.build("Root"), settings=ModelSettings()),
            target=targets.numpy,
        )
    )
    for altitude, speed, alpha in (
        (0.0, 0.0, 0.0),
        (1000.0, 150.0, np.deg2rad(5.0)),
        (10667.99, 180.0, np.deg2rad(10.0)),
        (10668.0, 180.0, np.deg2rad(10.0)),
        (20000.0, 210.0, np.deg2rad(15.0)),
    ):
        initial = initial_lef(altitude, speed, alpha, cfg.atmosphere)
        x = model.x.build(
            {
                "Root.lef::lef": [initial],
                "Root.lef::feedback_state": [-np.rad2deg(alpha)],
            }
        )
        u = model.u.build({"Root::data": [altitude, speed, alpha]})
        xdot, _, y, _ = model.continuous_fn(
            0.0, x, model.xd.build(), u, model.p.default()
        )
        np.testing.assert_allclose(xdot, 0.0, atol=1e-12)
        np.testing.assert_allclose(
            model.y.read(y, by="path")["Root::command"], [initial], atol=1e-12
        )
