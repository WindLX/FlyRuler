from __future__ import annotations

from importlib.util import find_spec
from pathlib import Path
from typing import TypeVar

import fly_ruler_core as core
import numpy as np
import pytest
from fly_ruler_core import api as fr
from fly_ruler_core import runtime, targets
from fly_ruler_core.runtime.backend import JaxArray, NumpyArray

ArrayT = TypeVar("ArrayT")


@fr.block
def _FlowBlock() -> None:
    position = fr.state("position", 1)
    free = fr.state("free", 1)
    ticks = fr.dstate("ticks", 1)
    fr.dynamics({position: 1.0 / position, free: 2.0})
    fr.next_step({ticks: ticks + 1.0})
    fr.constrain({position: fr.math.clip(position, -1.0, 1.5)})
    fr.output("observed", position)


@fr.system
def _FlowSystem() -> None:
    plant = _FlowBlock("plant")
    fr.export(position=plant.observed)


@fr.block
def _TimeFlowBlock() -> None:
    position = fr.state("position", 1)
    count = fr.dstate("count", 1)
    command = fr.input("command", 1)
    fr.dynamics({position: command + fr.time() + count})
    fr.next_step({count: count + 1.0})


@fr.system
def _TimeFlowSystem() -> None:
    command = fr.input("command", 1)
    plant = _TimeFlowBlock("plant")
    command >> plant.command


@fr.block
def _SO3FlowBlock() -> None:
    attitude = fr.state("attitude", (4,), manifold="SO3")
    omega = fr.input("omega", 3)
    fr.dynamics({attitude: omega})


@fr.system
def _SO3FlowSystem() -> None:
    omega = fr.input("omega", 3)
    plant = _SO3FlowBlock("plant")
    omega >> plant.omega


@pytest.mark.parametrize("backend", ["numpy", "casadi", "jax"])
def test_flow_is_runtime_sized_preserves_discrete_state_and_short_circuits_zero(
    backend: str,
) -> None:
    if backend == "casadi" and find_spec("casadi") is None:
        pytest.skip("CasADi is not installed")
    if backend == "jax" and find_spec("jax") is None:
        pytest.skip("JAX is not installed")
    if backend == "numpy":
        _assert_flow_contract(_compile_numpy())
    elif backend == "casadi":
        _assert_flow_contract(_compile_casadi())
    else:
        _assert_flow_contract(_compile_jax())


def _compile_numpy() -> runtime.RuntimeInstance[NumpyArray]:
    """编译 NumPy 后端的流回归模型。"""
    return runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                _FlowSystem.build("Root"),
                settings=core.ModelSettings(dt=0.01, integrator="rk4"),
            ),
            target=targets.numpy,
        )
    )


def _compile_casadi() -> runtime.CasadiModel:
    """编译 CasADi 后端的流回归模型。"""
    return runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                _FlowSystem.build("Root"),
                settings=core.ModelSettings(dt=0.01, integrator="rk4"),
            ),
            target=targets.casadi,
        )
    )


def _compile_jax() -> runtime.RuntimeInstance[JaxArray]:
    """编译 JAX 后端的流回归模型。"""
    return runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                _FlowSystem.build("Root"),
                settings=core.ModelSettings(dt=0.01, integrator="rk4"),
            ),
            target=targets.jax,
        )
    )


def _assert_flow_contract(model: runtime.RuntimeInstance[ArrayT]) -> None:
    """验证运行时流时长、零流恒等与固定步离散提交。"""
    x = model.x.build({"Root.plant::position": [0.0], "Root.plant::free": [0.4]})
    xd = model.xd.build({"Root.plant::ticks": [4.0]})
    u = model.u.build({})
    p = model.p.default()
    flow_fn = model.flow_fn

    zero = flow_fn(0.0, x, xd, u, p, 0.0)
    np.testing.assert_array_equal(np.asarray(zero), np.asarray(x))

    x = model.x.build({"Root.plant::position": [2.0], "Root.plant::free": [0.4]})
    flowed = flow_fn(0.0, x, xd, u, p, 0.1)
    flowed_values = model.x.read(flowed)
    np.testing.assert_allclose(
        model.to_numpy(flowed_values["position"]).reshape(-1),
        [1.5],
        rtol=0.0,
        atol=1e-12,
    )
    np.testing.assert_allclose(
        model.to_numpy(flowed_values["free"]).reshape(-1),
        [0.6],
        rtol=0.0,
        atol=1e-12,
    )

    step = model.discrete_fn(0.0, x, xd, u, p)
    step_values = model.x.read(step.x_next)
    np.testing.assert_allclose(
        model.to_numpy(step_values["position"]).reshape(-1),
        [1.5],
        rtol=0.0,
        atol=1e-12,
    )
    np.testing.assert_allclose(
        model.to_numpy(step_values["free"]).reshape(-1),
        [0.42],
        rtol=0.0,
        atol=1e-12,
    )
    ticks = model.xd.read(step.xd_next)["ticks"]
    np.testing.assert_allclose(
        model.to_numpy(ticks).reshape(-1), [5.0], rtol=0.0, atol=0.0
    )


