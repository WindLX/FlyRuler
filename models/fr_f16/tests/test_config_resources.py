"""局部配置不变量与 HIFI 包资源的真实数值契约。"""

import numpy as np
import pytest
from pydantic import ValidationError

from fr_f16 import (
    F16AeroConfig,
    F16Config,
    F16ControlLimits,
    F16InitialCondition,
    F16MassConfig,
)
from fr_f16.resources import load_axis, load_table, load_vector


@pytest.mark.parametrize(
    "config,values",
    [
        (F16AeroConfig, {"s": 0.0}),
        (F16AeroConfig, {"b": float("inf")}),
        (F16AeroConfig, {"alpha_limit_bottom": 1.0}),
        (F16ControlLimits, {"ele_rate_limit": 0.0}),
        (F16ControlLimits, {"thrust_cmd_limit_top": 0.0}),
        (F16MassConfig, {"mass": -1.0}),
        (F16MassConfig, {"inertia_inv": np.eye(3).tolist()}),
        (F16InitialCondition, {"pos_ned": [0.0, 0.0]}),
        (F16InitialCondition, {"euler": [0.0, float("nan"), 0.0]}),
    ],
)
def test_invalid_local_values(config, values) -> None:
    with pytest.raises(ValueError):
        config.model_validate(values)


def test_factory_injects_shared_values_once() -> None:
    cfg = F16Config.default(
        aero=F16AeroConfig(b=11.0, atmosphere="atmos76"),
        mass=F16MassConfig(mass=10000.0),
    )
    assert cfg.wind.wing_span == 11.0
    assert cfg.lef.atmosphere == cfg.aero.atmosphere == "atmos76"
    assert not cfg.ground.enabled
    changed = F16Config(aero=F16AeroConfig(b=12.0), wind=cfg.wind)
    assert changed.wind.wing_span == 11.0
    with pytest.raises(ValidationError):
        cfg.aero.b = 12.0
    with pytest.raises(TypeError):
        cfg.mass.inertia[0][0] = 0.0  # type: ignore[index]


def test_resource_axis_orientation_and_table_layout() -> None:
    for name, size in [
        ("ALPHA1.dat", 20),
        ("ALPHA2.dat", 14),
        ("BETA1.dat", 19),
        ("DH1.dat", 5),
        ("DH2.dat", 3),
    ]:
        axis = load_axis(name)
        assert axis.shape == (size,) and np.all(np.diff(axis) > 0.0)
        assert not axis.flags.writeable
    name = "CX0120_ALPHA1_BETA1_DH1_201.dat"
    raw = load_vector(name)
    table = load_table(name, (20, 19, 5))
    assert table[1, 0, 0] == raw[1]
    assert table[0, 1, 0] == raw[20]
    assert table[0, 0, 1] == raw[20 * 19]
    assert not table.flags.writeable
    with pytest.raises(ValueError, match="expected"):
        load_table(name, (20, 19, 4))
