"""native 标量与批量的可变时长物理流绑定回归。

边界取公开声明、CasADi 编译、原生代码生成与 `flow_fn` 调用。参考解由显式
Euler 一步与段末投影独立给出，不复制生成图；零时长要求返回未投影输入。
"""

from __future__ import annotations

import shutil
from pathlib import Path

import fly_ruler_core as core
import numpy as np
import pytest
from fly_ruler_core import api as fr
from fly_ruler_core import runtime, targets
from fly_ruler_core.codegen.options import CompileOptions
from fly_ruler_core.runtime.batch import _flow_duration_shape, _flow_start_shape
from fly_ruler_core.runtime.native import _flow_duration_buffer, _flow_start_buffer

_LOWER = -1.0
_UPPER = 1.5


@fr.block
def _FlowPlant() -> None:
    """非自治标量状态、离散计数器与段末位置限幅。"""
    u = fr.input("u", 1)
    x = fr.state("x", 1, default=[0.0])
    ticks = fr.dstate("ticks", 1, default=[0.0])
    fr.dynamics({x: u + fr.time()})
    fr.next_step({ticks: ticks + 1.0})
    fr.constrain({x: fr.math.clip(x, _LOWER, _UPPER)})
    fr.output("position", x)


@fr.system
def _FlowSystem() -> None:
    """连接输入并导出连续状态。"""
    u = fr.input("u", 1)
    plant = _FlowPlant("plant")
    u >> plant.u
    fr.export(position=plant.position)


def _euler_flow(position: float, u: float, t0: float, duration: float) -> float:
    """Euler 单步加段末限幅的独立参考解。"""
    return float(np.clip(position + duration * (u + t0), _LOWER, _UPPER))


def _compile_casadi() -> runtime.CasadiModel:
    """以 Euler 整步编译基础流系统；内存编译避免耦合 artifact schema。"""
    return runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                _FlowSystem.build("Root"),
                settings=core.ModelSettings(integrator="euler", dt=0.01),
            ),
            target=targets.casadi,
        )
    )


@pytest.fixture(scope="module")
def casadi_model() -> runtime.CasadiModel:
    if shutil.which("cmake") is None:
        pytest.skip("cmake is not installed")
    return _compile_casadi()


@pytest.fixture(scope="module")
def native_scalar(casadi_model: runtime.CasadiModel) -> runtime.NativeModel:
    return runtime.bind(
        core.compiler.compile(
            casadi_model.program,
            target=targets.NativeTarget(),
            options=CompileOptions(
                prune_unused=casadi_model.target_program.description.prune_unused
            ),
        )
    )


@pytest.fixture(scope="module")
def native_batch(casadi_model: runtime.CasadiModel) -> runtime.BatchModel:
    return runtime.bind(
        core.compiler.compile(
            casadi_model.program,
            target=targets.NativeBatchTarget(batch_size=2, num_threads=1),
            options=CompileOptions(
                prune_unused=casadi_model.target_program.description.prune_unused
            ),
        )
    )


def test_native_scalar_flow_matches_euler_reference_and_projects_endpoint(
    native_scalar: runtime.NativeModel,
) -> None:
    """标量流按行外时长推进，非零段末投影，结果形状保持状态空间。"""
    model = native_scalar
    flow = model.flow_fn
    assert flow is not None
    p = model.p.default()
    xd = model.xd.build({"Root.plant::ticks": [3.0]})
    u = model.u.build({"Root::u": [2.0]})
    for position, duration, t0 in (
        (0.0, 0.0, 0.0),
        (0.0, 0.0037, 0.5),
        (0.2, 0.005, 1.0),
        (2.0, 0.1, 0.0),
    ):
        x = model.x.build({"Root.plant::x": [position]})
        result = flow(t0, x, xd, u, p, duration)
        assert result.shape == (1,)
        np.testing.assert_allclose(
            result, [_euler_flow(position, 2.0, t0, duration)], rtol=0.0, atol=1e-12
        )


def test_native_scalar_zero_flow_returns_unprojected_state(
    native_scalar: runtime.NativeModel,
) -> None:
    """零时长严格恒等：即使状态越界也不求动力学、不投影。"""
    model = native_scalar
    flow = model.flow_fn
    assert flow is not None
    x = model.x.build({"Root.plant::x": [7.5]})
    xd = model.xd.build({"Root.plant::ticks": [0.0]})
    u = model.u.build({"Root::u": [0.0]})
    result = flow(1.5, x, xd, u, model.p.default(), 0.0)
    np.testing.assert_array_equal(result, np.asarray(x).reshape(1))


