from __future__ import annotations

from typing import Literal, cast

import numpy as np
import pytest
from fly_ruler_core import ModelSettings, OperationContext, runtime, targets
from fly_ruler_core import api as fr
from fly_ruler_core import compiler as compilation
from fly_ruler_core.api.types import ModelDeclaration
from fly_ruler_core.runtime.instance import RuntimeInstance
from fly_ruler_std.blocks.actuator import SimpleActuator, SimpleActuatorConfig
from fly_ruler_std.blocks.continous import StateSpace, StateSpaceConfig
from fly_ruler_std.blocks.discrete import Delay, DelayConfig, Memory, MemoryConfig
from fly_ruler_std.blocks.physics import (
    ConstantGravity,
    RigidBody6DOFConfig,
    RigidBody6DOFMatrix,
    RigidBody6DOFQuaternion,
    WGS84Gravity,
)
from fly_ruler_std.blocks.wind import (
    DrydenConfig,
    DrydenTurbulence,
    SteadyWind,
    SteadyWindConfig,
    WindShear,
    WindShearConfig,
)


def _compile(builder) -> "RuntimeInstance":
    """Compile a ModelDeclaration."""
    compiler_settings = ModelSettings(integrator="euler", dt=0.01)
    compiler_context = OperationContext()
    model_program = compilation.prepare(
        builder, settings=compiler_settings, context=compiler_context
    )
    model_target = compilation.compile(
        model_program, target=targets.casadi, context=compiler_context
    )
    return runtime.bind(model_target)


def test_constant_gravity_compiles() -> None:
    @fr.system
    def Sys():
        gravity = ConstantGravity("gravity")
        fr.export(g_ned=gravity.g_ned)

    model = _compile(Sys.build("Sys"))
    _, _, y, effect = model.continuous_fn(
        np.array([0.0]),
        model.x.build(),
        model.xd.build(),
        model.u.build(),
        model.p.build(),
    )

    np.testing.assert_allclose(
        model.to_numpy(model.y.read(y)["g_ned"]).reshape(-1),
        [0.0, 0.0, 9.80665],
    )


@pytest.mark.filterwarnings("error::FutureWarning")
def test_quaternion_and_matrix_rigid_body_trajectories_match() -> None:
    @fr.system
    def Sys():
        force = fr.input("force", (3,))
        moment = fr.input("moment", (3,))
        cfg = RigidBody6DOFConfig(enable_geodetic_output=False)
        quat_body = RigidBody6DOFQuaternion("quat_body", cfg)
        matrix_body = RigidBody6DOFMatrix("matrix_body", cfg)
        force >> quat_body.force_body
        force >> matrix_body.force_body
        moment >> quat_body.moment_body
        moment >> matrix_body.moment_body
        fr.export(quat_dcm=quat_body.DCM, matrix_dcm=matrix_body.DCM)

    model_program = compilation.prepare(
        cast(ModelDeclaration, Sys.build("Sys")),
        settings=ModelSettings(integrator="rk4", dt=0.01, so3_integrator="rkmk"),
    )
    model_target = compilation.compile(model_program, target=targets.casadi)
    model: RuntimeInstance = runtime.bind(model_target)
    x = model.x.build(
        {
            "Root.quat_body::pos_ned": np.zeros(3),
            "Root.quat_body::vel_body": np.array([10.0, 0.0, 0.0]),
            "Root.quat_body::quat": np.array([1.0, 0.0, 0.0, 0.0]),
            "Root.quat_body::omega_body": np.array([0.1, -0.2, 0.3]),
            "Root.matrix_body::pos_ned": np.zeros(3),
            "Root.matrix_body::vel_body": np.array([10.0, 0.0, 0.0]),
            "Root.matrix_body::rotation_matrix": np.eye(3),
            "Root.matrix_body::omega_body": np.array([0.1, -0.2, 0.3]),
        }
    )
    u = model.u.build({"Root::force": np.zeros(3), "Root::moment": np.zeros(3)})

    for step in range(20):
        x, _, _, _ = model.discrete_fn(
            step * 0.01, x, model.xd.build(), u, model.p.build()
        )

    _, _, y, _ = model.continuous_fn(0.2, x, model.xd.build(), u, model.p.build())
    outputs = model.y.read(y)
    rotation_matrix = model.to_numpy(model.x.read(x)["rotation_matrix"])

    np.testing.assert_allclose(outputs["quat_dcm"], outputs["matrix_dcm"], atol=1e-10)
    np.testing.assert_allclose(
        rotation_matrix.T @ rotation_matrix, np.eye(3), atol=1e-12
    )
    assert np.linalg.det(rotation_matrix) == pytest.approx(1.0, abs=1e-12)


