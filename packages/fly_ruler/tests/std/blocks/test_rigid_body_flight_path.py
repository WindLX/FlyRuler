"""两种刚体姿态表示的 NED 航迹角/航向角回归。"""

import numpy as np
import pytest
from fly_ruler_core import ModelSettings, OperationContext, runtime, targets
from fly_ruler_core import api as fr
from fly_ruler_core import compiler as compilation
from fly_ruler_core.model.description import VariableInfo
from fly_ruler_core.runtime.backend import NumpyArray
from fly_ruler_core.runtime.instance import RuntimeInstance
from fly_ruler_std.blocks.physics import (
    RigidBody6DOFConfig,
    RigidBody6DOFMatrix,
    RigidBody6DOFQuaternion,
)


@pytest.mark.parametrize("matrix", [False, True])
@pytest.mark.parametrize("backend", ["numpy", "casadi"])
def test_flight_path_uses_ned_velocity(matrix: bool, backend: str) -> None:
    @fr.system
    def Aircraft() -> None:
        cfg = RigidBody6DOFConfig(enable_geodetic_output=False)
        body = (
            RigidBody6DOFMatrix("body", cfg)
            if matrix
            else RigidBody6DOFQuaternion("body", cfg)
        )
        fr.math.zeros(3) >> body.force_body
        fr.math.zeros(3) >> body.moment_body
        fr.export(gamma=body.gamma, chi=body.chi, velocity_ned=body.velocity_ned)

    compiler_settings = ModelSettings()
    compiler_context = OperationContext()
    builder = Aircraft.build("Root")

    def verify[T](model: RuntimeInstance[T]) -> None:
        for pitch, yaw, velocity in [
            (0.2, 0.4, [100.0, 0.0, 0.0]),
            (-0.3, -1.0, [80.0, 0.0, 0.0]),
            (0.1, 0.7, [80.0, 10.0, -7.0]),
            (0.0, 0.0, [0.0, 0.0, 0.0]),
        ]:
            cp, sp, cy, sy = np.cos(pitch), np.sin(pitch), np.cos(yaw), np.sin(yaw)
            dcm = np.array(
                [[cp * cy, -sy, sp * cy], [cp * sy, cy, sp * sy], [-sp, 0.0, cp]]
            )
            states: dict[str | VariableInfo, NumpyArray] = {
                "Root.body::vel_body": np.array(velocity)
            }
            if matrix:
                states["Root.body::rotation_matrix"] = dcm
            else:
                states["Root.body::quat"] = np.array(
                    [
                        np.cos(pitch / 2) * np.cos(yaw / 2),
                        -np.sin(pitch / 2) * np.sin(yaw / 2),
                        np.sin(pitch / 2) * np.cos(yaw / 2),
                        np.cos(pitch / 2) * np.sin(yaw / 2),
                    ]
                )
            result = model.continuous_fn(
                0.0,
                model.x.build(states),
                model.xd.build(),
                model.u.build(),
                model.p.build(),
            )
            out = model.y.read(result.y, by="path")
            v = dcm @ velocity
            expected_gamma = np.arctan2(-v[2], np.sqrt(v[0] ** 2 + v[1] ** 2 + 1e-6))
            expected_chi = np.arctan2(v[1], v[0])
            np.testing.assert_allclose(
                model.to_numpy(out["Root::velocity_ned"]).reshape(-1), v, atol=1e-12
            )
            np.testing.assert_allclose(
                model.to_numpy(out["Root::gamma"]), expected_gamma, atol=1e-12
            )
            np.testing.assert_allclose(
                model.to_numpy(out["Root::chi"]), expected_chi, atol=1e-12
            )

    if backend == "numpy":
        verify(
            runtime.bind(
                compilation.compile(
                    compilation.prepare(
                        builder, settings=compiler_settings, context=compiler_context
                    ),
                    target=targets.numpy,
                    context=compiler_context,
                )
            )
        )
    else:
        verify(
            runtime.bind(
                compilation.compile(
                    compilation.prepare(
                        builder, settings=compiler_settings, context=compiler_context
                    ),
                    target=targets.casadi,
                    context=compiler_context,
                )
            )
        )
