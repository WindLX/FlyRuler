from __future__ import annotations

import shutil
from pathlib import Path
from typing import cast

import casadi as ca
import numpy as np
import pytest
from fly_ruler_core import ModelSettings, OperationContext, runtime, targets
from fly_ruler_core import compiler as compilation
from fly_ruler_core.api.types import ModelDeclaration
from fly_ruler_core.runtime.instance import RuntimeInstance
from fly_ruler_std.blocks.physics import (
    GroundContact,
    GroundContactConfig,
    GroundContactPointConfig,
    solve_static_ground_pose,
)


def compile_ground(
    *,
    point: list[float] | None = None,
    stiffness: float = 1_000.0,
    damping: float = 100.0,
    max_force: float = 5_000.0,
) -> RuntimeInstance:
    cfg = GroundContactConfig(
        enabled=True,
        contacts=[
            GroundContactPointConfig(
                name="nose",
                point_body=point or [1.0, 0.0, 1.0],
                normal_stiffness=stiffness,
                normal_damping=damping,
                max_normal_force=max_force,
            )
        ],
    )
    model_program = compilation.prepare(
        cast(ModelDeclaration, GroundContact.build("Root", cfg)),
        settings=ModelSettings(integrator="euler", dt=0.01),
    )
    model_target = compilation.compile(model_program, target=targets.casadi)
    return runtime.bind(model_target)


def evaluate(
    model: RuntimeInstance,
    *,
    position_down: float,
    velocity_body: np.ndarray | None = None,
    omega_body: np.ndarray | None = None,
) -> dict[str, np.ndarray]:
    u = model.u.build(
        {
            "Root::position": np.array([0.0, 0.0, position_down]),
            "Root::velocity_body": np.zeros(3)
            if velocity_body is None
            else velocity_body,
            "Root::dcm": np.eye(3),
            "Root::omega_body": np.zeros(3) if omega_body is None else omega_body,
        }
    )
    _, _, y, _ = model.continuous_fn(
        0.0, model.x.build(), model.xd.build(), u, model.p.build()
    )
    return {
        path: model.to_numpy(value)
        for path, value in model.y.read(y, by="path").items()
    }


def test_ground_config_rejects_invalid_wheels() -> None:
    with pytest.raises(ValueError, match="unique"):
        GroundContactConfig(
            contacts=[
                GroundContactPointConfig(
                    name="wheel",
                    point_body=[0.0, 0.0, 1.0],
                    normal_stiffness=1.0,
                    normal_damping=0.0,
                    max_normal_force=1.0,
                ),
                GroundContactPointConfig(
                    name="wheel",
                    point_body=[0.0, 0.0, 1.0],
                    normal_stiffness=1.0,
                    normal_damping=0.0,
                    max_normal_force=1.0,
                ),
            ]
        )


def test_airborne_wheel_has_no_contact_load() -> None:
    outputs = evaluate(compile_ground(), position_down=-2.0)
    np.testing.assert_allclose(outputs["Root::force_body"], 0.0)
    np.testing.assert_allclose(outputs["Root::normal_forces"], 0.0)
    np.testing.assert_allclose(outputs["Root::contact_count"], 0.0)


def test_spring_closing_damping_and_force_cap() -> None:
    model = compile_ground(max_force=250.0)
    static = evaluate(model, position_down=-0.9)
    closing = evaluate(
        model,
        position_down=-0.9,
        velocity_body=np.array([0.0, 0.0, 1.0]),
    )
    capped = evaluate(model, position_down=0.0)
    np.testing.assert_allclose(static["Root::normal_forces"].reshape(-1), [100.0])
    np.testing.assert_allclose(closing["Root::normal_forces"].reshape(-1), [200.0])
    np.testing.assert_allclose(capped["Root::normal_forces"].reshape(-1), [250.0])


def test_rolling_resistance_is_smaller_than_lateral_friction() -> None:
    model = compile_ground()
    longitudinal = evaluate(
        model,
        position_down=-0.9,
        velocity_body=np.array([10.0, 0.0, 0.0]),
    )
    lateral = evaluate(
        model,
        position_down=-0.9,
        velocity_body=np.array([0.0, 10.0, 0.0]),
    )
    assert longitudinal["Root::longitudinal_forces"][0] < 0.0
    assert lateral["Root::lateral_forces"][0] < 0.0
    assert abs(lateral["Root::lateral_forces"][0]) > 20.0 * abs(
        longitudinal["Root::longitudinal_forces"][0]
    )


