"""fr_quad 地面、不确定度、风与传感器回归测试。"""

from __future__ import annotations

import importlib.util
import shutil
from collections.abc import Mapping
from typing import Literal, cast, overload

import fly_ruler_core as fr
import numpy as np
import pytest
from fly_ruler_core.api.types import ModelDeclaration
from fly_ruler_core.model.layout import VariableInfo
from fly_ruler_core.runtime.backend import JaxArray, NumpyArray
from fly_ruler_core.runtime.instance import CasadiModel, NativeModel, RuntimeInstance

from fr_quad import QuadSystem, build_initial_state, build_input
from fr_quad.config import QuadRotorConfig

DT = 0.005


@overload
def compile_model(config: QuadRotorConfig) -> RuntimeInstance[NumpyArray]: ...


@overload
def compile_model(
    config: QuadRotorConfig, backend: Literal["numpy"]
) -> RuntimeInstance[NumpyArray]: ...


@overload
def compile_model(
    config: QuadRotorConfig, backend: Literal["casadi"]
) -> CasadiModel: ...


@overload
def compile_model(
    config: QuadRotorConfig, backend: Literal["jax"]
) -> RuntimeInstance[JaxArray]: ...


def compile_model(
    config: QuadRotorConfig,
    backend: Literal["numpy", "casadi", "jax"] = "numpy",
) -> RuntimeInstance[NumpyArray] | CasadiModel | RuntimeInstance[JaxArray]:
    builder = QuadSystem.build("Root", config)
    if not isinstance(builder, ModelDeclaration):
        raise TypeError("expected top-level QuadSystem builder")
    compiler_settings = fr.ModelSettings(integrator="rk4", dt=DT)
    if backend == "numpy":
        return fr.runtime.bind(
            fr.compiler.compile(
                fr.compiler.prepare(builder, settings=compiler_settings),
                target=fr.targets.numpy,
            )
        )
    if backend == "casadi":
        return fr.runtime.bind(
            fr.compiler.compile(
                fr.compiler.prepare(builder, settings=compiler_settings),
                target=fr.targets.casadi,
            )
        )
    return fr.runtime.bind(
        fr.compiler.compile(
            fr.compiler.prepare(builder, settings=compiler_settings),
            target=fr.targets.jax,
        )
    )


def model_input[T](
    model: RuntimeInstance[T],
    *,
    motor: np.ndarray | None = None,
    wind: np.ndarray | None = None,
    noise: np.ndarray | None = None,
) -> T:
    return build_input(
        model,
        -np.ones(4) if motor is None else motor,
        wind_ned=wind,
        sensor_noise=noise,
    )


def with_parameter(
    model: RuntimeInstance[NumpyArray], path: str, value: np.ndarray
) -> np.ndarray:
    values = model.p.read(model.p.default(), by="path")
    values[path] = value
    typed = cast(Mapping[str | VariableInfo, NumpyArray], values)
    return np.asarray(model.p.build(typed), dtype=float)


def outputs(
    model: RuntimeInstance[NumpyArray],
    x: np.ndarray,
    u: np.ndarray,
    p: np.ndarray | None = None,
) -> tuple[np.ndarray, Mapping[str, NumpyArray]]:
    xdot, _xd, y, effects = model.continuous_fn(
        0.0,
        x,
        model.xd.build(),
        u,
        model.p.default() if p is None else p,
    )
    return np.asarray(xdot, dtype=float).reshape(-1), {
        **model.y.read(y, by="path"),
        **model.effects.read(effects, by="path"),
    }


@pytest.fixture(scope="module")
def config() -> QuadRotorConfig:
    return QuadRotorConfig()


@pytest.fixture(scope="module")
def model(config: QuadRotorConfig) -> RuntimeInstance[NumpyArray]:
    return compile_model(config)


def test_extended_layout_uses_complete_paths(
    model: RuntimeInstance[NumpyArray],
) -> None:
    assert model.u.keys == [
        "Root::motor_cmds",
        "Root::sensor_noise",
        "Root::wind_ned",
    ]
    assert "Root.mass::mass_unc" in model.p.keys
    assert "Root.mass::inertia_unc" in model.p.keys
    assert "Root.aero::thrust_unc" in model.p.keys
    assert "Root.aero::drag_unc" in model.p.keys
    assert "Root.aero::torque_unc" in model.p.keys
    assert model.n_x == 17
    assert model.n_u == 26
    assert model.n_p == 20