def test_native_scalar_flow_rejects_non_scalar_time_and_duration(
    native_scalar: runtime.NativeModel,
) -> None:
    """标量目标拒绝逐行起点与形状不为标量的时长。"""
    model = native_scalar
    flow = model.flow_fn
    assert flow is not None
    x = model.x.build({"Root.plant::x": [0.0]})
    xd = model.xd.build({"Root.plant::ticks": [0.0]})
    u = model.u.build({"Root::u": [0.0]})
    p = model.p.default()
    with pytest.raises(ValueError, match="flow t0"):
        flow(np.array([0.0, 1.0]), x, xd, u, p, 0.01)
    with pytest.raises(ValueError, match="flow duration"):
        flow(0.0, x, xd, u, p, np.array([0.01, 0.02]))


def test_native_batch_flow_reads_per_row_duration_and_time(
    native_batch: runtime.BatchModel,
) -> None:
    """批量流逐行时长且逐行起点按行选取，零行恒等，共享标量被所有行复用。"""
    model = native_batch
    flow = model.flow_fn
    assert flow is not None
    p = model.p.default()
    x = model.x.build({"Root.plant::x": [[0.0], [0.5]]})
    xd = model.xd.build({"Root.plant::ticks": [[0.0], [0.0]]})
    u = model.u.build({"Root::u": [[1.0], [2.0]]})
    duration = np.array([[0.0], [0.01]])
    per_row_t0 = np.array([[1.0], [3.0]])

    per_row = flow(per_row_t0, x, xd, u, p, duration)
    expected_rows = np.array(
        [[_euler_flow(0.0, 1.0, 1.0, 0.0)], [_euler_flow(0.5, 2.0, 3.0, 0.01)]]
    )
    assert per_row.shape == (2, 1)
    np.testing.assert_allclose(per_row, expected_rows, rtol=0.0, atol=1e-12)

    shared = flow(2.0, x, xd, u, p, duration)
    expected_shared = np.array(
        [[_euler_flow(0.0, 1.0, 2.0, 0.0)], [_euler_flow(0.5, 2.0, 2.0, 0.01)]]
    )
    np.testing.assert_allclose(shared, expected_shared, rtol=0.0, atol=1e-12)
    # 起点逐行与共享标量必须给出不同结果，证明逐行起点没有被首行广播。
    assert not np.allclose(per_row, shared)


def test_native_batch_flow_rejects_broadcast_time_and_flat_duration(
    native_batch: runtime.BatchModel,
) -> None:
    """批量流只接受共享标量或 `(B, 1)` 起点，且时长严格为 `(B, 1)`。"""
    model = native_batch
    flow = model.flow_fn
    assert flow is not None
    p = model.p.default()
    x = model.x.build({"Root.plant::x": [[0.0], [0.0]]})
    xd = model.xd.build({"Root.plant::ticks": [[0.0], [0.0]]})
    u = model.u.build({"Root::u": [[0.0], [0.0]]})
    with pytest.raises(ValueError, match="flow t0"):
        flow(np.array([0.0, 1.0]), x, xd, u, p, np.array([[0.01], [0.01]]))
    with pytest.raises(ValueError, match="flow duration"):
        flow(0.0, x, xd, u, p, np.array([0.01, 0.02]))
    for bad in (-0.01, np.nan, np.inf, -np.inf):
        with pytest.raises(ValueError, match="finite|nonnegative"):
            flow(0.0, x, xd, u, p, np.array([[0.01], [bad]]))


def test_flow_start_and_duration_buffers_follow_target_shape_contract() -> None:
    """native 缓冲区助手按标量/批量目标分别接受共享标量或 `(B, 1)`。"""
    np.testing.assert_array_equal(_flow_start_buffer(0.5, None), np.array([0.5]))
    np.testing.assert_array_equal(
        _flow_start_buffer(np.array([[1.0], [2.0]]), 2), np.array([[1.0], [2.0]])
    )
    with pytest.raises(ValueError, match="flow t0"):
        _flow_start_buffer(np.array([0.5]), None)
    with pytest.raises(ValueError, match="flow t0"):
        _flow_start_buffer(np.array([1.0, 2.0]), 2)

    np.testing.assert_array_equal(_flow_duration_buffer(0.01, None), np.array([0.01]))
    np.testing.assert_array_equal(
        _flow_duration_buffer(np.array([[0.01], [0.02]]), 2),
        np.array([[0.01], [0.02]]),
    )
    with pytest.raises(ValueError, match="flow duration"):
        _flow_duration_buffer(np.array([[0.01], [0.02]]), None)
    with pytest.raises(ValueError, match="flow duration"):
        _flow_duration_buffer(np.array([0.01, 0.02]), 2)


