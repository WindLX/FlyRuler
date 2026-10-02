"""验证 Memory/Delay 的旧离散状态输出时序与作动器限幅。"""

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

    command = fr.input("command", (1,), unit="1")
    delay = Delay("delay", DelayConfig(steps=2, shape=(1,)))
    memory = Memory("memory", MemoryConfig(shape=(1,)))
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
    command >> delay.u
    command >> memory.input
    command >> actuator.command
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
    """显式装入离散状态初值，检查步末连续输出和步前离散输出。"""

    output.mkdir(parents=True, exist_ok=True)
    config_initial_position = 0.4
    x = model.x.build({"Root.actuator::position": [config_initial_position]})
    xd = model.xd.build(
        {
            "Root.delay::buffer": [[10.0], [20.0]],
            "Root.memory::mem": [9.0],
        }
    )
    # initial_position 和 initial_value 是参数；当前 Block 的 x/xd 初态
    # 由调用者通过 VariableView.build 明确给出。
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

    commands = [2.0, 3.0, 4.0, 5.0, 6.0, 7.0]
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
    output.mkdir(parents=True, exist_ok=True)
    source = DiscreteBlocks.build("Root")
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
    if args.backend == "jax" or args.backend == "all":
        fr.configure_jax_runtime(
            fr.JaxRuntimePolicy(platforms=("cpu",), enable_x64=True, preallocate=False)
        )
    if args.output is not None:
        run(args.backend, args.output)
        return
    with TemporaryDirectory(prefix="flyruler-discrete-blocks-") as directory:
        run(args.backend, Path(directory))


if __name__ == "__main__":
    main()