@pytest.mark.parametrize("backend", ["numpy", "casadi", "jax"])
@pytest.mark.parametrize("tau", [0.0, 0.0037, 0.005, 0.01])
def test_non_autonomous_rk4_flow_splits_runtime_duration_and_holds_discrete_state(
    backend: str, tau: float
) -> None:
    """两段 RK4 流在切换时刻取绝对时间，并保持旧离散状态。"""
    if backend == "jax" and find_spec("jax") is None:
        pytest.skip("JAX is not installed")
    spec_settings, spec_options, spec_context = (
        core.ModelSettings(dt=0.01, integrator="rk4"),
        core.CompileOptions(),
        core.OperationContext(),
    )
    source = _TimeFlowSystem.build("Root")
    if backend == "numpy":
        _assert_time_split(
            runtime.bind(
                core.compiler.compile(
                    core.compiler.prepare(
                        source, settings=spec_settings, context=spec_context
                    ),
                    target=targets.numpy,
                    options=spec_options,
                    context=spec_context,
                )
            ),
            tau,
        )
    elif backend == "casadi":
        _assert_time_split(
            runtime.bind(
                core.compiler.compile(
                    core.compiler.prepare(
                        source, settings=spec_settings, context=spec_context
                    ),
                    target=targets.casadi,
                    options=spec_options,
                    context=spec_context,
                )
            ),
            tau,
        )
    else:
        _assert_time_split(
            runtime.bind(
                core.compiler.compile(
                    core.compiler.prepare(
                        source, settings=spec_settings, context=spec_context
                    ),
                    target=targets.jax,
                    options=spec_options,
                    context=spec_context,
                )
            ),
            tau,
        )


def _assert_time_split(model: runtime.RuntimeInstance[ArrayT], tau: float) -> None:
    """核对一组 RK4 分段时长与非自治解析积分。"""
    t0 = 0.2
    dt = model.dt
    x0 = model.x.build({"Root.plant::position": [0.7]})
    xd0 = model.xd.build({"Root.plant::count": [3.0]})
    old_u = model.u.build({"command": [2.0]})
    new_u = model.u.build({"command": [4.0]})
    p = model.p.default()
    x_switch = model.flow_fn(t0, x0, xd0, old_u, p, tau)
    x_next = model.flow_fn(t0 + tau, x_switch, xd0, new_u, p, dt - tau)

    expected = 0.7 + 2.0 * tau + 4.0 * (dt - tau) + t0 * dt + dt**2 / 2 + 3.0 * dt
    np.testing.assert_allclose(
        model.to_numpy(x_next).reshape(-1), [expected], rtol=0.0, atol=1e-12
    )
    np.testing.assert_array_equal(model.to_numpy(xd0).reshape(-1), [3.0])


@pytest.mark.parametrize("backend", ["numpy", "casadi", "jax"])
def test_so3_flow_preserves_zero_duration_and_integrates_nonzero_rate(
    backend: str,
) -> None:
    """RKMK 流在零时长保留存储值，并按时长复合非零角速度。"""
    if backend == "casadi" and find_spec("casadi") is None:
        pytest.skip("CasADi is not installed")
    if backend == "jax" and find_spec("jax") is None:
        pytest.skip("JAX is not installed")
    spec_settings, spec_options, spec_context = (
        core.ModelSettings(dt=0.01, integrator="rk4", so3_integrator="rkmk"),
        core.CompileOptions(),
        core.OperationContext(),
    )
    source = _SO3FlowSystem.build("Root")
    if backend == "numpy":
        _assert_so3_flow(
            runtime.bind(
                core.compiler.compile(
                    core.compiler.prepare(
                        source, settings=spec_settings, context=spec_context
                    ),
                    target=targets.numpy,
                    options=spec_options,
                    context=spec_context,
                )
            )
        )
    elif backend == "casadi":
        _assert_so3_flow(
            runtime.bind(
                core.compiler.compile(
                    core.compiler.prepare(
                        source, settings=spec_settings, context=spec_context
                    ),
                    target=targets.casadi,
                    options=spec_options,
                    context=spec_context,
                )
            )
        )
    else:
        _assert_so3_flow(
            runtime.bind(
                core.compiler.compile(
                    core.compiler.prepare(
                        source, settings=spec_settings, context=spec_context
                    ),
                    target=targets.jax,
                    options=spec_options,
                    context=spec_context,
                )
            )
        )