def test_offset_wheel_generates_pitch_moment_and_zero_speed_is_finite() -> None:
    outputs = evaluate(compile_ground(), position_down=-0.9)
    assert outputs["Root::moment_body"][1] > 0.0
    assert np.isfinite(np.concatenate(list(outputs.values()))).all()


def test_static_pose_solver_balances_three_wheel_support() -> None:
    cfg = GroundContactConfig(
        enabled=True,
        contacts=[
            GroundContactPointConfig(
                name="nose",
                point_body=[2.0, 0.0, 1.0],
                normal_stiffness=4_000.0,
                normal_damping=100.0,
                max_normal_force=10_000.0,
            ),
            GroundContactPointConfig(
                name="main_left",
                point_body=[-1.0, -1.0, 1.0],
                normal_stiffness=4_000.0,
                normal_damping=100.0,
                max_normal_force=10_000.0,
            ),
            GroundContactPointConfig(
                name="main_right",
                point_body=[-1.0, 1.0, 1.0],
                normal_stiffness=4_000.0,
                normal_damping=100.0,
                max_normal_force=10_000.0,
            ),
        ],
    )
    down, roll, pitch = solve_static_ground_pose(cfg, 3_000.0)
    assert down == pytest.approx(-0.75)
    assert roll == pytest.approx(0.0, abs=1.0e-12)
    assert pitch == pytest.approx(0.0, abs=1.0e-12)


def test_static_pose_solver_balances_four_contact_support() -> None:
    cfg = GroundContactConfig(
        enabled=True,
        contacts=[
            GroundContactPointConfig(
                name=f"point_{index}",
                point_body=[x, y, 0.5],
                normal_stiffness=2_000.0,
                normal_damping=50.0,
                rolling_resistance_coefficient=0.4,
                lateral_friction_coefficient=0.4,
                max_normal_force=5_000.0,
            )
            for index, (x, y) in enumerate(
                [(1.0, 1.0), (-1.0, 1.0), (1.0, -1.0), (-1.0, -1.0)]
            )
        ],
    )
    down, roll, pitch = solve_static_ground_pose(cfg, 2_000.0)
    assert down == pytest.approx(-0.25)
    assert roll == pytest.approx(0.0, abs=1.0e-12)
    assert pitch == pytest.approx(0.0, abs=1.0e-12)


@pytest.mark.skipif(shutil.which("cmake") is None, reason="cmake is not installed")
def test_ground_contact_native_matches_casadi(tmp_path: Path) -> None:
    cfg = GroundContactConfig(
        enabled=True,
        contacts=[
            GroundContactPointConfig(
                name="wheel",
                point_body=[1.0, 0.0, 1.0],
                normal_stiffness=1_000.0,
                normal_damping=100.0,
                max_normal_force=5_000.0,
            )
        ],
    )
    model_program = compilation.prepare(
        cast(ModelDeclaration, GroundContact.build("Root", cfg)),
        settings=ModelSettings(integrator="euler", dt=0.01),
        context=OperationContext(store=tmp_path / "cache"),
    )
    model_target = compilation.compile(
        model_program,
        target=targets.casadi,
        context=OperationContext(store=tmp_path / "cache"),
    )
    model = runtime.bind(model_target)
    native_target = compilation.compile(model.program, target=targets.NativeTarget())
    native = runtime.bind(native_target)
    t_symbol = ca.SX.sym("t")
    x_symbol = ca.SX.sym("x", model.n_x)
    xd_symbol = ca.SX.sym("xd", model.n_xd)
    u_symbol = ca.SX.sym("u", model.n_u)
    p_symbol = ca.SX.sym("p", model.n_p)
    expected_fn = ca.Function(
        "ground_contact_native_reference",
        [t_symbol, x_symbol, xd_symbol, u_symbol, p_symbol],
        list(model.sx.continuous_fn(t_symbol, x_symbol, xd_symbol, u_symbol, p_symbol)),
    )
    x = native.x.build()
    xd = native.xd.build()
    u = native.u.build(
        {
            "Root::position": [0.0, 0.0, -0.9],
            "Root::velocity_body": [2.0, 1.0, 0.5],
            "Root::dcm": np.eye(3),
            "Root::omega_body": [0.0, 0.0, 0.1],
        }
    )
    p = native.p.build()
    expected = expected_fn(0.0, x, xd, u, p)
    actual = native.continuous_fn(0.0, x, xd, u, p)
    for actual_value, expected_value in zip(actual, expected, strict=True):
        np.testing.assert_allclose(
            actual_value,
            np.asarray(expected_value, dtype=float).reshape(-1),
            rtol=1.0e-12,
            atol=1.0e-12,
        )