def test_batch_flow_shape_helpers_accept_shared_or_row_time() -> None:
    """批量形状助手允许共享标量或逐行起点，时长只允许 `(B, 1)`。"""
    _flow_start_shape(0.5, 3)
    _flow_start_shape(np.zeros((3, 1)), 3)
    with pytest.raises(ValueError, match="flow t0"):
        _flow_start_shape(np.zeros((3,)), 3)
    _flow_duration_shape(np.zeros((3, 1)), 3)
    with pytest.raises(ValueError, match="flow duration"):
        _flow_duration_shape(np.zeros((3,)), 3)


# ---------------------------------------------------------------------------
# RK4 非自治流：逐行时长、数字保持与 native 标量一致
# ---------------------------------------------------------------------------

_RK4_DURATION = np.array([[0.0], [0.0037], [0.005], [0.01]])
_RK4_TIME = np.array([[0.3], [1.1], [2.4], [5.0]])
_RK4_INPUT = np.array([[2.0], [-0.5], [1.5], [0.0]])
_RK4_HELD = np.array([[1.0], [2.0], [-3.0], [0.25]])
_RK4_STATE = np.array([[0.5], [1.0], [-2.0], [3.0]])


@fr.block
def _Rk4Plant() -> None:
    """非自治连续状态，离散计数参与 RHS；流只读不推进数字状态。"""
    u = fr.input("u", 1)
    x = fr.state("x", 1, default=[0.0])
    held = fr.dstate("held", 1, default=[0.0])
    fr.dynamics({x: u + held + fr.time()})
    fr.next_step({held: held + 1.0})
    fr.output("y", x)


@fr.system
def _Rk4System() -> None:
    """连接输入并导出连续状态。"""
    u = fr.input("u", 1)
    plant = _Rk4Plant("plant")
    u >> plant.u
    fr.export(y=plant.y)


def _rk4_time_forcing_reference(
    position: float, u: float, held: float, t0: float, duration: float
) -> float:
    """ẋ = u + xd + t 的独立解析解，经典 RK4 对线性被积函数精确。"""
    return position + duration * (u + held + t0) + 0.5 * duration * duration


@pytest.fixture(scope="module")
def rk4_casadi() -> runtime.CasadiModel:
    if shutil.which("cmake") is None:
        pytest.skip("cmake is not installed")
    return runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                _Rk4System.build("Root"),
                settings=core.ModelSettings(integrator="rk4", dt=0.01),
            ),
            target=targets.casadi,
        )
    )


@pytest.fixture(scope="module")
def rk4_native_scalar(rk4_casadi: runtime.CasadiModel) -> runtime.NativeModel:
    return runtime.bind(
        core.compiler.compile(
            rk4_casadi.program,
            target=targets.NativeTarget(),
            options=CompileOptions(
                prune_unused=rk4_casadi.target_program.description.prune_unused
            ),
        )
    )


@pytest.fixture(scope="module")
def rk4_native_batch(rk4_casadi: runtime.CasadiModel) -> runtime.BatchModel:
    return runtime.bind(
        core.compiler.compile(
            rk4_casadi.program,
            target=targets.NativeBatchTarget(batch_size=4, num_threads=2),
            options=CompileOptions(
                prune_unused=rk4_casadi.target_program.description.prune_unused
            ),
        )
    )


