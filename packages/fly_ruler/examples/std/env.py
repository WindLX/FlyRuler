"""把已编译的混合状态模型包装成可供仿真、控制和 RL 复用的环境。

默认运行 CasADi，并将模型转换为本机目标：
``python packages/fly_ruler/examples/std/env.py``。可选 ``--backend jax`` 运行
JIT 与 vmap 批环境；``--backend numpy`` 运行 NumPy 环境；``--backend all``
顺序执行三组。CasADi 路径需要 C/C++ 工具链。``--output DIR`` 保留编译产物，省略时
在自动清理的临时目录中运行。

模型的连续位置初值为 2 m，离散计数初值为 4；步长 0.1 s，状态方程为
``position_dot = -(1 s⁻¹)·position + command``。一次输入 0.5 后，Euler 状态为
1.85 m，计数变为 5。JAX 保留启动进程已有的精度设置；默认新进程使用 float32，
断言容差为 2e-6，用户显式启用 float64 时收紧到 1e-12。
"""

from __future__ import annotations

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import fly_ruler_core as fr
import numpy as np
from fly_ruler_core import compiler as compilation
from fly_ruler_core.runtime import NumpyArray
from fly_ruler_core.runtime.jax_config import JaxRuntimePolicy, configure_jax_runtime
from fly_ruler_std.runtime.env import (
    CasADiEnv,
    CasADiVectorizedEnv,
    FlyRulerEnv,
    FlyRulerVectorizedEnv,
    JaxEnv,
    JaxVectorizedEnv,
    NumpyEnv,
    State,
)

DT = 0.1
NUMPY_TOLERANCE = 1.0e-12
JAX_TOLERANCE = 2.0e-6


# #region 08-env-1-model
@fr.block
def FlightPlant() -> None:
    """一个连续位置状态、离散采样计数和单一控制输入。"""
    position = fr.state("position", (1,), default=[2.0], unit="m")
    samples = fr.dstate("samples", (1,), default=[4.0])
    command = fr.input("command", (1,), unit="m/s")

    # 使用 Euler 步进；position 前的系数是 1 s⁻¹，command 与位置导数同为 m/s。
    # 两项都在 Signal 方程里计算，不由 Python 分支控制模型行为。
    fr.dynamics({position: -position + command})
    fr.next_step({samples: samples + 1.0})
    fr.output("position_out", position, unit="m")
    fr.output("samples_out", samples)


@fr.system
def FlightSystem() -> None:
    """连接控制输入并公开两个输出。"""
    command = fr.input("command", (1,), unit="m/s")
    plant = FlightPlant("plant")
    command >> plant.command
    fr.export(position=plant.position_out, samples=plant.samples_out)


# #endregion 08-env-1-model


def _check_state_pytree(state: State[NumpyArray]) -> None:
    """验证 State 显式展平/恢复契约以及所有公开字段。"""
    children, has_custom_data = state.tree_flatten()
    restored = State.tree_unflatten(has_custom_data, children)
    assert restored.custom_data is state.custom_data
    assert restored.step_count is state.step_count
    assert restored.t is state.t
    assert restored.x is state.x
    assert restored.xd is state.xd
    assert restored.p is state.p
    assert restored.u is state.u
    assert restored.y is state.y
    assert restored.effects is state.effects
    assert isinstance(state.step_count, np.ndarray)
    assert isinstance(state.t, np.ndarray)
    assert isinstance(state.x, np.ndarray)
    assert isinstance(state.xd, np.ndarray)
    assert isinstance(state.p, np.ndarray)
    assert isinstance(state.u, np.ndarray)
    assert isinstance(state.y, np.ndarray)
    assert isinstance(state.effects, np.ndarray)


