from __future__ import annotations

from typing import cast

import fly_ruler_core as fr
import numpy as np
import pytest

from fly_ruler_std.blocks.actuator.simple import SimpleActuator, SimpleActuatorConfig
from fly_ruler_std.blocks.continous.state_space import StateSpace, StateSpaceConfig
from fly_ruler_std.blocks.discrete.delay import Delay, DelayConfig
from fly_ruler_std.blocks.discrete.memory import Memory, MemoryConfig
from fly_ruler_std.blocks.physics.gravity import (
    ConstantGravity,
    WGS84Gravity,
    WGS84GravityConfig,
)
from fly_ruler_std.blocks.physics.rigid_body_6dof import (
    RigidBody6DOFConfig,
    RigidBody6DOFMatrix,
    RigidBody6DOFQuaternion,
)
from fly_ruler_std.blocks.wind import (
    DrydenConfig,
    DrydenTurbulence,
    SteadyWind,
    SteadyWindConfig,
    WindShear,
    WindShearConfig,
)


def _compile(builder) -> "fr.CompiledModel":
    """Compile a PyIrBuilder."""
    compiler: "fr.Compiler" = fr.Compiler(fr.CompilerSpec(integrator="euler", dt=0.01))
    return compiler.compile(builder)


def test_gravity_definitions_are_signal_blocks() -> None:
    @fr.system
    def Sys():
        gravity = ConstantGravity(name="gravity")
        fr.export(g_ned=gravity.g_ned)

    model = _compile(Sys())
    iface = model.plan.block_interface("Root.gravity")
    assert iface is not None
    assert "g_ned" in iface.outputs
    assert "g0" in iface.params
    assert "mass" in iface.params
    srcs = model.plan.output_sources("Root.gravity")
    assert srcs is not None
    assert srcs["g_ned"] == "state"

    @fr.system
    def ExtSys():
        lla = fr.input("lla", (3,))
        mass = fr.input("mass", (1,))
        cfg = WGS84GravityConfig(enable_external_mass=True)
        gravity = WGS84Gravity(cfg, name="gravity")
        lla >> gravity.lla
        mass >> gravity.mass
        fr.export(g_ned=gravity.g_ned)

    ext_model = _compile(ExtSys())
    ext_iface = ext_model.plan.block_interface("Root.gravity")
    assert ext_iface is not None
    assert "lla" in ext_iface.inputs
    assert "mass" in ext_iface.inputs


def test_constant_gravity_compiles() -> None:
    @fr.system
    def Sys():
        gravity = ConstantGravity(name="gravity")
        fr.export(g_ned=gravity.g_ned)

    model = _compile(Sys())
    _, _, y, effect = model.continuous_fn(
        np.array([0.0]),
        model.x.build(),
        model.xd.build(),
        model.u.build(),
        model.p.build(),
    )

    np.testing.assert_allclose(model.y.read(y)["g_ned"], [0.0, 0.0, 9.80665])


def test_quaternion_and_matrix_rigid_body_trajectories_match() -> None:
    @fr.system
    def Sys():
        force = fr.input("force", (3,))
        moment = fr.input("moment", (3,))
        cfg = RigidBody6DOFConfig(enable_geodetic_output=False)
        quat_body = RigidBody6DOFQuaternion(cfg, name="quat_body")
        matrix_body = RigidBody6DOFMatrix(cfg, name="matrix_body")
        force >> quat_body.force_body
        force >> matrix_body.force_body
        moment >> quat_body.moment_body
        moment >> matrix_body.moment_body
        fr.export(quat_dcm=quat_body.DCM, matrix_dcm=matrix_body.DCM)

    model: fr.CompiledModel = fr.Compiler(
        fr.CompilerSpec(integrator="rk4", dt=0.01, so3_integrator="rkmk")
    ).compile(cast(fr.PyIrBuilder, Sys()))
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
    rotation_matrix = model.x.read(x)["rotation_matrix"]

    np.testing.assert_allclose(outputs["quat_dcm"], outputs["matrix_dcm"], atol=1e-10)
    np.testing.assert_allclose(
        rotation_matrix.T @ rotation_matrix, np.eye(3), atol=1e-12
    )
    assert np.linalg.det(rotation_matrix) == pytest.approx(1.0, abs=1e-12)


def test_wgs84_gravity_compiles() -> None:
    @fr.system
    def Sys():
        lla = fr.input("lla", (3,))
        gravity = WGS84Gravity(name="gravity")
        lla >> gravity.lla
        fr.export(g_ned=gravity.g_ned)

    model = _compile(Sys())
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
        plant = StateSpace(cfg, name="plant")
        u >> plant.u
        fr.export(y=plant.y)

    model = _compile(Sys())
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

    np.testing.assert_allclose(model.xdot.read(xdot)["x"], [2.0, -7.5])
    np.testing.assert_allclose(model.y.read(y)["y"], [1.0])