def test_wgs84_gravity_compiles() -> None:
    @fr.system
    def Sys():
        lla = fr.input("lla", (3,))
        gravity = WGS84Gravity("gravity")
        lla >> gravity.lla
        fr.export(g_ned=gravity.g_ned)

    model = _compile(Sys.build("Sys"))
    u = model.u.build({"lla": np.array([0.0, 0.0, 0.0])})
    _, _, y, _ = model.continuous_fn(
        np.array([0.0]), model.x.build(), model.xd.build(), u, model.p.build()
    )
    assert model.y.read(y)["g_ned"][2] == pytest.approx(9.780325, rel=1e-5)


def test_state_space_compiles() -> None:
    cfg = StateSpaceConfig(xdim=2, udim=1, ydim=1)

    @fr.system
    def Sys():
        u = fr.input("u", (1,))
        plant = StateSpace("plant", cfg)
        u >> plant.u
        fr.export(y=plant.y)

    model = _compile(Sys.build("Sys"))
    x = model.x.build({"x": np.array([1.0, 2.0])})
    u = model.u.build({"u": np.array([0.5])})
    p = model.p.build(
        {
            "A": np.array([[0.0, 1.0], [-2.0, -3.0]]),
            "B": np.array([[0.0], [1.0]]),
            "C": np.array([[1.0, 0.0]]),
            "D": np.array([[0.0]]),
        }
    )
    xdot, _, y, _ = model.continuous_fn(np.array([0.0]), x, model.xd.build(), u, p)

    np.testing.assert_allclose(
        model.to_numpy(model.xdot.read(xdot)["x"]).reshape(-1), [2.0, -7.5]
    )
    np.testing.assert_allclose(model.to_numpy(model.y.read(y)["y"]).reshape(-1), [1.0])


def _assert_discrete_defaults[ArrayT](model: RuntimeInstance[ArrayT]) -> None:
    """检查三种有状态 Block 的默认初值、显式覆盖与步序。"""
    x = model.x.build()
    xd = model.xd.build()
    state_values = model.x.read(x, by="path")
    discrete_values = model.xd.read(xd, by="path")
    np.testing.assert_allclose(
        model.to_numpy(state_values["Root.exposed::position"]).reshape(-1), [0.4]
    )
    np.testing.assert_allclose(
        model.to_numpy(state_values["Root.fixed::position"]).reshape(-1), [0.25]
    )
    np.testing.assert_allclose(
        model.to_numpy(discrete_values["Root.memory::mem"]), [[9.0, 8.0]]
    )
    np.testing.assert_allclose(
        model.to_numpy(discrete_values["Root.delay::buffer"]),
        [[10.0, 20.0], [10.0, 20.0]],
    )

    # Explicit VariableView values override declaration defaults for this run.
    override_x = model.x.build(
        {"Root.exposed::position": [0.1], "Root.fixed::position": [0.2]}
    )
    override_xd = model.xd.build(
        {
            "Root.memory::mem": [[7.0, 6.0]],
            "Root.delay::buffer": [[1.0, 2.0], [3.0, 4.0]],
        }
    )
    overridden_states = model.x.read(override_x, by="path")
    overridden_discrete = model.xd.read(override_xd, by="path")
    np.testing.assert_allclose(
        model.to_numpy(overridden_states["Root.exposed::position"]).reshape(-1), [0.1]
    )
    np.testing.assert_allclose(
        model.to_numpy(overridden_discrete["Root.memory::mem"]), [[7.0, 6.0]]
    )
    np.testing.assert_allclose(
        model.to_numpy(overridden_discrete["Root.delay::buffer"]),
        [[1.0, 2.0], [3.0, 4.0]],
    )

    parameters = model.p.read(model.p.build(), by="path")
    assert "Root.exposed::initial_position" not in parameters
    assert "Root.fixed::initial_position" not in parameters
    assert model.n_p == 4

    delayed: list[list[float]] = []
    remembered: list[list[float]] = []
    exposed_positions: list[float] = []
    fixed_positions: list[float] = []
    values = [[2.0, 3.0], [4.0, 5.0], [6.0, 7.0]]
    for step, signal_value in enumerate(values):
        u = model.u.build({"Root::signal": [signal_value], "Root::command": [2.0]})
        result = model.discrete_fn(step * model.dt, x, xd, u, model.p.build())
        output = model.y.read(result.y, by="path")
        delayed.append(model.to_numpy(output["Root::delayed"]).reshape(-1).tolist())
        remembered.append(
            model.to_numpy(output["Root::remembered"]).reshape(-1).tolist()
        )
        x, xd = result.x_next, result.xd_next
        states = model.x.read(x, by="path")
        exposed_positions.append(
            float(model.to_numpy(states["Root.exposed::position"]).reshape(-1)[0])
        )
        fixed_positions.append(
            float(model.to_numpy(states["Root.fixed::position"]).reshape(-1)[0])
        )

    np.testing.assert_allclose(delayed, [[10.0, 20.0], [10.0, 20.0], [2.0, 3.0]])
    np.testing.assert_allclose(remembered, [[9.0, 8.0], [2.0, 3.0], [4.0, 5.0]])
    np.testing.assert_allclose(exposed_positions, [0.45, 0.5, 0.5])
    np.testing.assert_allclose(fixed_positions, [0.425, 0.5825, 0.72425], atol=1e-6)