def test_native_batch_rk4_nonautonomous_matches_analytic_and_scalar(
    rk4_native_batch: runtime.BatchModel, rk4_native_scalar: runtime.NativeModel
) -> None:
    """四行逐行时长与起点：零行恒等，其余与解析解及 native 标量一致。"""
    batch = rk4_native_batch
    x = batch.x.build({"Root.plant::x": _RK4_STATE})
    xd = batch.xd.build({"Root.plant::held": _RK4_HELD})
    u = batch.u.build({"Root::u": _RK4_INPUT})
    result = batch.flow_fn(_RK4_TIME, x, xd, u, batch.p.default(), _RK4_DURATION)
    expected = np.array(
        [
            [
                _rk4_time_forcing_reference(
                    state[0], input_value[0], held[0], t0[0], duration[0]
                )
            ]
            for state, input_value, held, t0, duration in zip(
                _RK4_STATE, _RK4_INPUT, _RK4_HELD, _RK4_TIME, _RK4_DURATION, strict=True
            )
        ]
    )
    np.testing.assert_allclose(result, expected, rtol=0.0, atol=1e-12)
    np.testing.assert_array_equal(result[0], _RK4_STATE[0])

    scalar = rk4_native_scalar
    p = scalar.p.default()
    for row in range(4):
        single = scalar.flow_fn(
            float(_RK4_TIME[row, 0]),
            _RK4_STATE[row],
            _RK4_HELD[row],
            _RK4_INPUT[row],
            p,
            float(_RK4_DURATION[row, 0]),
        )
        np.testing.assert_allclose(single, result[row], rtol=1e-10, atol=1e-12)


def test_native_flow_reads_but_does_not_advance_discrete_state(
    rk4_native_scalar: runtime.NativeModel,
) -> None:
    """流按给定 xd 求值且可重复；一步离散推进恰好把计数加一。"""
    model = rk4_native_scalar
    p = model.p.default()
    x = model.x.build({"Root.plant::x": [0.0]})
    u = model.u.build({"Root::u": [0.0]})
    low = model.xd.build({"Root.plant::held": [1.0]})
    high = model.xd.build({"Root.plant::held": [5.0]})

    first = model.flow_fn(0.0, x, low, u, p, 0.01)
    second = model.flow_fn(0.0, x, low, u, p, 0.01)
    np.testing.assert_array_equal(first, second)
    np.testing.assert_allclose(
        first, [_rk4_time_forcing_reference(0.0, 0.0, 1.0, 0.0, 0.01)], atol=1e-12
    )
    with_high = model.flow_fn(0.0, x, high, u, p, 0.01)
    assert not np.allclose(first, with_high)

    stepped = model.discrete_fn(0.0, x, low, u, p)
    np.testing.assert_allclose(
        model.to_numpy(stepped.xd_next), [2.0], rtol=0.0, atol=0.0
    )


@pytest.mark.skipif(shutil.which("cmake") is None, reason="cmake is not installed")
def test_native_flow_survives_native_save_and_load(
    rk4_native_scalar: runtime.NativeModel,
    rk4_native_batch: runtime.BatchModel,
    tmp_path: Path,
) -> None:
    """native 标量与批量保存加载后仍可按行推进流。"""
    saved_scalar = core.artifacts.save(
        rk4_native_scalar.target_program, output_dir=tmp_path / "scalar"
    )
    loaded_scalar = runtime.bind(saved_scalar)
    p = loaded_scalar.p.default()
    loaded_result = loaded_scalar.flow_fn(
        0.3, _RK4_STATE[0], _RK4_HELD[0], _RK4_INPUT[0], p, 0.01
    )
    source_result = rk4_native_scalar.flow_fn(
        0.3, _RK4_STATE[0], _RK4_HELD[0], _RK4_INPUT[0], p, 0.01
    )
    np.testing.assert_allclose(loaded_result, source_result, rtol=0.0, atol=1e-12)

    saved_batch = core.artifacts.save(
        rk4_native_batch.target_program, output_dir=tmp_path / "batch"
    )
    loaded_batch = runtime.bind(saved_batch)
    x = loaded_batch.x.build({"Root.plant::x": _RK4_STATE})
    xd = loaded_batch.xd.build({"Root.plant::held": _RK4_HELD})
    u = loaded_batch.u.build({"Root::u": _RK4_INPUT})
    batch_result = loaded_batch.flow_fn(
        _RK4_TIME, x, xd, u, loaded_batch.p.default(), _RK4_DURATION
    )
    assert batch_result.shape == (4, 1)
    np.testing.assert_allclose(
        batch_result[1],
        [
            _rk4_time_forcing_reference(
                _RK4_STATE[1, 0],
                _RK4_INPUT[1, 0],
                _RK4_HELD[1, 0],
                _RK4_TIME[1, 0],
                _RK4_DURATION[1, 0],
            )
        ],
        rtol=0.0,
        atol=1e-12,
    )


# ---------------------------------------------------------------------------
# SO3 流：独立解析旋转、零时长原存储恒等与多目标一致
# ---------------------------------------------------------------------------