def test_memory_and_delay_compile() -> None:
    @fr.system
    def MemorySys():
        u = fr.input("u", (1,))
        mem = Memory(MemoryConfig(shape=(1,)), name="mem")
        u >> mem.input
        fr.export(y=mem.output)

    memory = _compile(MemorySys())
    _, xd_next, y, _ = memory.continuous_fn(
        np.array([0.0]),
        memory.x.build(),
        memory.xd.build({"mem": np.array([2.0])}),
        memory.u.build({"u": np.array([5.0])}),
        memory.p.build(),
    )
    np.testing.assert_allclose(memory.y.read(y)["y"], [2.0])
    np.testing.assert_allclose(memory.xd.read(xd_next)["mem"], [5.0])

    @fr.system
    def DelaySys():
        u = fr.input("u", (1,))
        delay = Delay(DelayConfig(shape=(1,), steps=2), name="delay")
        u >> delay.u
        fr.export(y=delay.y)

    delay_model = _compile(DelaySys())
    _, xd_next, y, _ = delay_model.continuous_fn(
        np.array([0.0]),
        delay_model.x.build(),
        delay_model.xd.build({"buffer": np.array([[1.0], [2.0]])}),
        delay_model.u.build({"u": np.array([5.0])}),
        delay_model.p.build(),
    )
    np.testing.assert_allclose(delay_model.y.read(y)["y"], [2.0])
    np.testing.assert_allclose(delay_model.xd.read(xd_next)["buffer"], [[5.0], [1.0]])


def test_simple_actuator_compiles() -> None:
    cfg = SimpleActuatorConfig(adim=1, is_trim=False)

    @fr.system
    def Sys():
        command = fr.input("command", (1,))
        actuator = SimpleActuator(cfg, name="actuator")
        command >> actuator.command
        fr.export(position=actuator.position_out)

    model = _compile(Sys())
    xdot, _, y, _ = model.continuous_fn(
        np.array([0.0]),
        model.x.build({"position": np.array([0.0])}),
        model.xd.build(),
        model.u.build({"command": np.array([3.0])}),
        model.p.build(
            {"rate_limit": np.array([1.0]), "position_upper": np.array([2.0])}
        ),
    )
    np.testing.assert_allclose(model.xdot.read(xdot)["position"], [1.0])
    np.testing.assert_allclose(model.y.read(y)["position"], [0.0])


def test_simple_actuator_can_use_config_constants() -> None:
    cfg = SimpleActuatorConfig(
        adim=1,
        gain=[2.0],
        rate_limit=[1.0],
        position_lower=[-2.0],
        position_upper=[2.0],
        expose_params=False,
    )

    @fr.system
    def Sys():
        command = fr.input("command", (1,))
        actuator = SimpleActuator(cfg, name="actuator")
        command >> actuator.command
        fr.export(position=actuator.position_out)

    model = _compile(Sys())
    assert model.module.n_p == 0
    xdot, _, _, _ = model.continuous_fn(
        np.array([0.0]),
        model.x.build({"position": np.array([0.0])}),
        model.xd.build(),
        model.u.build({"command": np.array([3.0])}),
        model.p.build(),
    )
    np.testing.assert_allclose(model.xdot.read(xdot)["position"], [1.0])


def test_wind_blocks_compose_with_scalar_inputs() -> None:
    @fr.system
    def Sys():
        altitude = fr.input("altitude", (1,))
        DCM = fr.input("DCM", (3, 3))
        ws = fr.input("wind_speed", (1,))
        wd = fr.input("wind_direction", (1,))
        shear = WindShear(WindShearConfig(expose_params=False), name="shear")
        steady = SteadyWind(SteadyWindConfig(enable_wind_shear=True), name="steady")
        altitude >> shear.altitude
        DCM >> steady.DCM
        ws >> steady.wind_speed
        wd >> steady.wind_direction
        shear.shear_factor >> steady.wind_shear_factor
        fr.export(wind=steady.steady_wind, shear=shear.shear_factor)

    model = _compile(Sys())
    assert model.module.n_p == 0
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
    assert np.isfinite(output["wind"]).all()
    assert output["wind"].shape == (3,)
    np.testing.assert_allclose(
        output["wind"], [0.0, 10.0 * output["shear"][0], 0.0], atol=1e-12
    )
    assert output["shear"].shape == (1,)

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
        model.y.read(y_crosswind)["wind"],
        [-10.0 * output["shear"][0], 0.0, 0.0],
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
        dryden = DrydenTurbulence(cfg, name="dryden")
        noise >> dryden.noise
        airspeed >> dryden.airspeed
        altitude >> dryden.altitude
        wind_direction >> dryden.wind_direction
        turb_prob >> dryden.turb_prob
        DCM >> dryden.DCM
        fr.export(gust=dryden.gust_vel_body, omega=dryden.gust_omega_body)

    model = _compile(Sys())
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
    np.testing.assert_allclose(model.y.read(y)["gust"], np.zeros(3))
    np.testing.assert_allclose(model.y.read(y)["omega"], np.zeros(3))
    np.testing.assert_allclose(np.asarray(xdot), np.zeros(model.module.n_xdot))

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
        dryden = DrydenTurbulence(cfg, name="dryden")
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

    model = fr.Compiler(
        fr.CompilerSpec(backend=fr.backends.casadi, cache_policy="off")
    ).compile(cast(fr.PyIrBuilder, Sys(name="Root")))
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