def test_static_ground_preload_balances_weight(
    model: RuntimeInstance[NumpyArray], config: QuadRotorConfig
) -> None:
    x = build_initial_state(model, config, motor_rpm=0.0)
    xdot, output = outputs(model, x, model_input(model))
    normal = np.asarray(output["Root::ground_normal_forces"], dtype=float)
    assert np.sum(normal) == pytest.approx(config.mass.mass * 9.80665, rel=1e-10)
    np.testing.assert_allclose(xdot[:12], np.zeros(12), atol=1e-10)
    np.testing.assert_allclose(
        output["Root::clean_y"][12:15], [0.0, 0.0, -9.80665], atol=1e-10
    )
    assert float(np.asarray(output["Root::ground_contact_count"])[0]) == 4.0


def test_airborne_vehicle_has_no_ground_force(
    model: RuntimeInstance[NumpyArray], config: QuadRotorConfig
) -> None:
    x = build_initial_state(model, config, altitude_agl_m=1.0, motor_rpm=0.0)
    _xdot, output = outputs(model, x, model_input(model))
    np.testing.assert_allclose(output["Root::ground_force_body"], np.zeros(3))
    np.testing.assert_allclose(output["Root::ground_normal_forces"], np.zeros(4))


def test_ground_friction_opposes_horizontal_motion(
    model: RuntimeInstance[NumpyArray], config: QuadRotorConfig
) -> None:
    x = build_initial_state(model, config, motor_rpm=0.0)
    values = model.x.read(x, by="path")
    values["Root.rb::vel_body"] = np.array([1.0, 0.0, 0.0])
    x = np.asarray(
        model.x.build(cast(Mapping[str | VariableInfo, NumpyArray], values)),
        dtype=float,
    )
    _xdot, output = outputs(model, x, model_input(model))
    assert float(np.asarray(output["Root::ground_force_body"])[0]) < 0.0


def test_tilted_contact_produces_restoring_roll_moment(
    model: RuntimeInstance[NumpyArray], config: QuadRotorConfig
) -> None:
    roll = 0.05
    x = build_initial_state(model, config, motor_rpm=0.0)
    values = model.x.read(x, by="path")
    values["Root.rb::quat"] = np.array(
        [np.cos(roll / 2.0), np.sin(roll / 2.0), 0.0, 0.0]
    )
    x = np.asarray(
        model.x.build(cast(Mapping[str | VariableInfo, NumpyArray], values)),
        dtype=float,
    )
    _xdot, output = outputs(model, x, model_input(model))
    assert float(np.asarray(output["Root::ground_moment_body"])[0]) < 0.0


def test_mass_and_aero_uncertainty_are_runtime_parameters(
    model: RuntimeInstance[NumpyArray], config: QuadRotorConfig
) -> None:
    x = build_initial_state(model, config, altitude_agl_m=1.0)
    u = model_input(model, motor=np.zeros(4))
    nominal_xdot, nominal = outputs(model, x, u)
    mass_p = with_parameter(model, "Root.mass::mass_unc", np.array([0.1]))
    _mass_xdot, mass_output = outputs(model, x, u, mass_p)
    assert float(np.asarray(mass_output["Root::mass"])[0]) == pytest.approx(
        config.mass.mass * 1.1
    )

    thrust_p = with_parameter(
        model, "Root.aero::thrust_unc", np.array([0.1, 0.0, 0.0, 0.0])
    )
    thrust_xdot, thrust_output = outputs(model, x, u, thrust_p)
    assert float(np.asarray(thrust_output["Root::clean_y"][12:15])[2]) < float(
        np.asarray(nominal["Root::clean_y"][12:15])[2]
    )
    nominal_derivatives = model.xdot.read(nominal_xdot, by="path")
    thrust_derivatives = model.xdot.read(thrust_xdot, by="path")
    assert not np.allclose(
        thrust_derivatives["Root.rb::omega_body"],
        nominal_derivatives["Root.rb::omega_body"],
    )

    torque_p = with_parameter(
        model, "Root.aero::torque_unc", np.array([0.1, 0.0, 0.0, 0.0])
    )
    torque_xdot, _torque_output = outputs(model, x, u, torque_p)
    torque_derivatives = model.xdot.read(torque_xdot, by="path")
    assert float(torque_derivatives["Root.rb::omega_body"][2]) != pytest.approx(
        float(nominal_derivatives["Root.rb::omega_body"][2])
    )


