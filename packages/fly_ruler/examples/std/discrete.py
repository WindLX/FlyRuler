"""验证 Memory/Delay 的旧离散状态输出时序与作动器限幅。

运行：在仓库根目录执行 ``python packages/fly_ruler/examples/std/discrete.py
[--backend numpy|casadi|jax|all] [--output 目录]``；默认只跑 casadi。
预期：Delay 输出 [10, 10, 2, 3, 4, 5]，Memory 输出 [9, 2, 3, 4, 5, 6]，
作动器步末位置 [0.45, 0.5, 0.5, 0.5, 0.5, 0.5]；每个后端都打印自己的样本。
本例要点在时序：连续输出 y 用旧的离散状态算出，作动器位置取积分后的连续状态，
因此同一步里 Delay/Memory 输出的是步前状态，而位置是限速后的新值。配置初值成为
状态视图的默认值；调用方仍可用完整路径显式覆盖。额外的 position_history 在步初
采样作动器位置，例如第一步保存 0.4，而不是积分后的 0.45。
"""

from __future__ import annotations

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from fly_ruler_core import ModelSettings, OperationContext, runtime, targets
from fly_ruler_core import api as fr
from fly_ruler_core import compiler as compilation
from fly_ruler_core.runtime.instance import RuntimeInstance
from fly_ruler_core.runtime.jax_config import JaxRuntimePolicy, configure_jax_runtime
from fly_ruler_std.blocks.actuator import SimpleActuator, SimpleActuatorConfig
from fly_ruler_std.blocks.discrete import Delay, DelayConfig, Memory, MemoryConfig

DT = 0.1


@fr.system
def DiscreteBlocks() -> None:
    """把当前命令并行接入 N 步延迟、单步记忆元和一阶作动器。"""

    # unit="1" 显式声明无量纲量；三个块共享这一条指令。
    command = fr.input("command", (1,), unit="1")
    # 两步延迟：每一缓冲行均以输入形状的 initial_value 初始化。
    delay = Delay("delay", DelayConfig(steps=2, shape=(1,), initial_value=[10.0]))
    # 单步记忆元：输出恒为上一步的输入，初值为 9。
    memory = Memory("memory", MemoryConfig(shape=(1,), initial_value=[9.0]))
    # 一阶作动器：增益 10，限位 ±0.5，配置速率上限 0.2 位置单位/秒。
    # is_trim=False 表示不作配平处理；expose_params=True 让参数可在运行时覆盖。
    actuator = SimpleActuator(
        "actuator",
        SimpleActuatorConfig(
            adim=1,
            is_trim=False,
            expose_params=True,
            gain=[10.0],
            rate_limit=[0.2],
            position_lower=[-0.5],
            position_upper=[0.5],
            initial_position=[0.4],
        ),
    )
    # 物理状态的历史反馈要选步初候选；整个主步仍读取旧记忆值。
    position_history = Memory("position_history", MemoryConfig(sample_at="start"))
    actuator.position_out >> position_history.input
    # 三条连接共用同一 command，方便并排观察三种块的时序差异。
    command >> delay.u
    command >> memory.input
    command >> actuator.command
    # 导出三个输出，逐周期与手算期望值比对。
    fr.export(
        delayed=delay.y,
        remembered=memory.output,
        actuator_position=actuator.position_out,
        previous_position=position_history.output,
    )


