"""仿真无动力四旋翼落到地面模型的过程。

主题：把初始转速置零，让四旋翼从 10 m 高度自由下落，观察 5 s 内的位置与速度轨迹，
以及触地后地面接触模型如何耗散能量并把机体稳定在接触平衡位置。

运行：

    cd models/fr_quad && just example-free-fall

预期结果：每 0.5 s 打印一行世界系 NED 位置与速度；z 分量逐步向地面值收敛，触地后
速度衰减到零，脚本以一句说明收尾表示车辆落稳。

约定：位置与速度都取世界系 NED，时间单位为秒。
"""

from pathlib import Path

import numpy as np
from fly_ruler_core import ModelSettings, compiler, runtime, targets

from fr_quad.config import load_config
from fr_quad.system import QuadSystem, build_initial_state


def main() -> None:
    """置零旋翼转速后从 10 m 落下，共 5 s，并抽样打印轨迹。"""
    config_path = Path(__file__).parent.parent / "config.toml"
    # #region 04-scenarios-1
    # 用 model_copy 覆盖 initial_rpm，避免改动磁盘上的 config.toml。
    # initial_rpm=0 表示旋翼初始不转，配合最低指令形成无动力下落。
    rotor_cfg = load_config(config_path)
    rotor_cfg = rotor_cfg.model_copy(update={"initial_rpm": 0.0})

    # 配置是编译期输入，因此修改转速后要重新构建 IR 并重新编译模型。
    ir = QuadSystem.build("Root", rotor_cfg)
    model = runtime.bind(
        compiler.compile(
            compiler.prepare(ir, settings=ModelSettings(integrator="rk4", dt=0.01)),
            target=targets.casadi,
        )
    )

    # altitude_agl_m=10.0 让最低接地点离地 10 m；motor_cmds=-1 为最小归一化指令。
    # 以上两者共同保证仿真从静止悬空开始，只受重力与地面接触作用。
    p0 = model.p.default()
    x0 = build_initial_state(model, rotor_cfg, altitude_agl_m=10.0)
    xd0 = model.xd.build()
    u0 = model.u.build(
        {
            "Root::motor_cmds": np.full(4, -1.0),
            "Root::wind_ned": np.zeros(3),
            "Root::sensor_noise": np.zeros(19),
        }
    )
    # #endregion 04-scenarios-1

    x, xd = x0, xd0
    print("Free-fall simulation (dt=0.01 s, 500 steps = 5 s)")
    print(
        f"{'t/s':>6}  {'x/m':>8}  {'y/m':>8}  {'z/m':>8}  "
        f"{'vx/(m/s)':>10}  {'vy/(m/s)':>10}  {'vz/(m/s)':>10}"
    )

    # 循环走 501 步以覆盖 t=0 到 5 s 的整数采样；每 50 步输出一次以免刷屏。
    for i in range(501):
        t = i * 0.01
        x, xd, y, _ = model.discrete_fn(t, x, xd, u0, p0)
        y_map = model.y.read(y, by="path")
        if i % 50 == 0:
            pos = model.to_numpy(y_map["Root::pos_ned"]).reshape(-1)
            vel = model.to_numpy(y_map["Root::vel_ned"]).reshape(-1)
            print(
                f"{t:6.2f}  {pos[0]:8.3f}  {pos[1]:8.3f}  {pos[2]:8.3f}  "
                f"{vel[0]:10.3f}  {vel[1]:10.3f}  {vel[2]:10.3f}"
            )

    print("\nExpected: the vehicle falls, contacts the ground, and settles.")


if __name__ == "__main__":
    main()