_SO3_OMEGA = np.array([0.0, 0.0, 0.8])
_SO3_Q0 = np.array([np.cos(0.3), 0.0, np.sin(0.3), 0.0])


@fr.block
def _SO3Plant() -> None:
    """单位四元数状态，本体角速率为输入。"""
    q = fr.state("q", (4,), manifold="SO3")
    omega = fr.input("omega", 3)
    fr.dynamics({q: omega})
    fr.output("q_out", q)


@fr.system
def _SO3System() -> None:
    """连接角速率并导出四元数。"""
    omega = fr.input("omega", 3)
    plant = _SO3Plant("plant")
    omega >> plant.omega
    fr.export(q_out=plant.q_out)


def _quat_multiply(q1: np.ndarray, q2: np.ndarray) -> np.ndarray:
    """标量在前的 Hamilton 积，独立于生成代码。"""
    w1, x1, y1, z1 = q1
    w2, x2, y2, z2 = q2
    return np.array(
        [
            w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2,
            w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2,
            w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2,
            w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2,
        ]
    )


def _quat_exp(phi: np.ndarray) -> np.ndarray:
    """旋转向量到单位四元数的指数映射。"""
    theta = float(np.linalg.norm(phi))
    if theta < 1e-15:
        return np.array([1.0, 0.0, 0.0, 0.0])
    axis = phi / theta
    return np.concatenate([[np.cos(0.5 * theta)], np.sin(0.5 * theta) * axis])


def _so3_reference(q0: np.ndarray, omega: np.ndarray, duration: float) -> np.ndarray:
    """常值本体角速率下的解析右复合旋转：q0 ⊗ Exp(ω·duration)。"""
    return _quat_multiply(q0, _quat_exp(omega * duration))


@pytest.fixture(scope="module")
def so3_casadi() -> runtime.CasadiModel:
    if shutil.which("cmake") is None:
        pytest.skip("cmake is not installed")
    return runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                _SO3System.build("Root"),
                settings=core.ModelSettings(integrator="rk4", dt=0.01),
            ),
            target=targets.casadi,
        )
    )


@pytest.fixture(scope="module")
def so3_native_scalar(so3_casadi: runtime.CasadiModel) -> runtime.NativeModel:
    return runtime.bind(
        core.compiler.compile(
            so3_casadi.program,
            target=targets.NativeTarget(),
            options=CompileOptions(
                prune_unused=so3_casadi.target_program.description.prune_unused
            ),
        )
    )


@pytest.fixture(scope="module")
def so3_native_batch(so3_casadi: runtime.CasadiModel) -> runtime.BatchModel:
    return runtime.bind(
        core.compiler.compile(
            so3_casadi.program,
            target=targets.NativeBatchTarget(batch_size=2, num_threads=1),
            options=CompileOptions(
                prune_unused=so3_casadi.target_program.description.prune_unused
            ),
        )
    )


def test_native_so3_flow_matches_analytic_rotation_and_zero_identity(
    so3_native_scalar: runtime.NativeModel,
) -> None:
    """非零角速率匹配解析右复合；零时长返回未归一化的原存储。"""
    model = so3_native_scalar
    p = model.p.default()
    xd = model.xd.build({})
    u = model.u.build({"Root::omega": _SO3_OMEGA})

    duration = 0.2
    x = model.x.build({"Root.plant::q": _SO3_Q0})
    flowed = model.flow_fn(0.0, x, xd, u, p, duration)
    np.testing.assert_allclose(
        flowed, _so3_reference(_SO3_Q0, _SO3_OMEGA, duration), rtol=1e-9, atol=1e-10
    )
    np.testing.assert_allclose(float(np.linalg.norm(flowed)), 1.0, atol=1e-10)

    unnormalized = np.array([2.0, 0.0, 0.0, 0.0])
    identity = model.flow_fn(
        0.0, model.x.build({"Root.plant::q": unnormalized}), xd, u, p, 0.0
    )
    np.testing.assert_array_equal(identity, unnormalized)


