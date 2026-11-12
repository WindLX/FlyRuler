from __future__ import annotations

from collections.abc import Mapping
from typing import Any, cast

import numpy as np
import pytest
from fly_ruler_core import ModelSettings, compiler, runtime, targets
from fly_ruler_core import api as fr
from fly_ruler_core._core import PyCompiler
from fly_ruler_core.api.types import ModelDeclaration, SubsystemHandle
from fly_ruler_core.model.description import VariableInfo
from fly_ruler_core.runtime.instance import RuntimeInstance
from fly_ruler_std.libs.units import Force, Pressure

from fr_f16 import (
    F16Config,
    F16PlantConstants,
    F16SensorNoiseConfig,
    F16System,
    build_ground_initial_state,
    build_initial_state,
    build_input,
)


def _compile(cfg: F16Config) -> RuntimeInstance:
    builder = F16System.build("Root", cfg)
    assert isinstance(builder, ModelDeclaration)
    return runtime.bind(
        compiler.compile(
            compiler.prepare(
                builder, settings=ModelSettings(integrator="euler", dt=0.01)
            ),
            target=targets.numpy,
        )
    )


@pytest.fixture(scope="module")
def default_model() -> RuntimeInstance:
    """共享编译结果；每个测试仍独立构建状态、输入和运行参数。"""
    return _compile(F16Config.default())


@pytest.fixture(scope="module")
def ground_model() -> RuntimeInstance:
    return _compile(F16Config.default(enable_ground=True))


def test_compiles_with_numpy(default_model: RuntimeInstance) -> None:
    model = default_model
    assert model.n_x == 27
    assert model.n_xdot == 26
    assert model.n_u == 31
    assert model.n_p == 19
    assert model.n_y == 133
    assert model.u.keys == ["Root::d", "Root::n", "Root::u"]
    assert "Root.wind.dryden::u_gw" in model.x.keys
    assert "Root.wind.params::wind_direction" in model.p.keys
    assert "Root.mass::mass_unc" in model.p.keys
    assert "Root.aero::coefficient_unc" in model.p.keys
    assert "Root.propulsion::thrust_unc" in model.p.keys


def test_system_level_control_effectiveness_query_resolves_through_plant() -> None:
    cfg = F16Config.default()

    @fr.system
    def ControlledPlant() -> None:
        command = fr.input("u", (4,))
        disturbance = fr.input("d", (4,))
        noise = fr.input("n", (23,))
        plant = cast(SubsystemHandle, F16System("plant", cfg))
        command >> plant.u
        disturbance >> plant.d
        noise >> plant.n
        effectiveness = fr.jacobian(
            output=plant.moment_aero,
            wrt=plant.control_actual,
            name="control_effectiveness",
        )
        fr.export(control_effectiveness=effectiveness)

    builder = ControlledPlant.build("ControlledPlant")
    plan = PyCompiler.compile_from_ir((builder).ir)
    assert len(plan.jacobian_plans) == 1
    query = plan.jacobian_plans[0]
    assert query.output_path == "Root.plant::moment_aero"
    assert query.wrt_path == "Root.plant::control_actual"
    assert query.output_shape == [3]
    assert query.wrt_shape == [4]


def test_configuration_rejects_invalid_inertia_and_noise_shapes() -> None:
    with pytest.raises(ValueError, match="positive definite"):
        F16PlantConstants(inertia=[[1.0, 0.0, 0.0], [0.0, -1.0, 0.0], [0.0, 0.0, 1.0]])
    with pytest.raises(ValueError, match="3 finite"):
        F16SensorNoiseConfig(position_std=[0.1, 0.2])


