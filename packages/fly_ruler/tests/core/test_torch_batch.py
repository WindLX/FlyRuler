"""`TorchModel.batched` 统一批量视图的公开契约回归。

覆盖批量视图的 provenance 与打包约定（`x`、`xd` 逐行，`u`、`p` 共享或逐行）、
一步与流函数的逐行时间、自动微分、零时长的恒等与梯度跳过，以及保存加载往返。
参考解由独立解析式与标量模型逐行给出，不复制生成图。

Note:
    运行方式：just test-python-one tests/core/test_torch_batch.py。
"""

from __future__ import annotations

from pathlib import Path

import fly_ruler_core as fr
import numpy as np
import pytest
from fly_ruler_core.runtime.batch import BatchVariableView
from fly_ruler_core.runtime.model import TargetKind
from fly_ruler_core.runtime.variable import VariableInfo

_TOL = {"rtol": 1e-5, "atol": 1e-6}
_LOWER = -1.0
_UPPER = 1.5


def _torch():
    """返回 torch 模块，未安装 torch extra 时跳过当前测试。"""
    return pytest.importorskip("torch", reason="torch extra is required")


@fr.block
def _Plant() -> None:
    """标量状态、离散计数与段末限幅，用于验证批量契约。"""
    u = fr.input("u", 1)
    x = fr.state("x", 1, default=[0.0])
    ticks = fr.dstate("ticks", 1, default=[0.0])
    fr.dynamics({x: u + fr.time()})
    fr.next_step({ticks: ticks + 1.0})
    fr.constrain({x: fr.math.clip(x, _LOWER, _UPPER)})
    fr.output("position", x)


@fr.system
def _System() -> None:
    """连接输入并导出位置。"""
    u = fr.input("u", 1)
    plant = _Plant("plant")
    u >> plant.u
    fr.export(position=plant.position)


def _compile(dtype: str = "float32") -> fr.TorchModel:
    """编译固定步长 Euler 的标量 Torch 模型。"""
    _torch()
    return fr.Compiler(
        fr.CompilerSpec(integrator="euler", dt=0.01, cache_policy="off")
    ).compile(_System.build("Root"), target=fr.targets.TorchTarget(dtype=dtype))


def _euler(x: float, u: float, t0: float, duration: float) -> float:
    """Euler 单步加段末限幅的独立参考解。"""
    return float(np.clip(x + duration * (u + t0), _LOWER, _UPPER))


def test_torch_batch_provenance_and_input_packaging() -> None:
    """批量视图标记为 python_batch，`u` 允许共享而 `x` 必须逐行。"""
    batch = _compile().batched(batch_size=3)
    assert isinstance(batch, fr.BatchModel)
    assert batch.provenance.kind is TargetKind.PYTHON_BATCH
    assert batch.provenance.batch_size == 3
    assert batch.batch_size == 3
    assert batch.backend.name == "torch"

    shared_u = batch.u.build({"Root::u": np.array([1.0])})
    np.testing.assert_array_equal(batch.to_numpy(shared_u), np.tile([[1.0]], (3, 1)))
    with pytest.raises(ValueError, match="expected x variable"):
        batch.x.build({"Root.plant::x": np.array([1.0])})


def test_torch_batch_step_matches_scalar_rows() -> None:
    """批量连续与离散输出逐行等于标量模型，且共享标量时间被复用。"""
    model = _compile()
    batch = model.batched(batch_size=3)
    states = np.array([[0.0], [0.5], [-2.0]])
    inputs = np.array([[1.0], [2.0], [0.0]])
    x = batch.x.build({"Root.plant::x": states})
    xd = batch.xd.build({"Root.plant::ticks": [[0.0], [1.0], [2.0]]})
    u = batch.u.build({"Root::u": inputs})
    batch_p = batch.p.default()

    continuous = batch.continuous_fn(0.5, x, xd, u, batch_p)
    np.testing.assert_allclose(batch.to_numpy(continuous.xdot), inputs + 0.5, **_TOL)
    discrete = batch.discrete_fn(0.5, x, xd, u, batch_p)
    np.testing.assert_allclose(
        batch.to_numpy(discrete.x_next),
        np.clip(states + 0.01 * (inputs + 0.5), _LOWER, _UPPER),
        **_TOL,
    )
    np.testing.assert_allclose(
        batch.to_numpy(discrete.xd_next), np.array([[1.0], [2.0], [3.0]]), **_TOL
    )

    scalar_p = model.p.default()
    for row in range(3):
        scalar = model.discrete_fn(
            0.5,
            model.x.build({"Root.plant::x": states[row]}),
            model.xd.build({"Root.plant::ticks": [[float(row)]]}),
            model.u.build({"Root::u": inputs[row]}),
            scalar_p,
        )
        np.testing.assert_allclose(
            batch.to_numpy(discrete.x_next)[row], model.to_numpy(scalar.x_next), **_TOL
        )