def _assert_so3_flow(model: runtime.RuntimeInstance[ArrayT]) -> None:
    """核对 RKMK 零流恒等与常角速度解析旋转。"""
    xd = model.xd.build()
    u = model.u.build({"Root::omega": [0.0, 0.0, 1.25]})
    p = model.p.default()
    invalid_unit = model.x.build({"Root.plant::attitude": [2.0, 0.0, 0.0, 0.0]})
    unchanged = model.flow_fn(0.0, invalid_unit, xd, u, p, 0.0)
    np.testing.assert_array_equal(
        model.to_numpy(unchanged), model.to_numpy(invalid_unit)
    )

    identity = model.x.build({"Root.plant::attitude": [1.0, 0.0, 0.0, 0.0]})
    duration_s = 0.4
    rotated = model.flow_fn(0.0, identity, xd, u, p, duration_s)
    half_angle = 1.25 * duration_s / 2.0
    np.testing.assert_allclose(
        model.to_numpy(rotated).reshape(-1),
        [np.cos(half_angle), 0.0, 0.0, np.sin(half_angle)],
        rtol=1e-10,
        atol=1e-10,
    )


def test_casadi_flow_duration_jacobian_matches_central_difference(
    tmp_path: Path,
) -> None:
    """CasADi 流时长导数在正时长光滑点匹配中心差分。"""
    if find_spec("casadi") is None:
        pytest.skip("CasADi is not installed")
    import casadi as ca
    from fly_ruler_core.artifacts.casadi import (
        _graph_serializations,
        _persist_graph,
        _read_graph,
    )

    spec_settings, spec_options, spec_context = (
        core.ModelSettings(dt=0.01, integrator="rk4"),
        core.CompileOptions(),
        core.OperationContext(),
    )
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                _TimeFlowSystem.build("Root"),
                settings=spec_settings,
                context=spec_context,
            ),
            target=targets.casadi,
            options=spec_options,
            context=spec_context,
        )
    )
    duration_s = ca.SX.sym("duration_s")
    x = model.sx.x.build({"Root.plant::position": [0.7]})
    xd = model.sx.xd.build({"Root.plant::count": [3.0]})
    u = model.sx.u.build({"command": [2.0]})
    p = model.sx.p.default()
    flow_value = model.sx.flow_fn(0.2, x, xd, u, p, duration_s)
    derivative = ca.jacobian(flow_value, duration_s)
    derivative_fn = ca.Function("flow_duration_derivative", [duration_s], [derivative])

    duration_value = 0.004
    epsilon = 1e-6
    x0 = model.x.build({"Root.plant::position": [0.7]})
    xd0 = model.xd.build({"Root.plant::count": [3.0]})
    u0 = model.u.build({"command": [2.0]})
    p0 = model.p.default()
    plus = model.to_numpy(model.flow_fn(0.2, x0, xd0, u0, p0, duration_value + epsilon))
    minus = model.to_numpy(
        model.flow_fn(0.2, x0, xd0, u0, p0, duration_value - epsilon)
    )
    finite_difference = (plus - minus) / (2.0 * epsilon)
    automatic = np.asarray(derivative_fn(duration_value)).reshape(-1)
    np.testing.assert_allclose(
        automatic, finite_difference.reshape(-1), rtol=1e-9, atol=1e-9
    )

    serializations = _graph_serializations(model.function_set.graph)
    assert len(serializations) == 5
    files = _persist_graph(model.function_set.graph, tmp_path)
    from fly_ruler_core.runtime.casadi import _bind_graph

    restored = _bind_graph(_read_graph(files), model.functions.default_p_fn)
    assert restored.numeric.observe_fn is not None
    np.testing.assert_allclose(
        model.to_numpy(restored.numeric.observe_fn(0.2, x0, xd0, u0, p0)),
        model.to_numpy(model.observe_fn(0.2, x0, xd0, u0, p0)),
        rtol=0.0,
        atol=0.0,
    )
    assert restored.numeric.flow_fn is not None
    restored_value = restored.numeric.flow_fn(0.2, x0, xd0, u0, p0, duration_value)
    np.testing.assert_allclose(
        model.to_numpy(restored_value),
        model.to_numpy(model.flow_fn(0.2, x0, xd0, u0, p0, duration_value)),
        rtol=0.0,
        atol=0.0,
    )