def run_backend[ArrayT](
    backend: str,
    model: RuntimeInstance[ArrayT],
    output: Path,
) -> None:
    """检查配置默认初值、显式覆盖与步末连续输出/步前离散输出。

    `model.x.build()` 和 `model.xd.build()` 读取各状态声明的默认初值；传入完整
    路径的映射只覆盖对应项，不会创建运行时 reset 参数。
    """

    # 每个后端各用一个子目录，避免 Parquet 与编译产物互相覆盖。
    output.mkdir(parents=True, exist_ok=True)
    # 配置声明值自动成为 x/xd 的初值；Delay 会将初值复制到全部缓冲行。
    x = model.x.build()
    xd = model.xd.build()
    states = model.x.read(x, by="path")
    discrete_states = model.xd.read(xd, by="path")
    np.testing.assert_allclose(
        model.to_numpy(states["Root.actuator::position"]).reshape(-1), [0.4]
    )
    np.testing.assert_allclose(
        model.to_numpy(discrete_states["Root.delay::buffer"]).reshape(-1),
        [10.0, 10.0],
    )
    np.testing.assert_allclose(
        model.to_numpy(discrete_states["Root.memory::mem"]).reshape(-1), [9.0]
    )

    # 明确传入 VariableView.build 的值会覆盖默认值，但不会修改后续构建的默认状态。
    explicit_x = model.x.build({"Root.actuator::position": [0.2]})
    explicit_xd = model.xd.build(
        {
            "Root.delay::buffer": [[3.0], [4.0]],
            "Root.memory::mem": [5.0],
        }
    )
    np.testing.assert_allclose(
        model.to_numpy(
            model.x.read(explicit_x, by="path")["Root.actuator::position"]
        ).reshape(-1),
        [0.2],
    )
    np.testing.assert_allclose(
        model.to_numpy(model.xd.read(explicit_xd, by="path")["Root.delay::buffer"]),
        [[3.0], [4.0]],
    )
    # 初值属于状态，不进入运行时参数空间。
    # 这里把 rate_limit 从配置的 0.2 覆盖为 0.5，用来验证运行时参数优先。
    p = model.p.build({"Root.actuator::rate_limit": [0.5]})
    parameters = model.p.read(p, by="path")
    np.testing.assert_allclose(
        model.to_numpy(parameters["Root.actuator::gain"]).reshape(-1), [10.0]
    )
    np.testing.assert_allclose(
        model.to_numpy(parameters["Root.actuator::rate_limit"]).reshape(-1), [0.5]
    )
    np.testing.assert_allclose(
        model.to_numpy(parameters["Root.actuator::position_lower"]).reshape(-1),
        [-0.5],
    )
    np.testing.assert_allclose(
        model.to_numpy(parameters["Root.actuator::position_upper"]).reshape(-1),
        [0.5],
    )
    assert "Root.actuator::initial_position" not in parameters
    assert "Root.delay::initial_value" not in parameters
    assert "Root.memory::initial_value" not in parameters

    # 六个周期的指令都远大于限位，用于让作动器进入饱和。
    commands = [2.0, 3.0, 4.0, 5.0, 6.0, 7.0]
    # 手算期望：延迟输出落后 2 步，记忆元落后 1 步；位置每步最多变化 0.5*0.1。
    expected_delay = [10.0, 10.0, 2.0, 3.0, 4.0, 5.0]
    expected_memory = [9.0, 2.0, 3.0, 4.0, 5.0, 6.0]
    expected_position = [0.45, 0.5, 0.5, 0.5, 0.5, 0.5]
    delayed_samples: list[float] = []
    memory_samples: list[float] = []
    actuator_samples: list[float] = []

    for step, command in enumerate(commands):
        # 先保留本步初位置，用独立数值核对 start 候选，不拿步末位置代替。
        old_position = model.x.read(x, by="path")["Root.actuator::position"]
        u = model.u.build({"Root::command": [command]})
        result = model.discrete_fn(step * model.dt, x, xd, u, p)
        outputs = model.y.read(result.y, by="path")
        # 本步输出使用旧的 Delay/Memory xd；位置输出使用积分后的 x_next。
        delayed_samples.append(
            float(model.to_numpy(outputs["Root::delayed"]).reshape(-1)[0])
        )
        memory_samples.append(
            float(model.to_numpy(outputs["Root::remembered"]).reshape(-1)[0])
        )
        # 推进状态：连续状态取积分结果，离散状态取缓冲区更新结果。
        x, xd = result.x_next, result.xd_next
        states = model.x.read(x, by="path")
        next_discrete_states = model.xd.read(xd, by="path")
        np.testing.assert_allclose(
            model.to_numpy(next_discrete_states["Root.position_history::mem"]),
            model.to_numpy(old_position),
            atol=1e-12,
        )
        actuator_samples.append(
            float(model.to_numpy(states["Root.actuator::position"]).reshape(-1)[0])
        )

        if step < len(commands) - 1:
            expected_buffer = (
                [commands[step], 10.0]
                if step == 0
                else [
                    commands[step],
                    commands[step - 1],
                ]
            )
            np.testing.assert_allclose(
                model.to_numpy(next_discrete_states["Root.delay::buffer"]),
                np.asarray(expected_buffer).reshape(2, 1),
            )
            np.testing.assert_allclose(
                model.to_numpy(next_discrete_states["Root.memory::mem"]).reshape(-1),
                [command],
            )

    # 三个后端共用同一组期望值；容差 1e-12 足以暴露时序或限幅错误。
    np.testing.assert_allclose(delayed_samples, expected_delay, atol=1e-12)
    np.testing.assert_allclose(memory_samples, expected_memory, atol=1e-12)
    np.testing.assert_allclose(actuator_samples, expected_position, atol=1e-12)
    print(
        f"{backend}：Delay 两步输出={delayed_samples}；Memory 旧值={memory_samples}；"
        f"作动器步末位置={actuator_samples}"
    )
    print(
        f"  初始 position=0.4（配置默认值）；运行时 rate_limit=0.5；输出目录：{output}"
    )


