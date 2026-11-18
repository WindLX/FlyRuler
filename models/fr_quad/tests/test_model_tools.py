"""模型使用接口覆盖嵌套、后端原生输入、初值约束和真实产物恢复。"""

import json
from pathlib import Path
from urllib.request import urlopen

import casadi as ca
import fly_ruler_core as fr
import numpy as np
import pytest
from fly_ruler_core.runtime.backend import NumpyArray
from fly_ruler_core.runtime.instance import RuntimeInstance
from fly_ruler_std.runtime import graph
from fly_ruler_std.runtime.record import Loader, Recorder

from fr_quad import (
    QuadPaths,
    QuadRotorConfig,
    QuadSystem,
    build_initial_state,
    build_input,
    read_observation,
)


@fr.block
def _ParentState() -> None:
    """验证初始化不会覆盖其他实例的状态、输入和参数默认值。"""
    x = fr.state("x", (1,), default=[42.0])
    p = fr.param("p", (1,), default=[7.0])
    u = fr.input("u", (1,))
    fr.dynamics({x: u * 0.0})
    fr.output("value", x + p)


@fr.system
def _Nested() -> None:
    command = fr.input("motor_cmds", (4,))
    wind = fr.input("wind_ned", (3,))
    noise = fr.input("sensor_noise", (19,))
    plant = QuadSystem("aircraft")
    extra = _ParentState("extra")
    auxiliary = fr.input("auxiliary", (1,))
    auxiliary >> extra.u
    command >> plant.motor_cmds
    wind >> plant.wind_ned
    noise >> plant.sensor_noise
    fr.export(y=plant.y, clean_y=plant.clean_y, extra=extra.value)


@pytest.fixture(scope="module")
def model() -> RuntimeInstance[NumpyArray]:
    return fr.runtime.bind(
        fr.compiler.compile(
            fr.compiler.prepare(
                QuadSystem.build("DisplayName"), settings=fr.ModelSettings(dt=0.005)
            ),
            target=fr.targets.numpy,
        )
    )


def test_nested_initialization_and_independent_io_root() -> None:
    model = fr.runtime.bind(
        fr.compiler.compile(
            fr.compiler.prepare(
                _Nested.build("DisplayName"), settings=fr.ModelSettings()
            ),
            target=fr.targets.numpy,
        )
    )
    paths = QuadPaths("Root.aircraft", io_root="Root")
    x = build_initial_state(
        model,
        motor_rpm=0.0,
        position=(2.0, 3.0, -4.0),
        velocity_body=(1.0, 2.0, 3.0),
        paths=paths,
    )
    u = build_input(model, (-1.0,) * 4, paths=paths)
    assert model.x.read(x, by="path")["Root.extra::x"][0] == 42.0
    assert model.u.read(u, by="path")["Root::auxiliary"][0] == 0.0
    assert model.p.read(model.p.default(), by="path")["Root.extra::p"][0] == 7.0
    result = model.continuous_fn(0.0, x, model.xd.build(), u, model.p.default())
    obs = read_observation(model, result.y, clean=True, paths=paths)
    assert obs.position_ned == (2.0, 3.0, -4.0)
    assert obs.velocity_ned == (1.0, 2.0, 3.0)
    assert set(model.y.keys) == {"Root::y", "Root::clean_y", "Root::extra"}


@pytest.mark.parametrize("height", [-1.0, float("nan"), float("inf")])
def test_host_rejects_invalid_height(
    model: RuntimeInstance[NumpyArray], height: float
) -> None:
    with pytest.raises(ValueError):
        build_initial_state(model, altitude_agl_m=height)


@pytest.mark.parametrize("rpm", [-1.0, float("nan"), float("inf")])
def test_host_rejects_invalid_rpm(
    model: RuntimeInstance[NumpyArray], rpm: float
) -> None:
    with pytest.raises(ValueError):
        build_initial_state(model, motor_rpm=rpm)


@pytest.mark.parametrize(
    "quat", [(2.0, 0.0, 0.0, 0.0), (0.0, 0.0, 0.0, 0.0), (1.0, 0.0, 0.0)]
)
def test_host_rejects_invalid_attitude(
    model: RuntimeInstance[NumpyArray], quat: tuple[float, ...]
) -> None:
    with pytest.raises(ValueError):
        build_initial_state(model, quaternion=quat)


def test_host_rejects_invalid_vectors(model: RuntimeInstance[NumpyArray]) -> None:
    with pytest.raises(ValueError):
        build_initial_state(model, position=(0.0, 0.0))
    with pytest.raises(ValueError):
        build_initial_state(model, velocity_body=(0.0, float("nan"), 0.0))
    with pytest.raises(ValueError):
        build_initial_state(model, position=(0.0, 0.0, -1.0), altitude_agl_m=1.0)