def test_torch_batch_accepts_per_row_time_for_every_step_function() -> None:
    """连续、离散与约束函数都接受逐行 `(B, 1)` 起点时间。"""
    batch = _compile().batched(batch_size=4)
    states = np.array([[0.0], [0.5], [1.0], [2.0]])
    inputs = np.array([[1.0], [0.0], [2.0], [1.0]])
    times = np.array([[0.1], [0.2], [0.3], [0.4]])
    x = batch.x.build({"Root.plant::x": states})
    xd = batch.xd.build({"Root.plant::ticks": np.zeros((4, 1))})
    u = batch.u.build({"Root::u": inputs})
    batch_p = batch.p.default()
    t = batch.backend.array(times, (4, 1))

    continuous = batch.continuous_fn(t, x, xd, u, batch_p)
    np.testing.assert_allclose(batch.to_numpy(continuous.xdot), inputs + times, **_TOL)
    discrete = batch.discrete_fn(t, x, xd, u, batch_p)
    np.testing.assert_allclose(
        batch.to_numpy(discrete.x_next),
        np.clip(states + 0.01 * (inputs + times), _LOWER, _UPPER),
        **_TOL,
    )
    constrained = batch.constrain_fn(t, x, xd, u, batch_p)
    np.testing.assert_allclose(
        batch.to_numpy(constrained), np.clip(states, _LOWER, _UPPER), **_TOL
    )

    shared = batch.continuous_fn(0.0, x, xd, u, batch_p)
    np.testing.assert_allclose(batch.to_numpy(shared.xdot), inputs, **_TOL)
    assert not np.allclose(batch.to_numpy(shared.xdot), batch.to_numpy(continuous.xdot))


def test_torch_batch_preserves_autograd_dependencies() -> None:
    """批量离散一步的输出对 `x` 与 `u` 都保留梯度。"""
    batch = _compile().batched(batch_size=3)
    x = batch.x.build({"Root.plant::x": [[0.0], [0.5], [0.2]]}).requires_grad_(True)
    u = batch.u.build({"Root::u": [[1.0], [2.0], [3.0]]}).requires_grad_(True)
    xd = batch.xd.build({"Root.plant::ticks": np.zeros((3, 1))})
    result = batch.discrete_fn(0.0, x, xd, u, batch.p.default())
    (result.x_next.sum() + result.y.sum()).backward()
    assert x.grad is not None
    assert u.grad is not None
    # x_next 与 y 都等于未限幅的 x + 0.01u，故 dL/dx = 2、dL/du = 0.02。
    np.testing.assert_allclose(batch.to_numpy(x.grad), np.full((3, 1), 2.0), **_TOL)
    np.testing.assert_allclose(batch.to_numpy(u.grad), np.full((3, 1), 0.02), **_TOL)


def test_torch_batch_flow_zero_duration_identity_skips_gradient() -> None:
    """零时长行保持输入且不投影，并对时长与状态都不产生动力学梯度。"""
    model = _compile()
    batch = model.batched(batch_size=3)
    states = np.array([[7.5], [0.5], [0.0]])
    inputs = np.array([[0.0], [2.0], [1.0]])
    times = np.array([[0.0], [1.0], [2.0]])
    xd = batch.xd.build({"Root.plant::ticks": np.zeros((3, 1))})
    u = batch.u.build({"Root::u": inputs})
    batch_p = batch.p.default()
    t = batch.backend.array(times, (3, 1))
    durations = batch.backend.array([[0.0], [0.01], [0.1]], (3, 1))

    x = batch.x.build({"Root.plant::x": states})
    flowed = batch.flow_fn(t, x, xd, u, batch_p, durations)
    expected = np.array(
        [[7.5], [_euler(0.5, 2.0, 1.0, 0.01)], [_euler(0.0, 1.0, 2.0, 0.1)]]
    )
    np.testing.assert_allclose(batch.to_numpy(flowed), expected, **_TOL)

    scalar_p = model.p.default()
    for row in range(3):
        scalar = model.flow_fn(
            float(times[row, 0]),
            model.x.build({"Root.plant::x": states[row]}),
            model.xd.build({"Root.plant::ticks": [[0.0]]}),
            model.u.build({"Root::u": inputs[row]}),
            scalar_p,
            float(batch.to_numpy(durations)[row, 0]),
        )
        np.testing.assert_allclose(
            batch.to_numpy(flowed)[row], model.to_numpy(scalar), **_TOL
        )

    grad_x = batch.x.build({"Root.plant::x": states}).requires_grad_(True)
    grad_h = batch.backend.array([[0.0], [0.01], [0.1]], (3, 1)).requires_grad_(True)
    result = batch.flow_fn(t, grad_x, xd, u, batch_p, grad_h)
    result.sum().backward()
    assert grad_x.grad is not None
    assert grad_h.grad is not None
    np.testing.assert_allclose(batch.to_numpy(grad_x.grad)[0], [1.0], **_TOL)
    np.testing.assert_allclose(batch.to_numpy(grad_h.grad)[0], [0.0], **_TOL)
    assert float(batch.to_numpy(grad_h.grad)[1, 0]) != 0.0