def run(backend: str, output: Path) -> None:
    """按 --backend 选择编译目标，各后端复用同一份 IR 并各自校验。"""

    output.mkdir(parents=True, exist_ok=True)
    # 只构建一次 IR，三个后端共享，保证对比的是同一模型。
    source = DiscreteBlocks.build("Root")
    # NumPy 与 CasADi 分支共享这份 IR；普通运行默认使用 CasADi。
    if backend in ("numpy", "all"):
        numpy_output = output / "numpy"
        compiler_settings = ModelSettings(integrator="euler", dt=DT)
        compiler_context = OperationContext(
            store=numpy_output / "artifacts", cache="refresh"
        )
        numpy_model_program = compilation.prepare(
            source, settings=compiler_settings, context=compiler_context
        )
        numpy_model_target = compilation.compile(
            numpy_model_program, target=targets.numpy, context=compiler_context
        )
        numpy_model = runtime.bind(numpy_model_target)
        run_backend("numpy", numpy_model, numpy_output)
    # CasADi 后端需要安装 CasADi；配平与线性化也依赖它。
    if backend in ("casadi", "all"):
        casadi_output = output / "casadi"
        compiler_settings = ModelSettings(integrator="euler", dt=DT)
        compiler_context = OperationContext(
            store=casadi_output / "artifacts", cache="refresh"
        )
        casadi_model_program = compilation.prepare(
            source, settings=compiler_settings, context=compiler_context
        )
        casadi_model_target = compilation.compile(
            casadi_model_program, target=targets.casadi, context=compiler_context
        )
        casadi_model = runtime.bind(casadi_model_target)
        run_backend("casadi", casadi_model, casadi_output)
    # JAX 后端需要 CPU JAX，并在 main 中先配置运行时。
    if backend in ("jax", "all"):
        jax_output = output / "jax"
        compiler_settings = ModelSettings(integrator="euler", dt=DT)
        compiler_context = OperationContext(
            store=jax_output / "artifacts", cache="refresh"
        )
        jax_model_program = compilation.prepare(
            source, settings=compiler_settings, context=compiler_context
        )
        jax_model_target = compilation.compile(
            jax_model_program, target=targets.jax, context=compiler_context
        )
        jax_model = runtime.bind(jax_model_target)
        run_backend("jax", jax_model, jax_output)


def main() -> None:
    # 命令行选择后端并决定是否保留产物目录。
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--backend",
        choices=("numpy", "casadi", "jax", "all"),
        default="casadi",
        help="执行后端；all 按 NumPy、CasADi、CPU JAX 顺序运行。",
    )
    parser.add_argument(
        "--output", type=Path, help="保留 artifact 的目录；省略时清理临时目录。"
    )
    args = parser.parse_args()
    # JAX 只在选中时配置：仅用 CPU、开启 64 位、关闭显存预分配。
    if args.backend == "jax" or args.backend == "all":
        configure_jax_runtime(
            JaxRuntimePolicy(platforms=("cpu",), enable_x64=True, preallocate=False)
        )
    # 显式 --output 时保留编译产物；否则用临时目录，退出即清理。
    if args.output is not None:
        run(args.backend, args.output)
        return
    with TemporaryDirectory(prefix="flyruler-discrete-blocks-") as directory:
        run(args.backend, Path(directory))


if __name__ == "__main__":
    main()