def _run_numpy(output: Path) -> None:
    """验证 NumPy 标量环境的默认 reset、显式覆盖和纯状态 step。"""
    model_program = compilation.prepare(
        FlightSystem.build("Root"), settings=fr.ModelSettings(integrator="euler", dt=DT)
    )
    model_target = compilation.compile(
        model_program,
        target=fr.targets.numpy,
        context=fr.OperationContext(
            store=output / "numpy" / "artifacts", cache="refresh"
        ),
    )
    model = fr.runtime.bind(model_target)
    env: NumpyEnv = NumpyEnv(model)
    assert isinstance(env, FlyRulerEnv)
    assert env.array_type is np.ndarray

    # #region 08-env-2-reset
    # reset 未传 x/xd 时读取模型中声明的非零初值；u 仍按变量空间零初始化。
    initial = env.reset(custom_data={"episode_id": np.asarray([7.0])})
    np.testing.assert_allclose(initial.x, [2.0], atol=NUMPY_TOLERANCE, rtol=0.0)
    np.testing.assert_allclose(initial.xd, [4.0], atol=NUMPY_TOLERANCE, rtol=0.0)
    np.testing.assert_allclose(initial.u, [0.0], atol=NUMPY_TOLERANCE, rtol=0.0)
    assert initial.step_count.item() == 0
    assert initial.t.item() == 0.0
    assert initial.custom_data is not None
    assert initial.custom_data["episode_id"].item() == 7.0
    _check_state_pytree(initial)

    # 第二次 reset 显式覆盖 x、xd 和输入，custom_data 由环境原样带入状态。
    state = env.reset(
        x=np.asarray([1.0]),
        xd=np.asarray([10.0]),
        u=np.asarray([2.0]),
        custom_data={"episode_id": np.asarray([8.0])},
    )
    np.testing.assert_allclose(state.x, [1.0], atol=NUMPY_TOLERANCE, rtol=0.0)
    np.testing.assert_allclose(state.xd, [10.0], atol=NUMPY_TOLERANCE, rtol=0.0)
    np.testing.assert_allclose(state.p, [], atol=NUMPY_TOLERANCE, rtol=0.0)
    assert state.custom_data is not None
    assert state.custom_data["episode_id"].item() == 8.0
    # #endregion 08-env-2-reset

    # #region 08-env-3-step
    # Env 本身不保存 episode 状态；step 返回新 State，由调用方接续下一步。
    command = np.asarray([0.5])
    next_state, info = env.step(state, command)
    np.testing.assert_allclose(next_state.x, [0.95], atol=NUMPY_TOLERANCE, rtol=0.0)
    np.testing.assert_allclose(next_state.xd, [11.0], atol=NUMPY_TOLERANCE, rtol=0.0)
    np.testing.assert_allclose(
        next_state.y, [0.95, 10.0], atol=NUMPY_TOLERANCE, rtol=0.0
    )
    assert next_state.step_count.item() == 1
    assert next_state.t.item() == DT
    assert next_state.custom_data is state.custom_data
    assert info["effects"] is next_state.effects

    continued, _ = env.step(next_state, np.asarray([-0.5]))
    np.testing.assert_allclose(continued.x, [0.805], atol=NUMPY_TOLERANCE, rtol=0.0)
    np.testing.assert_allclose(continued.xd, [12.0], atol=NUMPY_TOLERANCE, rtol=0.0)
    np.testing.assert_allclose(
        continued.y, [0.805, 11.0], atol=NUMPY_TOLERANCE, rtol=0.0
    )
    assert continued.step_count.item() == 2
    print(
        "numpy：默认初态 (2, 4)，显式覆盖后两步 "
        f"x={continued.x[0]:.3f}, xd={continued.xd[0]:.0f}"
    )
    # #endregion 08-env-3-step


def _run_jax(output: Path) -> None:
    """验证 JAX 单环境 JIT 与 B=1/4 的 vmap 执行。"""
    configure_jax_runtime(JaxRuntimePolicy(platforms=("cpu",), preallocate=False))
    import jax
    import jax.numpy as jnp

    use_x64 = jax.config.x64_enabled
    jax_dtype = jnp.float64 if use_x64 else jnp.float32
    tolerance = 1.0e-12 if use_x64 else JAX_TOLERANCE

    model_program = compilation.prepare(
        FlightSystem.build("Root"), settings=fr.ModelSettings(integrator="euler", dt=DT)
    )
    model_target = compilation.compile(
        model_program,
        target=fr.targets.jax,
        context=fr.OperationContext(
            store=output / "jax" / "artifacts", cache="refresh"
        ),
    )
    model = fr.runtime.bind(model_target)
    env: JaxEnv = JaxEnv(model)
    assert env.array_type is jax.Array
    state = env.reset()
    state_leaves, state_tree = jax.tree_util.tree_flatten(state)
    restored_state = jax.tree_util.tree_unflatten(state_tree, state_leaves)
    np.testing.assert_array_equal(np.asarray(restored_state.x), np.asarray(state.x))
    assert state.x.dtype == jax_dtype
    advance = jax.jit(lambda current, command: env.step(current, command))
    next_state, info = advance(state, jnp.asarray([0.5], dtype=jax_dtype))
    np.testing.assert_allclose(
        np.asarray(next_state.x), [1.85], atol=tolerance, rtol=0.0
    )
    np.testing.assert_allclose(
        np.asarray(next_state.xd), [5.0], atol=tolerance, rtol=0.0
    )
    np.testing.assert_array_equal(
        np.asarray(info["effects"]), np.asarray(next_state.effects)
    )

    # #region 08-env-4-batch-jax
    # JaxVectorizedEnv 用 vmap 并行执行独立环境；B=1 与 B=4 保持前导批轴。
    for num_envs in (1, 4):
        vectorized: JaxVectorizedEnv = JaxVectorizedEnv(model, num_envs=num_envs)
        assert vectorized.array_type is jax.Array
        batch_state = vectorized.reset(
            custom_data={"row": jnp.arange(num_envs, dtype=jnp.float32)}
        )
        batch_leaves, batch_tree = jax.tree_util.tree_flatten(batch_state)
        restored_batch_state = jax.tree_util.tree_unflatten(batch_tree, batch_leaves)
        np.testing.assert_array_equal(
            np.asarray(restored_batch_state.custom_data["row"]), np.arange(num_envs)
        )
        commands = jnp.full((num_envs, 1), 0.5, dtype=jnp.float32)
        batch_step = jax.jit(vectorized.step)
        batch_next, batch_info = batch_step(batch_state, commands)
        assert batch_next.x.shape == (num_envs, 1)
        assert batch_next.xd.shape == (num_envs, 1)
        assert batch_next.custom_data is not None
        np.testing.assert_allclose(
            np.asarray(batch_next.x),
            np.full((num_envs, 1), 1.85),
            atol=tolerance,
            rtol=0.0,
        )
        np.testing.assert_allclose(
            np.asarray(batch_next.xd),
            np.full((num_envs, 1), 5.0),
            atol=tolerance,
            rtol=0.0,
        )
        np.testing.assert_array_equal(
            np.asarray(batch_next.custom_data["row"]), np.arange(num_envs)
        )
        np.testing.assert_array_equal(
            np.asarray(batch_info["effects"]), np.asarray(batch_next.effects)
        )
        print(f"jax vmap B={num_envs}：x={np.asarray(batch_next.x).ravel()}")
    # #endregion 08-env-4-batch-jax
    precision = "float64" if use_x64 else "float32"
    print(f"jax jit：{precision}，x={float(np.asarray(next_state.x)[0]):.3f}")


