"""运行一段短的 fr_quad 仿真并用 Recorder 保存结果。

主题：用标称配置把四旋翼模型推进 300 步（dt=0.01 s，共 3 s），逐样本记录状态、
输入与输出，并写成 Parquet 供后续回看。

运行：

    cd models/fr_quad && just example-simulate

预期结果：打印 `saved: results/quad_nominal/simulation.parquet`，随后给出末态世界系
位置与速度；产物落在 `models/fr_quad/results/quad_nominal/` 下。

约定：位置与速度取世界系 NED，姿态四元数为 scalar-first `[w, x, y, z]`（机体系相对
世界系），角速度在机体系 FRD，转速单位为 rpm，时间单位为秒。
"""

from pathlib import Path

import numpy as np
from fly_ruler_core import ModelSettings, compiler, runtime, targets
from fly_ruler_std.runtime.record import Recorder

from fr_quad import QuadSystem, build_initial_state, load_config


def main() -> None:
    """编译标称模型、装配零扰动初值，推进 300 步并落盘。"""
    # #region quad-1
    # config.toml 提供质量、气动、旋翼与地面参数，同一份 cfg 同时驱动构建与初值装配。
    root = Path(__file__).resolve().parent.parent
    cfg = load_config(root / "config.toml")
    # 用 RK4、dt=0.01 s 编译 CasADi 后端。
    model = runtime.bind(
        compiler.compile(
            compiler.prepare(
                QuadSystem.build("Root", cfg),
                settings=ModelSettings(integrator="rk4", dt=0.01),
            ),
            target=targets.casadi,
        )
    )
    # altitude_agl_m 是最低接地点到地面的间隙，1.0 m 表示略微离地起算。
    x = build_initial_state(model, cfg, altitude_agl_m=1.0)
    xd = model.xd.build()
    # 输入用完整路径装配：4 路归一化电机指令、3 路世界系 NED 风速、19 路传感器噪声。
    # motor_cmds 的元素取值区间为 [-1, 1]，全零对应 PWM 中位，接近悬停所需总距。
    u = model.u.build(
        {
            "Root::motor_cmds": np.zeros(4),
            "Root::wind_ned": np.zeros(3),
            "Root::sensor_noise": np.zeros(19),
        }
    )
    # default() 取声明中的标称参数，因此不确定度相关量保持零扰动。
    p = model.p.default()
    # #region 03-simulate-1
    # Recorder 绑定模型以确定列布局，记录目录不存在时会自动创建。
    recorder = Recorder(model, Path("results/quad_nominal"))

    # discrete_fn 推进一步 dt 并返回新状态、离散状态、输出与 effect。
    # 它不修改入参，所以每步都要显式接收返回值；effect 携带地面接触等代数信息。
    for step in range(300):
        x, xd, y, effects = model.discrete_fn(step * 0.01, x, xd, u, p)
        recorder.record(
            step, (step + 1) * 0.01, x=x, xd=xd, y=y, u=u, p=p, effect=effects
        )

    # save 把缓冲区写成 Parquet，文件名自动补上扩展名。
    recorder.save("simulation")
    # #endregion 03-simulate-1
    # y.read(by="path") 把扁平数值向量还原为完整路径到分量的映射。
    output = model.y.read(y, by="path")
    print("saved: results/quad_nominal/simulation.parquet")
    print("final pos_ned:", model.to_numpy(output["Root::pos_ned"]))
    print("final vel_ned:", model.to_numpy(output["Root::vel_ned"]))


# #endregion quad-1


if __name__ == "__main__":
    main()
