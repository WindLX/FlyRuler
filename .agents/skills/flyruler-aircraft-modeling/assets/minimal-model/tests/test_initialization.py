"""物理初态和嵌套模型的真实路径打包验收。"""

import fly_ruler_core as fr
import numpy as np
import pytest

from __MODEL_PACKAGE__ import (
    AircraftConfig,
    AircraftPaths,
    AircraftSystem,
    build_input,
    init,
    read_observation,
)


def test_nested_model_uses_instance_and_parent_io_paths() -> None:
    @fr.system
    def Parent() -> None:
        command = fr.input("throttle", 1)
        aircraft = AircraftSystem("aircraft", AircraftConfig())
        command >> aircraft.throttle
        fr.export(y=aircraft.y)

    model = fr.runtime.bind(
        fr.compiler.compile(
            fr.compiler.prepare(Parent.build("Root")), target=fr.targets.numpy
        )
    )
    paths = AircraftPaths("Root.aircraft", "Root")
    x, xd, _, p = init(model, position_ned_m=(1, 2, -100), paths=paths)
    u = build_input(model, 0.5, paths=paths)
    result = model.continuous_fn(0.0, x, xd, u, p)
    observation = read_observation(model, result.y, paths=paths)
    assert observation.position_ned_m == (1, 2, -100)
    np.testing.assert_array_equal(model.u.read(u, by="path")[paths.command], [0.5])
    with pytest.raises(ValueError, match="unit"):
        init(model, quaternion=(2, 0, 0, 0), paths=paths)