def test_initial_state_layout(default_model: RuntimeInstance) -> None:
    cfg = F16Config.default()
    model = default_model
    x0 = build_initial_state(model, cfg)
    paths = model.x.read(x0, by="path")
    np.testing.assert_allclose(paths["Root.eom::pos_ned"], cfg.initial.pos_ned)
    np.testing.assert_allclose(paths["Root.eom::vel_body"], cfg.initial.vel_body)
    np.testing.assert_allclose(paths["Root.eom::quat"], cfg.initial.quat)
    np.testing.assert_allclose(paths["Root.eom::omega_body"], cfg.initial.omega_body)
    np.testing.assert_allclose(paths["Root.actuator::position"], cfg.initial.control)
    for path in (
        "Root.wind.dryden::u_gw",
        "Root.wind.dryden::v_gw",
        "Root.wind.dryden::w_gw",
        "Root.wind.dryden::p_gw",
        "Root.wind.dryden::q_gw",
        "Root.wind.dryden::r_gw",
    ):
        np.testing.assert_allclose(paths[path], 0.0)
    assert 0.0 <= paths["Root.lef::lef"][0] <= np.deg2rad(25.0)


def test_continuous_outputs_are_finite(default_model: RuntimeInstance) -> None:
    cfg = F16Config.default()
    model = default_model
    x0 = build_initial_state(model, cfg)
    u0 = build_input(model, cfg.initial.control)
    xdot, _, y, _ = model.continuous_fn(
        0.0, x0, model.xd.build(), u0, model.p.default()
    )
    outputs = model.y.read(y, by="path")
    assert np.all(np.isfinite(xdot))
    assert np.all(np.isfinite(outputs["Root::force_aero"]))
    assert np.all(np.isfinite(outputs["Root::moment_aero"]))
    assert np.all(np.isfinite(outputs["Root::coefficients"]))
    assert outputs["Root::qbar_pa"][0] > 0.0


def test_matches_pyf16_initial_airdata_and_coefficients(
    default_model: RuntimeInstance,
) -> None:
    cfg = F16Config.default()
    model = default_model
    x0 = build_initial_state(model, cfg)
    u0 = build_input(model, cfg.initial.control)
    _xdot, _, y, _ = model.continuous_fn(
        0.0, x0, model.xd.build(), u0, model.p.default()
    )
    outputs = model.y.read(y, by="path")

    np.testing.assert_allclose(
        outputs["Root::coefficients"],
        np.array(
            [
                -2.02952270e-02,
                -9.97511489e-02,
                -1.27973837e-02,
                -3.11613053e-04,
                -9.17982898e-05,
                -1.99668198e-04,
            ]
        ),
        rtol=1e-7,
        atol=1e-9,
    )
    np.testing.assert_allclose(outputs["Root::mach"], [0.4643594529053124], rtol=1e-8)
    np.testing.assert_allclose(
        outputs["Root::qbar_pa"],
        [219.7245151939125 * Pressure.PSF_TO_PA],
        rtol=1e-8,
    )

    qbar_s = outputs["Root::qbar_pa"][0] * cfg.constants.s
    expected_force = np.array(
        [
            outputs["Root::coefficients"][0] * qbar_s,
            outputs["Root::coefficients"][3] * qbar_s,
            outputs["Root::coefficients"][1] * qbar_s,
        ]
    )
    expected_moment = np.array(
        [
            outputs["Root::coefficients"][5] * qbar_s * cfg.constants.b,
            outputs["Root::coefficients"][2] * qbar_s * cfg.constants.c_bar,
            outputs["Root::coefficients"][4] * qbar_s * cfg.constants.b,
        ]
    )
    np.testing.assert_allclose(outputs["Root::force_aero"], expected_force, rtol=1e-12)
    np.testing.assert_allclose(
        outputs["Root::moment_aero"], expected_moment, rtol=1e-12
    )
    np.testing.assert_allclose(
        outputs["Root::thrust_force"], [Force.lbf_to_n(1000.0), 0.0, 0.0]
    )


def test_atmos76_airdata_option() -> None:
    cfg = F16Config.default()
    cfg.atmosphere = "atmos76"
    model = _compile(cfg)
    x0 = build_initial_state(model, cfg)
    u0 = build_input(model, cfg.initial.control)
    _xdot, _, y, _ = model.continuous_fn(
        0.0, x0, model.xd.build(), u0, model.p.default()
    )
    outputs = model.y.read(y, by="path")

    np.testing.assert_allclose(outputs["Root::mach"], [0.4640782658843442], rtol=1e-8)
    np.testing.assert_allclose(
        outputs["Root::qbar_pa"], [10507.021980858408], rtol=1e-8
    )
    assert np.all(np.isfinite(outputs["Root::force_aero"]))
    assert outputs["Root::qbar_pa"][0] > 0.0


