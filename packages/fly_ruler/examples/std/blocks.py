"""标准块与配置生命周期：连续状态空间、离散记忆和作动器配置。

运行：在仓库根目录执行 ``python packages/fly_ruler/examples/std/blocks.py
[--output 目录]``；``--output`` 省略时使用自动清理的临时目录。
预期：Euler 单步后连续植物状态为 [1.0, -0.1]，作动器保持给定的行程与速率限制。
本例只用一步离散推进验证 StateSpace 的数值；Delay、Memory 与 SimpleActuator
在这里只完成构造与连线，它们的逐周期数值行为由同目录 discrete.py 核对。
默认使用 CasADi 编译；此示例不需要安装 JAX。
"""

from __future__ import annotations

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from fly_ruler_core import ModelSettings, OperationContext, runtime, targets
from fly_ruler_core import api as fr
from fly_ruler_core import compiler as compilation
from fly_ruler_std.blocks.actuator import SimpleActuator, SimpleActuatorConfig
from fly_ruler_std.blocks.continous import StateSpace, StateSpaceConfig
from fly_ruler_std.blocks.discrete import Delay, DelayConfig, Memory, MemoryConfig


# #region 01-blocks-1
# 系统声明：一个外部指令输入并联四类标准块，再统一导出各自的输出。
@fr.system
def StandardBlocks() -> None:
    # 一维无量纲指令；下面四条连线让同一个 command 同时驱动四种块。
    command = fr.input("command", (1,))
    # 连续状态空间块：xdim=2 个状态、udim=1 个输入、ydim=1 个输出。
    plant = StateSpace("plant", StateSpaceConfig(xdim=2, udim=1, ydim=1))
    # 显式延迟块：把输入沿离散周期间隔延后 steps=1 步，shape 是单样本信号维数。
    delayed = Delay("delay", DelayConfig(shape=(1,), steps=1))
    # 记忆块：每个周期暂存当前输入，下一周期把它作为输出返回。
    memory = Memory("memory", MemoryConfig(shape=(1,)))
    # 一阶作动器：位置限制在 [-1, 1]，速率上限 2.0 位置单位/秒，初始位置 0.0。
    # 速率上限要乘以 dt 才是单步最大增量，所以步长变化会改变实际跟踪速度。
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
    # 四路共用同一条 command，便于在同一模型里比较不同块对同一输入的响应。
    command >> plant.u
    command >> delayed.u
    command >> memory.input
    command >> actuator.command
    # 导出四个块的输出；读取时用实例名拼出的完整路径，例如 Root.plant::y。
    fr.export(
        plant_output=plant.y,
        delayed=delayed.y,
        memory=memory.output,
        position=actuator.position_out,
    )


# #endregion 01-blocks-1


def main() -> None:
    # 命令行只保留一个可选的产物目录；省略时用临时目录，退出即清理。
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="编译产物目录；省略时自动清理")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="flyruler-standard-blocks-") as temporary:
        artifact_dir = args.output or Path(temporary)
        artifact_dir.mkdir(parents=True, exist_ok=True)
        # #region 01-blocks-2
        # dt=0.1 s；reuse 按声明与编译规格的身份复用产物。
        model_program = compilation.prepare(
            StandardBlocks.build("Root"),
            settings=ModelSettings(dt=0.1),
            context=OperationContext(store=artifact_dir),
        )
        model_target = compilation.compile(
            model_program,
            target=targets.casadi,
            context=OperationContext(store=artifact_dir),
        )
        model = runtime.bind(model_target)
        # StateSpace 的四个矩阵：A 系统矩阵、B 输入矩阵、C 输出矩阵、D 直通矩阵。
        params = model.p.build(
            {
                "Root.plant::A": [[0.0, 1.0], [-2.0, -3.0]],
                "Root.plant::B": [[0.0], [1.0]],
                "Root.plant::C": [[1.0, 0.0]],
                "Root.plant::D": [[0.0]],
            }
        )
        # 初值放在完整路径 Root.plant::x 上，输入恒为 1。
        state = model.x.build({"Root.plant::x": [1.0, 0.0]})
        u = model.u.build({"Root::command": [1.0]})
        # 只推进一个步长；discrete_fn 返回步末状态 result.x_next。
        result = model.discrete_fn(0.0, state, model.xd.build(), u, params)
        states = model.x.read(result.x_next, by="path")
        plant_state = model.to_numpy(states["Root.plant::x"]).reshape(-1)
        # 手算核对：A x + B u = [0, -1]，Euler 一步得 [1, 0] + 0.1*[0, -1]。
        np.testing.assert_allclose(plant_state, [1.0, -0.1])
        # #endregion 01-blocks-2
        # 断言通过后打印实际状态；第二行提醒另外三个块此处只构造、未参与推进。
        print(f"连续块状态：{plant_state.tolist()}")
        print("已构造 Delay(1 步)、Memory 与限位/限速 SimpleActuator。")


if __name__ == "__main__":
    main()
