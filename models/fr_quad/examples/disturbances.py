"""评估若干 fr_quad 指令与风扰动场景。

主题：固定同一初值，依次改变 4 路电机指令与世界系风速，对每个场景求一次连续函数，
用 `max|xdot|` 概括状态导数大小，用平均转速概括旋翼工作点。

运行：

    cd models/fr_quad && just example-disturbances

预期结果：打印 `case / max|xdot| / rpm mean` 表；hover 一行转速接近配平转速，roll 与
pitch 因差动指令产生非零转动加速度，collective 抬高总距，north wind 改变气动力。

约定：电机指令与风速都用完整路径传入，风速单位为 m/s，方向取世界系 NED。
"""

from pathlib import Path

import numpy as np
from fly_ruler_core import ModelSettings, compiler, runtime, targets

from fr_quad import QuadSystem, build_initial_state, load_config


def main() -> None:
    """编译标称模型，对五组固定指令与风输入求一次连续导数。"""
    # 同一套初值与标称参数贯穿全部场景，只有输入不同，因此响应差异只来自指令与风。
    cfg = load_config(Path(__file__).resolve().parent.parent / "config.toml")
    model = runtime.bind(
        compiler.compile(
            compiler.prepare(
                QuadSystem.build("Root", cfg),
                settings=ModelSettings(integrator="rk4", dt=0.01),
            ),
            target=targets.casadi,
        )
    )
    x = build_initial_state(model, cfg, altitude_agl_m=1.0)
    xd = model.xd.build()
    p = model.p.default()
    # 四路指令的固定顺序为 FR、RL、FL、RR（右前、左后、左前、右后）。
    # roll 与 pitch 用两组旋翼的差动指令产生力矩，collective 四路同增以抬高总距，
    # north wind 只改世界系 NED 风速，指令保持全零以便单独观察风的作用。
    cases = {
        "hover": (np.zeros(4), np.zeros(3)),
        "roll": (np.array([0.08, -0.08, -0.08, 0.08]), np.zeros(3)),
        "pitch": (np.array([0.08, 0.08, -0.08, -0.08]), np.zeros(3)),
        "collective": (np.full(4, 0.08), np.zeros(3)),
        "north wind": (np.zeros(4), np.array([5.0, 0.0, 0.0])),
    }

    print(f"{'case':>12}  {'max|xdot|':>12}  {'rpm mean':>10}")
    # #region 03-simulate-1
    # 每个场景只调用 continuous_fn 求一次导数，不推进时间，便于直接比较瞬时受力。
    for name, (command, wind) in cases.items():
        u = model.u.build(
            {
                "Root::motor_cmds": command,
                "Root::wind_ned": wind,
                "Root::sensor_noise": np.zeros(19),
            }
        )
        xdot, _, y, _ = model.continuous_fn(0.0, x, xd, u, p)
        # y.read(by="path") 还原完整路径；rpm 为四旋翼平均转速，用作工作点概览。
        output = model.y.read(y, by="path")
        print(
            f"{name:>12}  {np.max(np.abs(model.to_numpy(xdot))):12.3e}  "
            f"{np.mean(model.to_numpy(output['Root::rpm'])):10.1f}"
        )


# #endregion 03-simulate-1


if __name__ == "__main__":
    main()