def test_nonzero_quaternion_euler_output() -> None:
    cfg = F16Config.default()
    cfg.initial.euler[:] = [0.1, -0.05, 0.2]
    model = _compile(cfg)
    x0 = build_initial_state(model, cfg)
    u0 = build_input(model, cfg.initial.control)
    _xdot, _, y, _ = model.continuous_fn(
        0.0, x0, model.xd.build(), u0, model.p.default()
    )
    outputs = model.y.read(y, by="path")
    np.testing.assert_allclose(outputs["Root::euler"], cfg.initial.euler, atol=1e-12)


def test_discrete_step_smoke(default_model: RuntimeInstance) -> None:
    cfg = F16Config.default()
    model = default_model
    x0 = build_initial_state(model, cfg)
    u0 = build_input(model, cfg.initial.control)
    x, xd, y, effects = model.discrete_fn(
        0.0, x0, model.xd.build(), u0, model.p.default()
    )
    y = model.y.read(y, by="path")
    assert y["Root::mach"][0] > 0.0


def test_sensor_noise_changes_measurement_only(default_model: RuntimeInstance) -> None:
    cfg = F16Config.default()
    model = default_model
    x = build_initial_state(model, cfg)
    noise = np.linspace(-1.0, 1.0, 23)
    u = build_input(model, cfg.initial.control, sensor_noise=noise)
    _xdot, _, y, _ = model.continuous_fn(0.0, x, model.xd.build(), u, model.p.default())
    outputs = model.y.read(y, by="path")
    np.testing.assert_allclose(
        outputs["Root::y"] - outputs["Root::clean_y"],
        noise * np.asarray(cfg.sensor_noise.flat_std()),
    )


def test_wind_and_dryden_use_air_relative_motion(
    default_model: RuntimeInstance,
) -> None:
    cfg = F16Config.default()
    model = default_model
    x = build_initial_state(model, cfg)
    nominal_u = build_input(model, cfg.initial.control)
    _, _, nominal_y, _ = model.continuous_fn(
        0.0, x, model.xd.build(), nominal_u, model.p.default()
    )
    parameters = model.p.read(model.p.default(), by="path")
    parameters["Root.wind.params::wind_speed"] = np.array([20.0])
    parameters["Root.wind.params::wind_direction"] = np.array([0.0])
    wind_p = model.p.build(cast(Mapping[str | VariableInfo, Any], parameters))
    _, _, wind_y, _ = model.continuous_fn(0.0, x, model.xd.build(), nominal_u, wind_p)
    nominal = model.y.read(nominal_y, by="path")
    windy = model.y.read(wind_y, by="path")
    assert windy["Root::tas"][0] > nominal["Root::tas"][0]
    assert np.linalg.norm(windy["Root::wind_steady"]) > 0.0

    parameters["Root.wind.params::turbulence_level"] = np.array([3.0])
    turbulent_p = model.p.build(cast(Mapping[str | VariableInfo, Any], parameters))
    turbulent_u = build_input(
        model,
        cfg.initial.control,
        dryden_noise=np.array([0.4, -0.2, 0.3, -0.1]),
    )
    x_next, _, _, _ = model.discrete_fn(
        0.0, x, model.xd.build(), turbulent_u, turbulent_p
    )
    _, _, gust_y, _ = model.continuous_fn(
        0.01, x_next, model.xd.build(), turbulent_u, turbulent_p
    )
    assert np.linalg.norm(model.y.read(gust_y, by="path")["Root::wind_gust"]) > 0.0