def test_observation_separates_noise_from_truth(
    model: RuntimeInstance[NumpyArray],
) -> None:
    x = build_initial_state(model, position=(0.0, 0.0, -2.0))
    u = build_input(model, (0.0,) * 4, sensor_noise=(1.0,) * 19)
    result = model.continuous_fn(0.0, x, model.xd.build(), u, model.p.default())
    clean = read_observation(model, result.y, clean=True)
    measured = read_observation(model, result.y)
    np.testing.assert_allclose(
        np.asarray(measured.position_ned) - clean.position_ned,
        QuadRotorConfig().sensor_noise.position_std,
    )
    assert model.n_x == 17 and model.n_xdot == 16
    assert model.y.keys == ["Root::clean_y", "Root::y"]


def test_casadi_symbolic_input_packing() -> None:
    model = fr.runtime.bind(
        fr.compiler.compile(
            fr.compiler.prepare(QuadSystem.build("Root"), settings=fr.ModelSettings()),
            target=fr.targets.casadi,
        )
    )
    for symbol in (ca.SX.sym("command_sx", 4), ca.MX.sym("command_mx", 4)):
        packed = build_input(model, symbol, wind_ned=(1.0, 2.0, 3.0))
        function = ca.Function("pack", [symbol], [packed])
        actual = model.u.read(function(np.arange(4)), by="path")
        np.testing.assert_allclose(
            model.to_numpy(actual["Root::motor_cmds"]).reshape(-1), np.arange(4)
        )
        np.testing.assert_allclose(
            model.to_numpy(actual["Root::wind_ned"]).reshape(-1), [1.0, 2.0, 3.0]
        )


def test_jax_input_packing_jit_vmap_and_gradient() -> None:
    import jax
    import jax.numpy as jnp

    model = fr.runtime.bind(
        fr.compiler.compile(
            fr.compiler.prepare(QuadSystem.build("Root"), settings=fr.ModelSettings()),
            target=fr.targets.jax,
        )
    )

    def pack(command):
        return build_input(model, command)

    batch = jnp.arange(8.0, dtype=jnp.float64).reshape(2, 4)
    actual = jax.jit(jax.vmap(pack))(batch)
    for i in range(2):
        np.testing.assert_allclose(
            model.u.read(actual[i], by="path")["Root::motor_cmds"], batch[i]
        )
    derivative = jax.jacfwd(pack)(batch[0])
    assert np.isfinite(np.asarray(derivative)).all()
    np.testing.assert_allclose(np.asarray(derivative).sum(axis=0), np.ones(4))


def test_relocated_program_graph_and_recording(tmp_path: Path) -> None:
    program = fr.compiler.prepare(
        QuadSystem.build("Root"), settings=fr.ModelSettings(dt=0.005)
    )
    original = fr.runtime.bind(fr.compiler.compile(program, target=fr.targets.numpy))
    saved = fr.artifacts.save(program, output_dir=tmp_path / "saved")
    moved = tmp_path / "moved"
    saved.rename(moved)
    restored = fr.runtime.bind(
        fr.compiler.compile(fr.artifacts.read_program(moved), target=fr.targets.casadi)
    )
    x0 = build_initial_state(original, altitude_agl_m=1.0, motor_rpm=0.0)
    u0 = build_input(original, (-1.0,) * 4, wind_ned=(1.0, 2.0, 3.0))
    expected = original.discrete_fn(
        0.0, x0, original.xd.build(), u0, original.p.default()
    )
    x = build_initial_state(restored, altitude_agl_m=1.0, motor_rpm=0.0)
    u = build_input(restored, (-1.0,) * 4, wind_ned=(1.0, 2.0, 3.0))
    result = restored.discrete_fn(0.0, x, restored.xd.build(), u, restored.p.default())
    for actual, reference in zip(result, expected, strict=True):
        np.testing.assert_allclose(
            restored.to_numpy(actual).reshape(-1), reference, atol=1e-10
        )
    with (
        graph.start(moved, port=0, open_browser=False) as server,
        urlopen(server.url.rstrip("/") + "/api/system", timeout=10) as response,
    ):
        topology = json.load(response)
        assert "Root.rotor" in topology["blocks"]
    recorder = Recorder(original, tmp_path / "record")
    recorder.record(
        0,
        0.005,
        x=expected.x_next,
        xd=expected.xd_next,
        y=expected.y,
        u=u0,
        p=original.p.default(),
        effect=expected.effects,
    )
    recorder.save("sample")
    loaded = Loader(tmp_path / "record", filename="sample", model=original)
    np.testing.assert_allclose(
        loaded.get_x("Root.rb::pos_ned").reshape(-1),
        original.x.read(expected.x_next, by="path")["Root.rb::pos_ned"],
    )