@pytest.mark.parametrize("backend", ["numpy", "casadi", "jax"])
def test_discrete_and_actuator_state_defaults(backend: str) -> None:
    @fr.system
    def Sys():
        signal = fr.input("signal", (1, 2))
        command = fr.input("command", (1,))
        delay = Delay(
            "delay",
            DelayConfig(steps=2, shape=(1, 2), initial_value=[[10.0, 20.0]]),
        )
        memory = Memory(
            "memory", MemoryConfig(shape=(1, 2), initial_value=[[9.0, 8.0]])
        )
        exposed = SimpleActuator(
            "exposed",
            SimpleActuatorConfig(
                adim=1,
                gain=[10.0],
                rate_limit=[0.5],
                position_lower=[-0.5],
                position_upper=[0.5],
                initial_position=[0.4],
            ),
        )
        fixed = SimpleActuator(
            "fixed",
            SimpleActuatorConfig(adim=1, initial_position=[0.25], expose_params=False),
        )
        signal >> delay.u
        signal >> memory.input
        command >> exposed.command
        command >> fixed.command
        fr.export(
            delayed=delay.y,
            remembered=memory.output,
            exposed_position=exposed.position_out,
            fixed_position=fixed.position_out,
        )

    compiler_settings = ModelSettings(integrator="euler", dt=0.1)
    compiler_context = OperationContext()
    builder = Sys.build("Sys")
    if backend == "casadi":
        pytest.importorskip("casadi")
        _assert_discrete_defaults(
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
    elif backend == "jax":
        pytest.importorskip("jax")
        _assert_discrete_defaults(
            runtime.bind(
                compilation.compile(
                    compilation.prepare(
                        builder, settings=compiler_settings, context=compiler_context
                    ),
                    target=targets.jax,
                    context=compiler_context,
                )
            )
        )
    else:
        _assert_discrete_defaults(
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


def test_delay_matrix_initial_value_repeats_all_rows() -> None:
    @fr.system
    def Sys():
        u = fr.input("u", (2,))
        delay = Delay(
            "delay",
            DelayConfig(steps=2, shape=(2,), initial_value=[10.0, 20.0]),
        )
        u >> delay.u
        fr.export(y=delay.y)

    model = _compile(Sys.build("Sys"))
    initial = model.xd.build()
    np.testing.assert_allclose(
        model.xd.read(initial, by="path")["Root.delay::buffer"],
        [[10.0, 20.0], [10.0, 20.0]],
    )


def test_memory_and_delay_keep_zero_default_when_config_value_is_none() -> None:
    @fr.system
    def Sys():
        u = fr.input("u", (2,))
        memory = Memory("memory", MemoryConfig(shape=(2,)))
        delay = Delay("delay", DelayConfig(steps=2, shape=(2,)))
        u >> memory.input
        u >> delay.u
        fr.export(y=memory.output + delay.y)

    model = _compile(Sys.build("Sys"))
    initial = model.xd.build()
    discrete_states = model.xd.read(initial, by="path")
    np.testing.assert_allclose(
        model.to_numpy(discrete_states["Root.memory::mem"]).reshape(-1), [0.0, 0.0]
    )
    np.testing.assert_allclose(
        discrete_states["Root.delay::buffer"], [[0.0, 0.0], [0.0, 0.0]]
    )


def test_stateful_block_configs_reject_wrong_initial_shapes() -> None:
    with pytest.raises(ValueError, match="initial_position length"):
        SimpleActuatorConfig(adim=2, initial_position=[0.0])
    with pytest.raises(ValueError, match="initial_value shape"):
        MemoryConfig(shape=(2,), initial_value=[1.0])
    with pytest.raises(ValueError, match="initial_value shape"):
        DelayConfig(shape=(2,), initial_value=[[1.0, 2.0]])


def test_wind_blocks_compose_with_scalar_inputs() -> None:
    @fr.system
    def Sys():
        altitude = fr.input("altitude", (1,))
        DCM = fr.input("DCM", (3, 3))
        ws = fr.input("wind_speed", (1,))
        wd = fr.input("wind_direction", (1,))
        shear = WindShear("shear", WindShearConfig(expose_params=False))
        steady = SteadyWind("steady", SteadyWindConfig(enable_wind_shear=True))
        altitude >> shear.altitude
        DCM >> steady.DCM
        ws >> steady.wind_speed
        wd >> steady.wind_direction
        shear.shear_factor >> steady.wind_shear_factor
        fr.export(wind=steady.steady_wind, shear=shear.shear_factor)

    model = _compile(Sys.build("Sys"))
    assert model.n_p == 0
    _, _, y, _ = model.continuous_fn(
        np.array([0.0]),
        model.x.build(),
        model.xd.build(),
        model.u.build(
            {
                "altitude": np.array([100.0]),
                "DCM": np.array([[0.0, -1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]]),
                "wind_speed": np.array([10.0]),
                "wind_direction": np.array([0.0]),
            }
        ),
        model.p.build(),
    )
    output = model.y.read(y)
    wind = model.to_numpy(output["wind"]).reshape(-1)
    shear_value = model.to_numpy(output["shear"]).reshape(-1)
    assert np.isfinite(wind).all()
    assert wind.shape == (3,)
    np.testing.assert_allclose(wind, [0.0, 10.0 * shear_value[0], 0.0], atol=1e-12)
    assert shear_value.shape == (1,)

    _, _, y_crosswind, _ = model.continuous_fn(
        np.array([0.0]),
        model.x.build(),
        model.xd.build(),
        model.u.build(
            {
                "altitude": np.array([100.0]),
                "DCM": np.array([[0.0, -1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]]),
                "wind_speed": np.array([10.0]),
                "wind_direction": np.array([np.pi / 2.0]),
            }
        ),
        model.p.build(),
    )
    np.testing.assert_allclose(
        model.to_numpy(model.y.read(y_crosswind)["wind"]).reshape(-1),
        [-10.0 * shear_value[0], 0.0, 0.0],
        atol=1e-12,
    )


def test_dryden_compiles_with_standard_matlab_style_outputs() -> None:
    cfg = DrydenConfig(
        wind_speed_low=15.0,
        scale_length_high=533.4,
        wing_span=10.0,
        expose_wing_span=False,
    )

    @fr.system
    def Sys():
        noise = fr.input("noise", (4,))
        airspeed = fr.input("airspeed", (1,))
        altitude = fr.input("altitude", (1,))
        wind_direction = fr.input("wind_direction", (1,))
        turb_prob = fr.input("turb_prob", (1,))
        DCM = fr.input("DCM", (3, 3))
        dryden = DrydenTurbulence("dryden", cfg)
        noise >> dryden.noise
        airspeed >> dryden.airspeed
        altitude >> dryden.altitude
        wind_direction >> dryden.wind_direction
        turb_prob >> dryden.turb_prob
        DCM >> dryden.DCM
        fr.export(gust=dryden.gust_vel_body, omega=dryden.gust_omega_body)

    model = _compile(Sys.build("Sys"))
    x = model.x.build(
        {
            "u_gw": np.array([0.0]),
            "v_gw": np.array([0.0, 0.0]),
            "w_gw": np.array([0.0, 0.0]),
            "p_gw": np.array([0.0]),
            "q_gw": np.array([0.0]),
            "r_gw": np.array([0.0]),
        }
    )
    xdot, _, y, _ = model.continuous_fn(
        np.array([0.0]),
        x,
        model.xd.build(),
        model.u.build(
            {
                "noise": np.zeros(4),
                "airspeed": np.array([50.0]),
                "altitude": np.array([500.0]),
                "wind_direction": np.array([0.0]),
                "turb_prob": np.array([3.0]),
                "DCM": np.eye(3),
            }
        ),
        model.p.build(),
    )
    np.testing.assert_allclose(
        model.to_numpy(model.y.read(y)["gust"]).reshape(-1), np.zeros(3)
    )
    np.testing.assert_allclose(
        model.to_numpy(model.y.read(y)["omega"]).reshape(-1), np.zeros(3)
    )
    np.testing.assert_allclose(model.to_numpy(xdot).reshape(-1), np.zeros(model.n_xdot))

    directed_state = model.x.build(
        {
            "u_gw": np.array([1.0]),
            "v_gw": np.zeros(2),
            "w_gw": np.zeros(2),
            "p_gw": np.zeros(1),
            "q_gw": np.zeros(1),
            "r_gw": np.zeros(1),
        }
    )
    gusts = []
    for direction in (0.0, np.pi / 2.0):
        _, _, directed_y, _ = model.continuous_fn(
            np.array([0.0]),
            directed_state,
            model.xd.build(),
            model.u.build(
                {
                    "noise": np.zeros(4),
                    "airspeed": np.array([50.0]),
                    "altitude": np.array([100.0]),
                    "wind_direction": np.array([direction]),
                    "turb_prob": np.array([3.0]),
                    "DCM": np.eye(3),
                }
            ),
            model.p.build(),
        )
        gusts.append(model.y.read(directed_y)["gust"])
    assert gusts[0][0] > 0.0
    np.testing.assert_allclose(gusts[0][1:], 0.0, atol=1e-12)
    assert gusts[1][1] > 0.0
    np.testing.assert_allclose(gusts[1][[0, 2]], 0.0, atol=1e-12)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("minimum_airspeed", 0.0),
        ("minimum_scale_length", -1.0),
        ("wing_span", np.inf),
    ],
)
def test_dryden_rejects_invalid_regularization_config(field: str, value: float) -> None:
    with pytest.raises(ValueError):
        DrydenConfig(**{field: value})