def test_inertia_and_drag_uncertainty_change_expected_dynamics(
    model: RuntimeInstance[NumpyArray], config: QuadRotorConfig
) -> None:
    x = build_initial_state(model, config, altitude_agl_m=1.0, motor_rpm=0.0)
    values = model.x.read(x, by="path")
    values["Root.rb::vel_body"] = np.array([5.0, 0.0, 0.0])
    values["Root.rb::omega_body"] = np.array([1.0, 0.5, 0.2])
    x = np.asarray(
        model.x.build(cast(Mapping[str | VariableInfo, NumpyArray], values)),
        dtype=float,
    )
    u = model_input(model)
    nominal_xdot, _nominal_output = outputs(model, x, u)
    inertia_p = with_parameter(
        model, "Root.mass::inertia_unc", np.array([0.2, 0.0, 0.0, 0.0, 0.0, 0.0])
    )
    inertia_xdot, _inertia_output = outputs(model, x, u, inertia_p)
    nominal_derivatives = model.xdot.read(nominal_xdot, by="path")
    inertia_derivatives = model.xdot.read(inertia_xdot, by="path")
    assert not np.allclose(
        inertia_derivatives["Root.rb::omega_body"],
        nominal_derivatives["Root.rb::omega_body"],
    )

    drag_p = with_parameter(model, "Root.aero::drag_unc", np.array([0.2, 0.0, 0.0]))
    drag_xdot, _drag_output = outputs(model, x, u, drag_p)
    drag_derivatives = model.xdot.read(drag_xdot, by="path")
    assert float(drag_derivatives["Root.rb::vel_body"][0]) < float(
        nominal_derivatives["Root.rb::vel_body"][0]
    )


def test_external_wind_uses_air_relative_velocity(
    model: RuntimeInstance[NumpyArray], config: QuadRotorConfig
) -> None:
    x = build_initial_state(model, config, altitude_agl_m=1.0, motor_rpm=0.0)
    values = model.x.read(x, by="path")
    values["Root.rb::vel_body"] = np.array([5.0, 0.0, 0.0])
    x = np.asarray(
        model.x.build(cast(Mapping[str | VariableInfo, NumpyArray], values)),
        dtype=float,
    )
    _xdot, output = outputs(
        model, x, model_input(model, wind=np.array([5.0, 0.0, 0.0]))
    )
    np.testing.assert_allclose(
        output["Root::air_velocity_body"], np.zeros(3), atol=1e-12
    )


def test_ned_wind_rotates_with_vehicle_yaw(
    model: RuntimeInstance[NumpyArray], config: QuadRotorConfig
) -> None:
    x = build_initial_state(model, config, altitude_agl_m=1.0, motor_rpm=0.0)
    values = model.x.read(x, by="path")
    yaw = np.pi / 2.0
    values["Root.rb::quat"] = np.array([np.cos(yaw / 2.0), 0.0, 0.0, np.sin(yaw / 2.0)])
    x = np.asarray(
        model.x.build(cast(Mapping[str | VariableInfo, NumpyArray], values)),
        dtype=float,
    )
    _xdot, output = outputs(
        model, x, model_input(model, wind=np.array([5.0, 0.0, 0.0]))
    )
    np.testing.assert_allclose(output["Root::wind_body"], [0.0, -5.0, 0.0], atol=1e-12)


def test_sensor_noise_uses_fixed_19_channel_layout(
    model: RuntimeInstance[NumpyArray], config: QuadRotorConfig
) -> None:
    x = build_initial_state(model, config, altitude_agl_m=1.0)
    standard_deviations = np.asarray(config.sensor_noise.flat_std())
    for index in range(19):
        noise = np.zeros(19)
        noise[index] = 1.0
        _xdot, output = outputs(model, x, model_input(model, noise=noise))
        delta = np.asarray(output["Root::y"], dtype=float) - np.asarray(
            output["Root::clean_y"], dtype=float
        )
        expected = np.zeros(19)
        expected[index] = standard_deviations[index]
        np.testing.assert_allclose(delta, expected, atol=1e-12)