def _run_casadi(output: Path) -> None:
    """验证 CasADi Env 包装器生成并运行单环境与批量本机目标。"""
    context = fr.OperationContext(
        store=output / "casadi" / "artifacts", cache="refresh"
    )
    program = compilation.prepare(
        FlightSystem.build("Root"), settings=fr.ModelSettings(integrator="euler", dt=DT)
    )
    model_target = compilation.compile(
        program, target=fr.targets.casadi, context=context
    )
    model = fr.runtime.bind(model_target)
    env: CasADiEnv = CasADiEnv(model, context=context)
    state = env.reset()
    next_state, info = env.step(state, np.asarray([0.5]))
    np.testing.assert_allclose(next_state.x, [1.85], atol=NUMPY_TOLERANCE, rtol=0.0)
    np.testing.assert_allclose(next_state.xd, [5.0], atol=NUMPY_TOLERANCE, rtol=0.0)
    np.testing.assert_array_equal(
        np.asarray(info["effects"]), np.asarray(next_state.effects)
    )
    assert env.array_type is np.ndarray

    batch_context = fr.OperationContext(
        store=output / "casadi-batch" / "artifacts", cache="refresh"
    )
    batch_model_target = compilation.compile(
        program, target=fr.targets.casadi, context=batch_context
    )
    batch_model = fr.runtime.bind(batch_model_target)
    # #region 08-env-5-batch-casadi
    for num_envs in (1, 4):
        vectorized: CasADiVectorizedEnv = CasADiVectorizedEnv(
            batch_model, num_envs=num_envs, context=batch_context
        )
        assert vectorized.array_type is np.ndarray
        batch_state = vectorized.reset()
        batch_next, batch_info = vectorized.step(
            batch_state, np.full((num_envs, 1), 0.5)
        )
        assert batch_next.x.shape == (num_envs, 1)
        np.testing.assert_allclose(
            batch_next.x,
            np.full((num_envs, 1), 1.85),
            atol=NUMPY_TOLERANCE,
            rtol=0.0,
        )
        np.testing.assert_allclose(
            batch_next.xd,
            np.full((num_envs, 1), 5.0),
            atol=NUMPY_TOLERANCE,
            rtol=0.0,
        )
        np.testing.assert_array_equal(
            np.asarray(batch_info["effects"]), np.asarray(batch_next.effects)
        )
        print(f"casadi native batch B={num_envs}：x={batch_next.x.ravel()}")
    # #endregion 08-env-5-batch-casadi
    print(f"casadi native：x={next_state.x[0]:.3f}, xd={next_state.xd[0]:.0f}")
    assert isinstance(env, FlyRulerEnv)
    assert isinstance(vectorized, FlyRulerVectorizedEnv)


def run(backend: str, output: Path) -> None:
    """按用户选择执行环境；NumPy 路径不导入可选 JAX 包。"""
    if backend in ("numpy", "all"):
        _run_numpy(output)
    if backend in ("jax", "all"):
        _run_jax(output)
    if backend in ("casadi", "all"):
        _run_casadi(output)


def main() -> None:
    """解析后端和输出目录；默认产物在退出时自动删除。"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--backend",
        choices=("numpy", "jax", "casadi", "all"),
        default="casadi",
        help="casadi 默认；jax 需 CPU JAX；all 会额外运行各后端示例",
    )
    parser.add_argument("--output", type=Path, help="保留编译缓存和原生工程")
    args = parser.parse_args()
    if args.output is None:
        with TemporaryDirectory(prefix="flyruler-env-") as directory:
            run(args.backend, Path(directory))
        print("临时产物已清理；使用 --output DIR 可保留编译结果。")
    else:
        run(args.backend, args.output)


if __name__ == "__main__":
    main()