def test_torch_batch_flow_accepts_scalar_duration_broadcast() -> None:
    """流函数接受共享标量时长并广播到所有行。"""
    batch = _compile().batched(batch_size=3)
    states = np.array([[0.0], [0.5], [1.0]])
    inputs = np.array([[1.0], [2.0], [0.0]])
    batch_p = batch.p.default()
    x = batch.x.build({"Root.plant::x": states})
    xd = batch.xd.build({"Root.plant::ticks": np.zeros((3, 1))})
    u = batch.u.build({"Root::u": inputs})
    flowed = batch.flow_fn(1.0, x, xd, u, batch_p, 0.01)
    expected = np.array(
        [[_euler(0.0, 1.0, 1.0, 0.01)], [_euler(0.5, 2.0, 1.0, 0.01)], [1.01]]
    )
    np.testing.assert_allclose(batch.to_numpy(flowed), expected, **_TOL)


def test_torch_batch_dtype_follows_target() -> None:
    """批量视图保持目标精度，float64 与 float32 结果一致。"""
    torch = _torch()
    batch32 = _compile("float32").batched(batch_size=2)
    batch64 = _compile("float64").batched(batch_size=2)
    states = np.array([[0.1], [0.2]])
    inputs = np.array([[1.0], [2.0]])
    values = {}
    for label, batch in (("32", batch32), ("64", batch64)):
        x = batch.x.build({"Root.plant::x": states})
        xd = batch.xd.build({"Root.plant::ticks": np.zeros((2, 1))})
        u = batch.u.build({"Root::u": inputs})
        values[label] = batch.discrete_fn(0.0, x, xd, u, batch.p.default()).x_next
        assert values[label].dtype == batch.backend.runtime_factory().zeros((1,)).dtype
    assert values["64"].dtype == torch.float64
    np.testing.assert_allclose(
        batch64.to_numpy(values["64"]), batch32.to_numpy(values["32"]), **_TOL
    )


def test_torch_batch_survives_save_and_load(tmp_path: Path) -> None:
    """批量视图保存为 python_batch artifact 后按批次大小恢复。"""
    batch = _compile().batched(batch_size=2)
    compiler = fr.Compiler(
        fr.CompilerSpec(artifact_dir=tmp_path / "cache", cache_policy="off")
    )
    saved = compiler.save(batch, output_dir=tmp_path / "batch")
    loaded = fr.Compiler.load(saved.path, target=fr.targets.TorchTarget())
    assert isinstance(loaded, fr.BatchModel)
    assert loaded.batch_size == 2

    states = np.array([[0.0], [0.5]])
    inputs = np.array([[1.0], [2.0]])
    x = loaded.x.build({"Root.plant::x": states})
    xd = loaded.xd.build({"Root.plant::ticks": np.zeros((2, 1))})
    u = loaded.u.build({"Root::u": inputs})
    result = loaded.discrete_fn(0.0, x, xd, u, loaded.p.default())
    np.testing.assert_allclose(
        loaded.to_numpy(result.x_next),
        np.clip(states + 0.01 * inputs, _LOWER, _UPPER),
        **_TOL,
    )


@pytest.mark.parametrize("batch_size", [1, 3])
def test_torch_batch_scalar_shared_input_builds(batch_size: int) -> None:
    """u/p 的单标量变量接受裸标量并广播到所有批，x 仍拒绝未带批维取值。"""
    batch = _compile().batched(batch_size=batch_size)
    for value in (1.5, np.float64(2.0), 2):
        built = batch.u.build({"Root::u": value})
        np.testing.assert_array_equal(
            batch.to_numpy(built), np.full((batch_size, 1), float(value))
        )
    with pytest.raises(ValueError, match="expected x variable"):
        batch.x.build({"Root.plant::x": 1.5})


def test_batch_variable_view_scalar_and_row_shapes_are_consistent() -> None:
    """BatchVariableView 对 u/p 同时接受裸标量、共享行与逐行矩阵。"""
    info = VariableInfo(
        name="gain",
        path="Root::gain",
        kind="p",
        dim=(1,),
        unit="",
        description="",
        start=0,
        size=1,
        has_default=False,
    )
    view: BatchVariableView[object] = BatchVariableView(
        infos=(info,), total_size=1, batch_size=2, kind="p"
    )
    np.testing.assert_array_equal(
        view.build({"Root::gain": 2.0}), np.array([[2.0], [2.0]])
    )
    np.testing.assert_array_equal(
        view.build({"Root::gain": np.array([3.0])}), np.array([[3.0], [3.0]])
    )
    np.testing.assert_array_equal(
        view.build({"Root::gain": np.array([[4.0], [5.0]])}),
        np.array([[4.0], [5.0]]),
    )
