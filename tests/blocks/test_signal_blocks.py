from __future__ import annotations

import fly_ruler_core as fr
import numpy as np
import pytest

from fly_ruler_std.backends.numpy_backend import NumpyBackend
from fly_ruler_std.blocks.actuator.simple import SimpleActuator, SimpleActuatorConfig
from fly_ruler_std.blocks.continous.state_space import StateSpace, StateSpaceConfig
from fly_ruler_std.blocks.discrete.delay import Delay, DelayConfig
from fly_ruler_std.blocks.discrete.memory import Memory, MemoryConfig
from fly_ruler_std.blocks.physics.gravity import (
    ConstantGravity,
    WGS84Gravity,
    WGS84GravityConfig,
)
from fly_ruler_std.integrator import EulerIntegrator


def _compile(system: fr.SystemIR) -> fr.CompiledModel:
    compiler = fr.Compiler(fr.CompilerSpec(integrator_cls=EulerIntegrator, dt=0.01))
    return compiler.compile(system)


def test_gravity_definitions_are_signal_blocks() -> None:
    definition = ConstantGravity.define()
    assert "g_ned" in definition.outputs
    assert "g0" in definition.params
    assert "mass" in definition.params
    assert definition.outputs["g_ned"].source == "state"

    external = WGS84Gravity.define(WGS84GravityConfig(enable_external_mass=True))
    assert "lla" in external.inputs
    assert "mass" in external.inputs


def test_constant_gravity_compiles() -> None:
    @fr.system
    def Sys():
        gravity = ConstantGravity(key="gravity")
        return fr.outputs(g_ned=gravity.g_ned)

    model = _compile(Sys(backend=NumpyBackend, name="gravity"))
    _, _, y, monitor = model.continuous_fn(
        np.array([0.0]),
        model.x.build(),
        model.xd.build(),
        model.u.build(),
        model.p.build(),
    )

    np.testing.assert_allclose(model.y.read(y)["g_ned"], [0.0, 0.0, 9.80665])
    assert any(path.endswith("gravity::gravity_norm") for path in model.probe_keys)
    np.testing.assert_allclose(
        model.get_monitor(monitor)[model.probe_keys[0]], [9.80665]
    )


def test_wgs84_gravity_compiles() -> None:
    @fr.system
    def Sys():
        lla = fr.input("lla", (3,))
        gravity = WGS84Gravity(key="gravity")
        fr.connect(lla, gravity.lla)
        return fr.outputs(g_ned=gravity.g_ned)

    model = _compile(Sys(backend=NumpyBackend, name="wgs84"))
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
        plant = StateSpace(cfg, key="plant")
        fr.connect(u, plant.u)
        return fr.outputs(y=plant.y)

    model = _compile(Sys(backend=NumpyBackend, name="state_space"))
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
        mem = Memory(MemoryConfig(shape=(1,)), key="mem")
        fr.connect(u, mem.input)
        return fr.outputs(y=mem.output)

    memory = _compile(MemorySys(backend=NumpyBackend, name="memory"))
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
        delay = Delay(DelayConfig(shape=(1,), steps=2), key="delay")
        fr.connect(u, delay.u)
        return fr.outputs(y=delay.y)

    delay_model = _compile(DelaySys(backend=NumpyBackend, name="delay"))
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
        actuator = SimpleActuator(cfg, key="actuator")
        fr.connect(command, actuator.command)
        return fr.outputs(position=actuator.position_out)

    model = _compile(Sys(backend=NumpyBackend, name="actuator"))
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