def test_casadi_flow_is_available_from_sx_and_mx_views() -> None:
    if find_spec("casadi") is None:
        pytest.skip("CasADi is not installed")
    import casadi as ca

    model = _compile_casadi()
    sx_result = model.sx.flow_fn(
        0.0,
        ca.SX.sym("x", model.n_x),
        ca.SX.sym("xd", model.n_xd),
        ca.SX.sym("u", model.n_u),
        model.sx.p.default(),
        ca.SX.sym("duration"),
    )
    mx_result = model.mx.flow_fn(
        0.0,
        ca.MX.sym("x_mx", model.n_x),
        ca.MX.sym("xd_mx", model.n_xd),
        ca.MX.sym("u_mx", model.n_u),
        model.mx.p.default(),
        ca.MX.sym("duration_mx"),
    )
    assert isinstance(sx_result, ca.SX)
    assert isinstance(mx_result, ca.MX)


@pytest.mark.parametrize("symbolic_view", ["sx", "mx"])
def test_symbolic_zero_flow_skips_invalid_dynamics_in_generated_c(
    tmp_path: Path, symbolic_view: str
) -> None:
    """零流 C 调用不触发 RHS 的除零，而非计算后仅选择恒等输出。"""
    import shutil
    import subprocess

    import casadi as ca

    compiler = shutil.which("cc")
    if compiler is None:
        pytest.skip("C compiler is not installed")
    model = _compile_casadi()
    view = model.sx if symbolic_view == "sx" else model.mx
    symbol = ca.SX.sym if symbolic_view == "sx" else ca.MX.sym
    x = symbol("x", model.n_x)
    duration = symbol("duration")
    result = view.flow_fn(
        0.0, x, view.xd.build(), view.u.build(), view.p.default(), duration
    )
    function = ca.Function("zero_flow", [x, duration], [result])
    generator = ca.CodeGenerator("zero_flow.c", {"with_header": True})
    generator.add(function)
    generator.generate(str(tmp_path) + "/")
    # 使用平台自己的 FE_* 常量，直接检查该数值图的 C 调用浮点异常标志。
    # position=0 使任何实际 RHS 求值都产生除零；输出应严格保留两个零。
    probe = tmp_path / "probe.c"
    probe.write_text(
        """
#include <fenv.h>
#include <stdio.h>
#include <stdlib.h>
#include "zero_flow.h"
int main(void) {
    casadi_int na, nr, ni, nw;
    zero_flow_work(&na, &nr, &ni, &nw);
    const casadi_real **args = calloc(na, sizeof(*args));
    casadi_real **results = calloc(nr, sizeof(*results));
    casadi_int *iw = calloc(ni + 1, sizeof(*iw));
    casadi_real *w = calloc(nw + 1, sizeof(*w));
    casadi_real x[2] = {0, 0}, h = 0, out[2] = {-1, -1};
    args[0] = x; args[1] = &h; results[0] = out;
    zero_flow_incref();
    int memory = zero_flow_checkout();
    feclearexcept(FE_ALL_EXCEPT);
    int status = zero_flow(args, results, iw, w, memory);
    int exceptions = fetestexcept(FE_INVALID | FE_DIVBYZERO);
    zero_flow_release(memory);
    zero_flow_decref();
    free(args); free(results); free(iw); free(w);
    printf("status=%d exceptions=%d endpoint=%g,%g\\n",
           status, exceptions, out[0], out[1]);
    return status != 0 || exceptions != 0 || out[0] != 0 || out[1] != 0;
}
"""
    )
    executable = tmp_path / "probe"
    subprocess.run(
        [
            compiler,
            "-O0",
            str(tmp_path / "zero_flow.c"),
            str(probe),
            "-lm",
            "-o",
            str(executable),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    completed = subprocess.run([str(executable)], capture_output=True, text=True)
    assert completed.returncode == 0, completed.stdout + completed.stderr