def test_runtime_uncertainty_changes_owned_quantities(
    default_model: RuntimeInstance,
) -> None:
    cfg = F16Config.default()
    model = default_model
    x = build_initial_state(model, cfg)
    u = build_input(model, cfg.initial.control)
    _, _, nominal_y, _ = model.continuous_fn(
        0.0, x, model.xd.build(), u, model.p.default()
    )
    nominal = model.y.read(nominal_y, by="path")
    parameters = model.p.read(model.p.default(), by="path")
    parameters["Root.mass::mass_unc"] = np.array([0.1])
    parameters["Root.mass::inertia_unc"] = np.array([0.1, 0.0, 0.0, 0.0, 0.0, 0.0])
    parameters["Root.aero::coefficient_unc"] = np.array([0.1, 0.0, 0.0, 0.0, 0.0, 0.0])
    parameters["Root.propulsion::thrust_unc"] = np.array([0.1])
    uncertain_p = model.p.build(cast(Mapping[str | VariableInfo, Any], parameters))
    _, _, uncertain_y, _ = model.continuous_fn(0.0, x, model.xd.build(), u, uncertain_p)
    uncertain = model.y.read(uncertain_y, by="path")
    assert uncertain["Root::mass"][0] == pytest.approx(cfg.constants.mass * 1.1)
    assert uncertain["Root::inertia"][0, 0] == pytest.approx(
        cfg.constants.inertia[0][0] * 1.1
    )
    assert uncertain["Root::coefficients"][0] == pytest.approx(
        nominal["Root::coefficients"][0] * 1.1
    )
    assert uncertain["Root::thrust_force"][0] == pytest.approx(
        nominal["Root::thrust_force"][0] * 1.1
    )


def test_optional_ground_contact_layout_and_static_support(
    ground_model: RuntimeInstance,
) -> None:
    cfg = F16Config.default(enable_ground=True)
    model = ground_model
    assert model.n_x == 27
    assert model.n_u == 31
    assert model.n_p == 20
    assert "Root.ground.params::ground_down" in model.p.keys
    assert "Root::ground_normal_forces" in model.y.keys

    x = build_ground_initial_state(model, cfg)
    u = build_input(model, [0.0, 0.0, 0.0, 0.0])
    _, _, y, _ = model.continuous_fn(0.0, x, model.xd.build(), u, model.p.build())
    outputs = model.y.read(y, by="path")
    np.testing.assert_allclose(
        np.sum(outputs["Root::ground_normal_forces"]),
        cfg.constants.mass * 9.80665,
        rtol=1.0e-10,
    )
    np.testing.assert_allclose(
        outputs["Root::ground_moment_body"][:2], 0.0, atol=1.0e-5
    )
    np.testing.assert_allclose(outputs["Root::ground_contact_count"], [3.0])

    airborne_x = build_ground_initial_state(
        model,
        cfg,
        forward_speed_mps=70.0,
        altitude_agl_m=1.0,
        sink_rate_mps=1.5,
    )
    _, _, airborne_y, _ = model.continuous_fn(
        0.0, airborne_x, model.xd.build(), u, model.p.build()
    )
    airborne = model.y.read(airborne_y, by="path")
    np.testing.assert_allclose(airborne["Root::ground_normal_forces"], 0.0)
    np.testing.assert_allclose(airborne["Root::ground_contact_count"], [0.0])
    np.testing.assert_allclose(
        airborne["Root::vel_ned"], [70.0, 0.0, 1.5], atol=1.0e-12
    )


def test_ground_touchdown_short_trajectory_is_finite(
    ground_model: RuntimeInstance,
) -> None:
    cfg = F16Config.default(enable_ground=True)
    model = ground_model
    x = build_ground_initial_state(
        model,
        cfg,
        forward_speed_mps=70.0,
        altitude_agl_m=0.05,
        sink_rate_mps=1.5,
    )
    xd = model.xd.build()
    u = build_input(model, [0.0, 0.0, 0.0, 0.0])
    p = model.p.build()
    saw_contact = False
    for step in range(50):
        x, xd, y, _effects = model.discrete_fn(step * 0.01, x, xd, u, p)
        outputs = model.y.read(y, by="path")
        saw_contact = saw_contact or outputs["Root::ground_contact_count"][0] > 0.0
    assert saw_contact
    assert np.all(np.isfinite(np.asarray(x, dtype=float)))
    state = model.x.read(np.asarray(x, dtype=float), by="path")
    np.testing.assert_allclose(
        np.linalg.norm(state["Root.eom::quat"]), 1.0, atol=1.0e-10
    )