def test_dryden_zero_airspeed_casadi_jacobian_is_finite() -> None:
    ca = pytest.importorskip("casadi")
    cfg = DrydenConfig(
        wind_speed_low=15.0,
        scale_length_high=533.4,
        wing_span=10.0,
        expose_wind_speed_low=False,
        expose_scale_length_high=False,
        expose_wing_span=False,
    )

    @fr.system
    def Sys() -> None:
        airspeed = fr.input("airspeed", (1,))
        dryden = DrydenTurbulence("dryden", cfg)
        fr.math.vector([0.0, 0.0, 0.0, 0.0]) >> dryden.noise
        airspeed >> dryden.airspeed
        fr.math.vector([0.0]) >> dryden.altitude
        fr.math.vector([0.0]) >> dryden.wind_direction
        fr.math.vector([0.0]) >> dryden.turb_prob
        (
            fr.math.matrix([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]])
            >> dryden.DCM
        )
        fr.export(gust=dryden.gust_vel_body)

    model_program = compilation.prepare(
        cast(ModelDeclaration, Sys.build("Root")),
    )
    model_target = compilation.compile(model_program, target=targets.casadi)
    model = runtime.bind(model_target)
    airspeed = ca.SX.sym("airspeed", 1)
    xdot, _, y, _ = model.continuous_fn(
        0.0,
        ca.SX.zeros(model.n_x),
        ca.SX.zeros(model.n_xd),
        airspeed,
        model.p.default(),
    )
    derivative = ca.Function(
        "dryden_zero_airspeed_derivative",
        [airspeed],
        [ca.jacobian(ca.vertcat(xdot, y), airspeed)],
    )
    assert np.isfinite(np.asarray(derivative(np.zeros(1)))).all()


