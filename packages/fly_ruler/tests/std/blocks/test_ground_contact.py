from __future__ import annotations

import shutil
from pathlib import Path
from typing import cast

import casadi as ca
import fly_ruler_core as fr
import numpy as np
import pytest
from fly_ruler_core._core import PyCompiler
from fly_ruler_core.codegen import NativeCodegenSpec, codegen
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
) -> fr.CompiledModel:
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
    return fr.Compiler(fr.CompilerSpec(integrator="euler", dt=0.01)).compile(
        cast(fr.PyIrBuilder, GroundContact(cfg, name="Root"))
    )


def evaluate(
    model: fr.CompiledModel,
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
    return model.y.read(y, by="path")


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


@pytest.mark.parametrize("ground_down", [0.0, 12.5])
def test_ground_plane_parameter_path_and_layout_are_stable(ground_down: float) -> None:
    cfg = GroundContactConfig(
        ground_down=ground_down,
        contacts=[
            GroundContactPointConfig(
                name="nose",
                point_body=[1.0, 0.0, 1.0],
                normal_stiffness=1_000.0,
                normal_damping=100.0,
                max_normal_force=5_000.0,
            )
        ],
    )
    builder = cast(fr.PyIrBuilder, GroundContact(cfg, name="Root"))

    assert (
        "Root.params",
        "params",
        "_ground_plane_parameters",
    ) in builder.iter_blocks()
    plan = PyCompiler.compile_from_builder(builder)
    interface = plan.block_interface("Root.params")
    assert interface is not None
    assert interface.type_id == "Root.params"
    assert set(interface.params) == {"ground_down"}
    assert set(interface.outputs) == {"value"}
    assert plan.param_defaults == {"Root.params::ground_down": [ground_down]}
    assert plan.p_plan is not None
    assert plan.p_plan.names == ["ground_down"]
    assert plan.p_plan.refs[0].path == "Root.params::ground_down"
    assert plan.parameters_plan is not None
    assert plan.parameters_plan.total_size == 1
    metadata = plan.port_metadata("Root.params::value")
    assert metadata is not None
    assert metadata.dim == [1]
    assert metadata.unit == "m"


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
    np.testing.assert_allclose(static["Root::normal_forces"], [100.0])
    np.testing.assert_allclose(closing["Root::normal_forces"], [200.0])
    np.testing.assert_allclose(capped["Root::normal_forces"], [250.0])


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
    model = fr.Compiler(
        fr.CompilerSpec(
            backend=fr.backends.casadi,
            integrator="euler",
            dt=0.01,
            artifact_dir=tmp_path / "cache",
        )
    ).compile(cast(fr.PyIrBuilder, GroundContact(cfg, name="Root")))
    native = codegen(model, NativeCodegenSpec())
    t_symbol = ca.SX.sym("t")
    x_symbol = ca.SX.sym("x", model.module.n_x)
    xd_symbol = ca.SX.sym("xd", model.module.n_xd)
    u_symbol = ca.SX.sym("u", model.module.n_u)
    p_symbol = ca.SX.sym("p", model.module.n_p)
    expected_fn = ca.Function(
        "ground_contact_native_reference",
        [t_symbol, x_symbol, xd_symbol, u_symbol, p_symbol],
        [
            cast(ca.SX, output)
            for output in model.continuous_fn(
                t_symbol, x_symbol, xd_symbol, u_symbol, p_symbol
            )
        ],
    )
    x = model.to_numpy(model.x.build())
    xd = model.to_numpy(model.xd.build())
    u = model.to_numpy(
        model.u.build(
            {
                "Root::position": [0.0, 0.0, -0.9],
                "Root::velocity_body": [2.0, 1.0, 0.5],
                "Root::dcm": np.eye(3),
                "Root::omega_body": [0.0, 0.0, 0.1],
            }
        )
    )
    p = model.to_numpy(model.p.build())
    expected = expected_fn(0.0, x, xd, u, p)
    actual = native.continuous_fn(0.0, x, xd, u, p)
    for actual_value, expected_value in zip(actual, expected, strict=True):
        np.testing.assert_allclose(
            actual_value,
            np.asarray(expected_value, dtype=float).reshape(-1),
            rtol=1.0e-12,
            atol=1.0e-12,
        )