def test_native_so3_flow_agrees_across_scalar_batch_and_casadi(
    so3_casadi: runtime.CasadiModel,
    so3_native_scalar: runtime.NativeModel,
    so3_native_batch: runtime.BatchModel,
) -> None:
    """同一非零角速率在 CasADi、native 标量与批量逐行上一致。"""
    duration = 0.13
    casadi_result = so3_casadi.to_numpy(
        so3_casadi.flow_fn(
            0.0,
            so3_casadi.x.build({"Root.plant::q": _SO3_Q0}),
            so3_casadi.xd.build({}),
            so3_casadi.u.build({"Root::omega": _SO3_OMEGA}),
            so3_casadi.p.default(),
            duration,
        )
    ).reshape(-1)
    scalar_result = np.asarray(
        so3_native_scalar.flow_fn(
            0.0,
            so3_native_scalar.x.build({"Root.plant::q": _SO3_Q0}),
            so3_native_scalar.xd.build({}),
            so3_native_scalar.u.build({"Root::omega": _SO3_OMEGA}),
            so3_native_scalar.p.default(),
            duration,
        )
    ).reshape(-1)
    np.testing.assert_allclose(scalar_result, casadi_result, rtol=1e-10, atol=1e-12)

    rows = np.array([_SO3_Q0, _quat_multiply(_SO3_Q0, _quat_exp(_SO3_OMEGA * 0.05))])
    batch = so3_native_batch
    batch_result = batch.flow_fn(
        np.array([[0.1], [0.2]]),
        batch.x.build({"Root.plant::q": rows}),
        batch.xd.build({}),
        batch.u.build({"Root::omega": np.tile(_SO3_OMEGA, (2, 1))}),
        batch.p.default(),
        np.full((2, 1), duration),
    )
    for row in range(2):
        np.testing.assert_allclose(
            batch_result[row],
            _so3_reference(rows[row], _SO3_OMEGA, duration),
            rtol=1e-9,
            atol=1e-10,
        )


def test_native_so3_flow_composes_unit_trajectory(
    so3_native_scalar: runtime.NativeModel,
) -> None:
    """连续流复合多步等于解析旋转 N·ω·h，且每步保持单位长度。"""
    model = so3_native_scalar
    p = model.p.default()
    xd = model.xd.build({})
    u = model.u.build({"Root::omega": _SO3_OMEGA})
    duration = 0.01
    steps = 25
    current = model.x.build({"Root.plant::q": _SO3_Q0})
    for _ in range(steps):
        current = model.flow_fn(0.0, current, xd, u, p, duration)
        np.testing.assert_allclose(float(np.linalg.norm(current)), 1.0, atol=1e-10)
    np.testing.assert_allclose(
        current,
        _so3_reference(_SO3_Q0, _SO3_OMEGA, duration * steps),
        rtol=1e-9,
        atol=1e-10,
    )


# ---------------------------------------------------------------------------
# 一步函数的逐行起点时间：连续、离散与约束共享逐行时间选取
# ---------------------------------------------------------------------------


def test_native_batch_step_reads_per_row_time(native_batch: runtime.BatchModel) -> None:
    """批量一步函数按行选取起点时间，零时长之外的逐行结果与共享标量不同。"""
    model = native_batch
    x = model.x.build({"Root.plant::x": [[0.0], [0.0]]})
    xd = model.xd.build({"Root.plant::ticks": [[0.0], [0.0]]})
    u = model.u.build({"Root::u": [[1.0], [2.0]]})
    p = model.p.default()
    per_row_time = np.array([[1.0], [3.0]])

    continuous = model.continuous_fn(per_row_time, x, xd, u, p)
    np.testing.assert_allclose(
        continuous.xdot, np.array([[2.0], [5.0]]), rtol=0.0, atol=1e-12
    )
    discrete = model.discrete_fn(per_row_time, x, xd, u, p)
    np.testing.assert_allclose(
        discrete.x_next,
        np.array(
            [
                [_euler_flow(0.0, 1.0, 1.0, 0.01)],
                [_euler_flow(0.0, 2.0, 3.0, 0.01)],
            ]
        ),
        rtol=0.0,
        atol=1e-12,
    )
    constrained = model.constrain_fn(per_row_time, x, xd, u, p)
    np.testing.assert_allclose(
        constrained, np.array([[0.0], [0.0]]), rtol=0.0, atol=1e-12
    )

    shared = model.continuous_fn(2.0, x, xd, u, p)
    np.testing.assert_allclose(
        shared.xdot, np.array([[3.0], [4.0]]), rtol=0.0, atol=1e-12
    )
    # 逐行时间与共享标量必须给出不同结果，证明首行时间没有被广播。
    assert not np.allclose(continuous.xdot, shared.xdot)