@pytest.mark.parametrize(
    "sample_at,expected", [("start", [1, 1, 2, 3]), ("end", [1, 1, 2, 4])]
)
def test_memory_sampling_phase_in_feedback(
    sample_at: Literal["start", "end"], expected: list[int]
) -> None:
    @fr.block
    def Plant() -> None:
        h = fr.input("h", 1)
        x = fr.state("x", 1, default=[1.0])
        fr.output("position", x)
        fr.dynamics({x: h})

    @fr.system
    def Inner() -> None:
        plant = Plant("plant")
        memory = Memory("memory", MemoryConfig(sample_at=sample_at))
        plant.position >> memory.input
        memory.output >> plant.h
        fr.export(position=plant.position)

    @fr.system
    def System() -> None:
        inner = Inner("inner")
        fr.export(position=inner.position)

    model_program = compilation.prepare(
        System.build("Root"),
        settings=ModelSettings(dt=1.0, integrator="rk4"),
    )
    model_target = compilation.compile(model_program, target=targets.numpy)
    model = runtime.bind(model_target)
    x, xd = model.x.build(), model.xd.build()
    trajectory = [float(x[0])]
    for step in range(3):
        x, xd, _, _ = model.discrete_fn(step, x, xd, model.u.build(), model.p.build())
        trajectory.append(float(x[0]))
    assert trajectory == expected
