"""标准块与配置生命周期：连续状态空间、离散记忆和作动器配置。

运行：``python packages/fly_ruler/examples/std/blocks.py [--output 目录]``。
预期：Euler 单步后状态为 [1.0, -0.1]，作动器配置保持给定的行程与速率限制。
"""

from __future__ import annotations

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import fly_ruler_core as fr
import numpy as np
from fly_ruler_std.blocks.actuator import SimpleActuator, SimpleActuatorConfig
from fly_ruler_std.blocks.continous import StateSpace, StateSpaceConfig
from fly_ruler_std.blocks.discrete import Delay, DelayConfig, Memory, MemoryConfig


@fr.system
def StandardBlocks() -> None:
    command = fr.input("command", (1,))
    plant = StateSpace("plant", StateSpaceConfig(xdim=2, udim=1, ydim=1))
    delayed = Delay("delay", DelayConfig(shape=(1,), steps=1))
    memory = Memory("memory", MemoryConfig(shape=(1,)))
    actuator = SimpleActuator(
        "actuator",
        SimpleActuatorConfig(
            adim=1,
            initial_position=[0.0],
            position_lower=[-1.0],
            position_upper=[1.0],
            rate_limit=[2.0],
        ),
    )
    command >> plant.u
    command >> delayed.u
    command >> memory.input
    command >> actuator.command
    fr.export(
        plant_output=plant.y,
        delayed=delayed.y,
        memory=memory.output,
        position=actuator.position_out,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="编译产物目录；省略时自动清理")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="flyruler-standard-blocks-") as temporary:
        artifact_dir = args.output or Path(temporary)
        artifact_dir.mkdir(parents=True, exist_ok=True)
        model = fr.Compiler(
            fr.CompilerSpec(dt=0.1, artifact_dir=artifact_dir, cache_policy="rebuild")
        ).compile(StandardBlocks.build("Root"), target=fr.targets.numpy)
        params = model.p.build(
            {
                "Root.plant::A": [[0.0, 1.0], [-2.0, -3.0]],
                "Root.plant::B": [[0.0], [1.0]],
                "Root.plant::C": [[1.0, 0.0]],
                "Root.plant::D": [[0.0]],
            }
        )
        state = model.x.build({"Root.plant::x": [1.0, 0.0]})
        u = model.u.build({"Root::command": [1.0]})
        result = model.discrete_fn(0.0, state, model.xd.build(), u, params)
        states = model.x.read(result.x_next, by="path")
        plant_state = model.to_numpy(states["Root.plant::x"])
        np.testing.assert_allclose(plant_state, [1.0, -0.1])
        print(f"连续块状态：{plant_state.tolist()}")
        print("已构造 Delay(1 步)、Memory 与限位/限速 SimpleActuator。")


if __name__ == "__main__":
    main()
