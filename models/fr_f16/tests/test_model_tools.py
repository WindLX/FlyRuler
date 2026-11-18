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

from fr_f16 import (
    F16Config,
    F16InitialCondition,
    F16Paths,
    F16System,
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
    command = fr.input("u", (4,))
    wind = fr.input("d", (4,))
    noise = fr.input("n", (23,))
    plant = F16System("aircraft")
    extra = _ParentState("extra")
    auxiliary = fr.input("auxiliary", (1,))
    auxiliary >> extra.u
    command >> plant.u
    wind >> plant.d
    noise >> plant.n
    fr.export(
        y=plant.y,
        clean_y=plant.clean_y,
        moment_aero=plant.moment_aero,
        control_actual=plant.control_actual,
        extra=extra.value,
    )


@pytest.fixture(scope="module")
def model() -> RuntimeInstance[NumpyArray]:
    return fr.runtime.bind(
        fr.compiler.compile(
            fr.compiler.prepare(
                F16System.build("DisplayName"), settings=fr.ModelSettings(dt=0.005)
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
    paths = F16Paths("Root.aircraft", io_root="Root")
    x = build_initial_state(
        model,
        initial=F16InitialCondition(pos_ned=(2.0, 3.0, -4.0), vel_body=(1.0, 2.0, 3.0)),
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
    assert set(model.y.keys) == {
        paths.y.measurement,
        paths.y.clean,
        paths.y.moment_aero,
        paths.y.control_actual,
        "Root::extra",
    }


def test_observation_separates_noise_from_truth(
    model: RuntimeInstance[NumpyArray],
) -> None:
    x = build_initial_state(model)
    u = build_input(model, (0.0,) * 4, sensor_noise=(1.0,) * 23)
    result = model.continuous_fn(0.0, x, model.xd.build(), u, model.p.default())
    clean = read_observation(model, result.y, clean=True)
    measured = read_observation(model, result.y)
    np.testing.assert_allclose(
        np.asarray(measured.position_ned) - clean.position_ned,
        F16Config().sensor_noise.position_std,
    )
    assert model.n_x == 27 and model.n_xdot == 26
    assert set(model.y.keys) == {
        "Root::clean_y",
        "Root::y",
        "Root::moment_aero",
        "Root::control_actual",
    }


def test_casadi_symbolic_input_packing() -> None:
    model = fr.runtime.bind(
        fr.compiler.compile(
            fr.compiler.prepare(F16System.build("Root"), settings=fr.ModelSettings()),
            target=fr.targets.casadi,
        )
    )
    for symbol in (ca.SX.sym("command_sx", 4), ca.MX.sym("command_mx", 4)):
        packed = build_input(model, symbol, dryden_noise=(1.0, 2.0, 3.0, 4.0))
        if isinstance(symbol, ca.SX):
            function = ca.Function("pack", [symbol], [packed])
        else:
            function = ca.Function("pack", [symbol], [packed])
        actual = model.u.read(function(np.arange(4)), by="path")
        np.testing.assert_allclose(
            model.to_numpy(actual["Root::u"]).reshape(-1), np.arange(4)
        )
        np.testing.assert_allclose(
            model.to_numpy(actual["Root::d"]).reshape(-1), [1.0, 2.0, 3.0, 4.0]
        )


def test_jax_input_packing_jit_vmap_and_gradient() -> None:
    import jax
    import jax.numpy as jnp

    model = fr.runtime.bind(
        fr.compiler.compile(
            fr.compiler.prepare(F16System.build("Root"), settings=fr.ModelSettings()),
            target=fr.targets.jax,
        )
    )

    def pack(command):
        return build_input(model, command)

    batch = jnp.arange(8.0, dtype=jnp.float64).reshape(2, 4)
    actual = jax.jit(jax.vmap(pack))(batch)
    for i in range(2):
        np.testing.assert_allclose(
            model.u.read(actual[i], by="path")["Root::u"], batch[i]
        )
    derivative = jax.jacfwd(pack)(batch[0])
    assert np.isfinite(np.asarray(derivative)).all()
    np.testing.assert_allclose(np.asarray(derivative).sum(axis=0), np.ones(4))


def test_relocated_program_graph_and_recording(tmp_path: Path) -> None:
    program = fr.compiler.prepare(
        F16System.build("Root"), settings=fr.ModelSettings(dt=0.005)
    )
    original = fr.runtime.bind(fr.compiler.compile(program, target=fr.targets.numpy))
    saved = fr.artifacts.save(program, output_dir=tmp_path / "saved")
    moved = tmp_path / "moved"
    saved.rename(moved)
    restored = fr.runtime.bind(
        fr.compiler.compile(fr.artifacts.read_program(moved), target=fr.targets.casadi)
    )
    x0 = build_initial_state(original)
    u0 = build_input(original, (-1.0,) * 4, dryden_noise=(1.0, 2.0, 3.0, 4.0))
    expected = original.discrete_fn(
        0.0, x0, original.xd.build(), u0, original.p.default()
    )
    x = build_initial_state(restored)
    u = build_input(restored, (-1.0,) * 4, dryden_noise=(1.0, 2.0, 3.0, 4.0))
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
        assert "Root.aero" in topology["blocks"]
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
    assert loaded.time_range == (0.005, 0.005)
    np.testing.assert_allclose(
        loaded.get_x("Root.eom::pos_ned").reshape(-1),
        original.x.read(expected.x_next, by="path")["Root.eom::pos_ned"],
    )
