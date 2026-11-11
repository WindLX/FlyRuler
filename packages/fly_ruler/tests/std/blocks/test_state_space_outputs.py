"""四个状态空间 Block 的 x_out、单位、提交时序及外部状态反馈调度。"""

import numpy as np
import pytest
from fly_ruler_core import ModelSettings, OperationContext, runtime, targets
from fly_ruler_core import api as fr
from fly_ruler_core import compiler as compilation
from fly_ruler_std.blocks import continous as ct
from fly_ruler_std.blocks import discrete as dt


@pytest.fixture(scope="module", autouse=True)
def jax_double_precision():
    import jax

    with jax.enable_x64():
        yield


def source(discrete, lpv, feedback=False):
    namespace = dt if discrete else ct
    if lpv:
        cfg = namespace.LPVStateSpaceConfig(
            grids=(np.array([0.0, 2.0]),),
            A=np.array([[[0.0]], [[1.0]]]),
            B=np.ones((2, 1, 1)),
            C=np.ones((2, 1, 1)),
            D=np.zeros((2, 1, 1)),
            sparse=True,
            x_unit="m",
            state_name="position",
        )
    else:
        cfg = namespace.StateSpaceConfig(
            A=[[0.5]],
            B=[[1.0]],
            C=[[1.0]],
            D=[[0.0]],
            sparse=True,
            x_unit="m",
            state_name="position",
        )

    @fr.block
    def Schedule():
        x = fr.input("x", (1,))
        fr.output("rho", x * x)

    @fr.system
    def System():
        u = fr.input("u", (1,))
        plant = (
            namespace.LPVStateSpace("plant", cfg)
            if lpv
            else namespace.StateSpace("plant", cfg)
        )
        u >> plant.u
        if lpv:
            if feedback:
                schedule = Schedule("schedule")
                plant.x_out >> schedule.x
                schedule.rho >> plant.rho
            else:
                rho = fr.input("rho", (1,))
                rho >> plant.rho
        fr.export(y=plant.y, x_out=plant.x_out)

    return System.build("Root")


@pytest.mark.parametrize("discrete", [False, True])
@pytest.mark.parametrize("lpv", [False, True])
@pytest.mark.parametrize(
    "target",
    [targets.numpy, targets.casadi, targets.jax, targets.NativeTarget()],
)
def test_x_out_values_units_and_timing(tmp_path, discrete, lpv, target):
    compiler_settings = ModelSettings(dt=0.1, integrator="euler")
    compiler_context = OperationContext(store=tmp_path)
    model_program = compilation.prepare(
        source(discrete, lpv), settings=compiler_settings, context=compiler_context
    )
    model_target = compilation.compile(
        model_program, target=target, context=compiler_context
    )
    model = runtime.bind(model_target)
    state = {"Root.plant::position": [0.3]}
    x = model.x.build({} if discrete else state)
    xd = model.xd.build(state if discrete else {})
    u = model.u.build({"Root::u": [0.7], **({"Root::rho": [1.0]} if lpv else {})})
    held = model.continuous_fn(0.0, x, xd, u, model.p.build())
    np.testing.assert_allclose(
        model.to_numpy(model.y.read(held.y, by="path")["Root::x_out"]).ravel(),
        [0.3],
        atol=1e-12,
    )
    result = model.discrete_fn(0.0, x, xd, u, model.p.build())
    value = model.to_numpy(model.y.read(result.y, by="path")["Root::x_out"]).ravel()
    np.testing.assert_allclose(value, [0.3 if discrete else 0.385], atol=1e-12)
    next_state = result.xd_next if discrete else result.x_next
    np.testing.assert_allclose(
        model.to_numpy(next_state).ravel(), [0.85 if discrete else 0.385], atol=1e-12
    )
    assert (
        next(info.unit for info in model.y.infos if info.path == "Root::x_out") == "m"
    )


@pytest.mark.parametrize("discrete", [False, True])
@pytest.mark.parametrize("target", [targets.numpy, targets.casadi, targets.jax])
def test_external_rho_from_own_x_out(tmp_path, discrete, target):
    compiler_settings = ModelSettings(dt=0.1, integrator="euler")
    compiler_context = OperationContext(store=tmp_path)
    model_program = compilation.prepare(
        source(discrete, True, True),
        settings=compiler_settings,
        context=compiler_context,
    )
    model_target = compilation.compile(
        model_program, target=target, context=compiler_context
    )
    model = runtime.bind(model_target)
    state = {"Root.plant::position": [0.3]}
    x = model.x.build({} if discrete else state)
    xd = model.xd.build(state if discrete else {})
    result = model.discrete_fn(
        0.0, x, xd, model.u.build({"Root::u": [0.7]}), model.p.build()
    )
    # rho=x_out**2，更新值为 .7+.5*x**3；连续版作一次欧拉推进。
    expected = 0.7135 if discrete else 0.37135
    np.testing.assert_allclose(
        model.to_numpy(result.xd_next if discrete else result.x_next).ravel(),
        [expected],
        atol=1e-12,
    )
    outputs = model.y.read(result.y, by="path")
    np.testing.assert_allclose(
        model.to_numpy(outputs["Root::x_out"]).ravel(),
        [0.3 if discrete else expected],
        atol=1e-12,
    )
