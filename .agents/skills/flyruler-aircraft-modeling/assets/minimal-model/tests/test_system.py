"""顶层系统、数值后端和记录时序测试。"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from fly_ruler_core import ModelSettings, compiler, runtime, targets
from fly_ruler_core.runtime import NumpyArray, RuntimeInstance
from fly_ruler_std.runtime.record import Loader, Recorder

from __MODEL_PACKAGE__ import AircraftSystem, init, read_observation
from __MODEL_PACKAGE__.config import AircraftConfig


def _compile(cfg: AircraftConfig) -> RuntimeInstance[NumpyArray]:
    builder = AircraftSystem.build("Root", cfg)
    program = compiler.prepare(
        builder, settings=ModelSettings(integrator="euler", dt=0.01)
    )
    return runtime.bind(compiler.compile(program, target=targets.numpy))


def test_system_compiles_and_uses_path_keyed_initial_state() -> None:
    model = _compile(AircraftConfig())
    x0 = init(model)[0]

    assert x0.shape == (14,)
    assert "Root.eom::quat" in model.x.keys
    assert "Root::throttle" in model.u.keys


def test_zero_throttle_accelerates_down_in_ned() -> None:
    model = _compile(AircraftConfig())
    result = model.discrete_fn(
        0.0,
        init(model)[0],
        model.xd.build(),
        model.u.build({"Root::throttle": np.zeros(1)}),
        model.p.default(),
    )

    next_state = model.x.read(result.x_next, by="path")
    assert next_state["Root.eom::vel_body"][2] > 0.0


def test_recorder_loader_keeps_step_end_state_time_and_returned_output(
    tmp_path: Path,
) -> None:
    model = _compile(AircraftConfig())
    x = init(model)[0]
    xd = model.xd.build()
    u = model.u.build({"Root::throttle": np.zeros(1)})
    p = model.p.default()
    recorder = Recorder(model, output_dir=tmp_path)

    for step in range(2):
        time = step * model.dt
        result = model.discrete_fn(time, x, xd, u, p)
        x, xd = result.x_next, result.xd_next
        recorder.record(
            step=step + 1,
            time=time + model.dt,
            x=model.to_numpy(x),
            xd=model.to_numpy(xd),
            y=model.to_numpy(result.y),
            u=model.to_numpy(u),
            p=model.to_numpy(p),
            effect=model.to_numpy(result.effects),
        )

    recorder.save("simulation")
    loader = Loader(tmp_path, filename="simulation", model=model)
    np.testing.assert_array_equal(
        loader.get_dataframe()["time"].to_numpy(),
        np.array([model.dt, 2.0 * model.dt]),
    )
    recorded_state = loader.get_x("Root.eom::vel_body")
    recorded_output = loader.get_y("Root::y")[:, 3:6]
    assert recorded_state[0, 2] > 0.0
    assert recorded_output[0, 2] > 0.0
    np.testing.assert_allclose(recorded_output[0], recorded_state[0], atol=1e-12)


def test_numpy_and_casadi_short_trajectories_agree() -> None:
    cfg = AircraftConfig()
    source = AircraftSystem.build("Root", cfg)
    program = compiler.prepare(
        source, settings=ModelSettings(integrator="rk4", dt=0.01)
    )
    numpy_model = runtime.bind(compiler.compile(program, target=targets.numpy))
    casadi_model = runtime.bind(compiler.compile(program, target=targets.casadi))
    numpy_x = init(numpy_model)[0]
    numpy_xd = numpy_model.xd.build()
    numpy_u = numpy_model.u.build({"Root::throttle": [0.5]})
    numpy_p = numpy_model.p.default()
    casadi_x = init(casadi_model)[0]
    casadi_xd = casadi_model.xd.build()
    casadi_u = casadi_model.u.build({"Root::throttle": [0.5]})
    casadi_p = casadi_model.p.default()

    for step in range(10):
        time = step * numpy_model.dt
        numpy_result = numpy_model.discrete_fn(
            time, numpy_x, numpy_xd, numpy_u, numpy_p
        )
        casadi_result = casadi_model.discrete_fn(
            time, casadi_x, casadi_xd, casadi_u, casadi_p
        )
        np.testing.assert_allclose(
            numpy_model.to_numpy(numpy_result.x_next).reshape(-1),
            casadi_model.to_numpy(casadi_result.x_next).reshape(-1),
            atol=1e-12,
            rtol=0.0,
        )
        np.testing.assert_allclose(
            numpy_model.to_numpy(numpy_result.y).reshape(-1),
            casadi_model.to_numpy(casadi_result.y).reshape(-1),
            atol=1e-12,
            rtol=0.0,
        )
        numpy_x, numpy_xd = numpy_result.x_next, numpy_result.xd_next
        casadi_x, casadi_xd = casadi_result.x_next, casadi_result.xd_next


def test_rotated_body_gravity_stays_ned_down() -> None:
    model = _compile(AircraftConfig())
    half = float(np.sqrt(0.5))
    x, xd, u, p = init(model, quaternion=(half, half, 0.0, 0.0))
    result = model.discrete_fn(0.0, x, xd, u, p)
    observed = read_observation(model, result.y)
    np.testing.assert_allclose(
        observed.velocity_ned_mps, [0.0, 0.0, 0.0980665], atol=1e-12
    )
    np.testing.assert_allclose(np.linalg.norm(observed.quaternion), 1.0, atol=1e-12)


def test_runtime_mass_is_shared_by_gravity_and_rigid_body() -> None:
    model = _compile(AircraftConfig())
    x, xd, _, _ = init(model, thrust_fraction=1.0)
    u = model.u.build({"Root::throttle": [1.0]})
    p = model.p.build({"Root.mass::mass_kg": [2.0]})
    result = model.discrete_fn(0.0, x, xd, u, p)
    observation = read_observation(model, result.y)
    np.testing.assert_allclose(
        observation.velocity_ned_mps, [0.1, 0, 0.0980665], atol=1e-12
    )