def test_disabled_contact_matches_airborne_nominal(config: QuadRotorConfig) -> None:
    enabled_model = compile_model(config)
    disabled_config = config.model_copy(
        update={"ground": config.ground.model_copy(update={"enabled": False})}
    )
    disabled_model = compile_model(disabled_config)
    enabled_x = build_initial_state(
        enabled_model, config, altitude_agl_m=1.0, motor_rpm=0.0
    )
    disabled_x = np.asarray(enabled_x, dtype=float)
    enabled_xdot, enabled_output = outputs(
        enabled_model, enabled_x, model_input(enabled_model)
    )
    disabled_xdot, disabled_output = outputs(
        disabled_model, disabled_x, model_input(disabled_model)
    )
    np.testing.assert_allclose(disabled_xdot, enabled_xdot, atol=1e-12)
    for key in ("Root::clean_y", "Root::y"):
        np.testing.assert_allclose(
            disabled_output[key], enabled_output[key], atol=1e-12
        )
    np.testing.assert_allclose(disabled_output["Root::ground_force_body"], np.zeros(3))


def test_short_drop_contacts_and_remains_bounded(config: QuadRotorConfig) -> None:
    model = compile_model(config)
    x = build_initial_state(model, config, altitude_agl_m=1.0, motor_rpm=0.0)
    xd = model.xd.build()
    u = model_input(model)
    p = model.p.default()
    max_penetration = 0.0
    for step in range(600):
        x, xd, y, effects = model.discrete_fn(step * DT, x, xd, u, p)
        output = model.effects.read(effects, by="path")
        max_penetration = max(
            max_penetration,
            float(np.max(np.asarray(output["Root::ground_penetrations"], dtype=float))),
        )
    assert max_penetration < 0.15
    assert np.all(np.isfinite(np.asarray(x, dtype=float)))
    final = model.y.read(y, by="path")
    assert abs(float(np.asarray(final["Root::clean_y"][3:6])[2])) < 0.2


@pytest.mark.parametrize("backend_name", ["casadi", "jax", "native"])
def test_numpy_casadi_jax_native_match_extended_dynamics(
    config: QuadRotorConfig, backend_name: str
) -> None:
    if backend_name != "native" and importlib.util.find_spec(backend_name) is None:
        pytest.skip(f"{backend_name} is not installed")
    reference = compile_model(config)
    candidate: (
        RuntimeInstance[NumpyArray]
        | NativeModel
        | CasadiModel
        | RuntimeInstance[JaxArray]
    )
    if backend_name == "native":
        if shutil.which("cmake") is None:
            pytest.skip("cmake is not installed")
        candidate = fr.runtime.bind(
            fr.compiler.compile(reference.program, target=fr.targets.NativeTarget())
        )
    elif backend_name == "casadi":
        candidate = compile_model(config, "casadi")
    elif backend_name == "jax":
        candidate = compile_model(config, "jax")
    else:
        raise ValueError(f"unsupported backend: {backend_name}")
    noise = np.linspace(-1.0, 1.0, 19)
    wind = np.array([2.0, -1.0, 0.5])

    def evaluate[ArrayT](
        current: RuntimeInstance[ArrayT],
    ) -> tuple[np.ndarray, np.ndarray]:
        x = build_initial_state(current, config, motor_rpm=0.0)
        u = model_input(current, wind=wind, noise=noise)
        xd = current.xd.build()
        p = current.p.default()
        xdot, _xd, y, _effects = current.continuous_fn(0.0, x, xd, u, p)
        xdot_array = np.asarray(xdot, dtype=float).reshape(-1)
        y_array = np.asarray(y, dtype=float).reshape(-1)
        return xdot_array, y_array

    ref_xdot, ref_y = evaluate(reference)
    candidate_xdot, candidate_y = evaluate(candidate)
    np.testing.assert_allclose(candidate_xdot, ref_xdot, rtol=1e-9, atol=1e-10)
    np.testing.assert_allclose(candidate_y, ref_y, rtol=1e-9, atol=1e-10)
