"""验证 Memory/Delay 的旧离散状态输出时序与作动器限幅。

运行：在仓库根目录执行 ``python packages/fly_ruler/examples/std/discrete.py
[--backend numpy|casadi|jax|all] [--output 目录]``；默认只跑 numpy。
预期：Delay 输出 [20, 10, 2, 3, 4, 5]，Memory 输出 [9, 2, 3, 4, 5, 6]，
作动器步末位置 [0.45, 0.5, 0.5, 0.5, 0.5, 0.5]；每个后端都打印自己的样本。
本例要点在时序：连续输出 y 用旧的离散状态算出，作动器位置取积分后的连续状态，
因此同一步里 Delay/Memory 输出的是上一步的值，而位置是限速后的新值。
"""

from __future__ import annotations

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import fly_ruler_core as fr
import numpy as np
from fly_ruler_std.blocks.actuator import SimpleActuator, SimpleActuatorConfig
from fly_ruler_std.blocks.discrete import Delay, DelayConfig, Memory, MemoryConfig

DT = 0.1


@fr.system
def DiscreteBlocks() -> None:
    """把当前命令并行接入 N 步延迟、单步记忆元和一阶作动器。"""

    # unit="1" 显式声明无量纲量；三个块共享这一条指令。
    command = fr.input("command", (1,), unit="1")
    # 两步延迟：输出落后输入 2 个离散周期，缓冲区初值在 run_backend 里显式装入。
    delay = Delay("delay", DelayConfig(steps=2, shape=(1,)))
    # 单步记忆元：输出恒为上一步的输入。
    memory = Memory("memory", MemoryConfig(shape=(1,)))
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
    # 三条连接共用同一 command，方便并排观察三种块的时序差异。
    command >> delay.u
    command >> memory.input
    command >> actuator.command
    # 导出三个输出，逐周期与手算期望值比对。
    fr.export(
        delayed=delay.y,
        remembered=memory.output,
        actuator_position=actuator.position_out,
    )


def run_backend[ArrayT](
    backend: str,
    model: fr.CompiledModel[ArrayT],
    output: Path,
) -> None:
    """显式装入离散状态初值，检查步末连续输出和步前离散输出。

    x 是连续状态（作动器位置），xd 是离散状态（延迟缓冲区和记忆元）；
    两类初值都用完整路径给出，不能依赖配置里的 initial_position。
    """

    # 每个后端各用一个子目录，避免 Parquet 与编译产物互相覆盖。
    output.mkdir(parents=True, exist_ok=True)
    config_initial_position = 0.4
    # 作动器位置是连续状态，初值取配置中的 0.4。
    x = model.x.build({"Root.actuator::position": [config_initial_position]})
    # 延迟缓冲区按“最新在前”的顺序给出初值，记忆元初值为 9。
    xd = model.xd.build(
        {
            "Root.delay::buffer": [[10.0], [20.0]],
            "Root.memory::mem": [9.0],
        }
    )
    # initial_position 和 initial_value 是参数；当前 Block 的 x/xd 初态
    # 由调用者通过 VariableView.build 明确给出。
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
    np.testing.assert_allclose(
        model.to_numpy(parameters["Root.actuator::initial_position"]).reshape(-1),
        [config_initial_position],
    )

    # 六个周期的指令都远大于限位，用于让作动器进入饱和。
    commands = [2.0, 3.0, 4.0, 5.0, 6.0, 7.0]
    # 手算期望：延迟输出落后 2 步，记忆元落后 1 步；位置每步最多变化 0.5*0.1。
    expected_delay = [20.0, 10.0, 2.0, 3.0, 4.0, 5.0]
    expected_memory = [9.0, 2.0, 3.0, 4.0, 5.0, 6.0]
    expected_position = [0.45, 0.5, 0.5, 0.5, 0.5, 0.5]
    delayed_samples: list[float] = []
    memory_samples: list[float] = []
    actuator_samples: list[float] = []

    for step, command in enumerate(commands):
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
        f"  初始 position={config_initial_position}；运行时 rate_limit=0.5；"
        f"输出目录：{output}"
    )


def run(backend: str, output: Path) -> None:
    """按 --backend 选择编译目标，各后端复用同一份 IR 并各自校验。"""

    output.mkdir(parents=True, exist_ok=True)
    # 只构建一次 IR，三个后端共享，保证对比的是同一模型。
    source = DiscreteBlocks.build("Root")
    # NumPy 后端是默认目标，无需额外依赖。
    if backend in ("numpy", "all"):
        numpy_output = output / "numpy"
        compiler = fr.Compiler(
            fr.CompilerSpec(
                integrator="euler",
                dt=DT,
                artifact_dir=numpy_output / "artifacts",
                cache_policy="rebuild",
            )
        )
        numpy_model = compiler.compile(source, target=fr.targets.numpy)
        run_backend("numpy", numpy_model, numpy_output)
    # CasADi 后端需要安装 CasADi；配平与线性化也依赖它。
    if backend in ("casadi", "all"):
        casadi_output = output / "casadi"
        compiler = fr.Compiler(
            fr.CompilerSpec(
                integrator="euler",
                dt=DT,
                artifact_dir=casadi_output / "artifacts",
                cache_policy="rebuild",
            )
        )
        casadi_model = compiler.compile(source, target=fr.targets.casadi)
        run_backend("casadi", casadi_model, casadi_output)
    # JAX 后端需要 CPU JAX，并在 main 中先配置运行时。
    if backend in ("jax", "all"):
        jax_output = output / "jax"
        compiler = fr.Compiler(
            fr.CompilerSpec(
                integrator="euler",
                dt=DT,
                artifact_dir=jax_output / "artifacts",
                cache_policy="rebuild",
            )
        )
        jax_model = compiler.compile(source, target=fr.targets.jax)
        run_backend("jax", jax_model, jax_output)


def main() -> None:
    # 命令行选择后端并决定是否保留产物目录。
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--backend",
        choices=("numpy", "casadi", "jax", "all"),
        default="numpy",
        help="执行后端；all 按 NumPy、CasADi、CPU JAX 顺序运行。",
    )
    parser.add_argument(
        "--output", type=Path, help="保留 artifact 的目录；省略时清理临时目录。"
    )
    args = parser.parse_args()
    # JAX 只在选中时配置：仅用 CPU、开启 64 位、关闭显存预分配。
    if args.backend == "jax" or args.backend == "all":
        fr.configure_jax_runtime(
            fr.JaxRuntimePolicy(platforms=("cpu",), enable_x64=True, preallocate=False)
        )
    # 显式 --output 时保留编译产物；否则用临时目录，退出即清理。
    if args.output is not None:
        run(args.backend, args.output)
        return
    with TemporaryDirectory(prefix="flyruler-discrete-blocks-") as directory:
        run(args.backend, Path(directory))


if __name__ == "__main__":
    main()
