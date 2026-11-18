"""运行一段标称 F-16 短仿真，并用标准 Recorder 保存结果。

在 models/fr_f16 下运行：

    just example-simulate

脚本用 CasADi 目标、RK4、0.01 s 步长编译默认 F-16，从配置里的标称状态与
控制出发推进 100 步（等效 1 s 仿真），把每步的状态、输入与输出写进
results/f16_nominal/nominal.parquet，最后打印末态的 NED 位置、机体系速度、
姿态四元数、马赫数、动压与气动力/力矩。

坐标系约定：pos_ned 为世界系 NED，单位 m，高度是 -pos_ned[2]；vel_body 为
机体系 FRD，单位 m/s；quat 是 scalar-first 的机体系到世界系四元数。
预期结果：打印末态各量并生成 parquet，数值不会出现 NaN。
"""

from __future__ import annotations

from pathlib import Path

import fly_ruler_core as fr
from fly_ruler_std.runtime.record import Recorder

from fr_f16 import (
    F16Config,
    F16InitialCondition,
    F16System,
    build_initial_state,
    build_input,
)


def main() -> None:
    # 标称配置给出初始位置、速度、姿态与控制，作为整段仿真的起点。
    cfg = F16Config.default()
    builder = F16System.build("Root", cfg)
    # 离线示例固定用 CasADi 目标，便于逐步取数并直接写入记录。
    model = fr.runtime.bind(
        fr.compiler.compile(
            fr.compiler.prepare(
                builder, settings=fr.ModelSettings(integrator="rk4", dt=0.01)
            ),
            target=fr.targets.casadi,
        )
    )
    # 初始化四个执行向量：x 由配置填充，xd/u/p 分别取零、初始控制与默认参数。
    x = model.to_numpy(build_initial_state(model, cfg))
    xd = model.to_numpy(model.xd.build())
    u = model.to_numpy(build_input(model, F16InitialCondition().control))
    p = model.to_numpy(model.p.default())
    # 记录目录相对当前工作目录，因此需要在 models/fr_f16 下运行本脚本。
    output_dir = Path("results") / "f16_nominal"
    recorder = Recorder(model, output_dir)

    # 单速率离线循环；仅在记录/主机读取边界转换数组。
    for step in range(100):
        result = model.discrete_fn(step * 0.01, x, xd, u, p)
        x = model.to_numpy(result.x_next)
        xd = model.to_numpy(result.xd_next)
        y = model.to_numpy(result.y)
        effects = model.to_numpy(result.effects)
        recorder.record(
            step, (step + 1) * 0.01, x=x, xd=xd, y=y, u=u, p=p, effect=effects
        )

    # 落盘为 parquet；重复运行会覆盖同一个文件。
    recorder.save("nominal")
    # y 是扁平输出向量，按完整路径读成命名字段后逐个打印。
    final = {
        **model.x.read(x, by="path"),
        **model.y.read(y, by="path"),
        **model.effects.read(effects, by="path"),
    }
    print(f"saved: {output_dir / 'nominal.parquet'}")
    # 末态量都用 SI：位置 m、速度 m/s、力 N、力矩 N*m，四元数为无量纲。
    print("final pos_ned (m):", model.to_numpy(final["Root.eom::pos_ned"]))
    print("final vel_body (m/s):", model.to_numpy(final["Root.eom::vel_body"]))
    print("final quat:", model.to_numpy(final["Root.eom::quat"]))
    print(
        "mach/qbar_pa:",
        model.to_numpy(final["Root.aero::mach"]),
        model.to_numpy(final["Root.aero::qbar_pa"]),
    )
    print("force_aero (N):", model.to_numpy(final["Root.aero::force_body"]))
    print("moment_aero (N*m):", model.to_numpy(final["Root::moment_aero"]))


if __name__ == "__main__":
    main()
