"""标准风模型：风切变、稳定风与 Dryden 湍流的信号连接。

运行：``python packages/fly_ruler/examples/std/wind.py [--output 目录]``。
坐标约定：DCM 为 BODY-FRD 到 NED；风向以弧度表示，风速和高度使用 SI。
零白噪声输入用于确定性演示，不代表湍流消失时的随机统计验证。
预期：打印 shear_factor、steady_wind、gust_velocity、gust_rate 四组导出量。在
高度 100 m、空速 55 m/s、风速 8 m/s、风向 0 rad、湍流概率 0 且噪声全零的基准
工况下，风切变因子约为 0.873，机体系稳定风约为 -6.99 m/s，阵风与阵风变化率
为零，说明零噪声输入下湍流通道保持静止。
"""

from __future__ import annotations

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from fly_ruler_core import ModelSettings, OperationContext, runtime, targets
from fly_ruler_core import api as fr
from fly_ruler_core import compiler as compilation
from fly_ruler_std.blocks.wind import (
    DrydenConfig,
    DrydenTurbulence,
    SteadyWind,
    SteadyWindConfig,
    WindShear,
    WindShearConfig,
)


# #region 04-physics-1
@fr.system
def WindSystem() -> None:
    # 输入分三类：飞行状态（DCM、高度、空速）、风场参数（风速、风向），
    # 以及湍流激励（概率、四路噪声）。
    dcm = fr.input("DCM", (3, 3))
    altitude = fr.input("altitude", (1,))
    airspeed = fr.input("airspeed", (1,))
    wind_speed = fr.input("wind_speed", (1,))
    wind_direction = fr.input("wind_direction", (1,))
    turbulence_probability = fr.input("turb_prob", (1,))
    noise = fr.input("noise", (4,))
    # WindShear 只按高度给出无量纲切变因子，跑道高度取 0 m。
    shear = WindShear("shear", WindShearConfig(runway_altitude=0.0))
    # SteadyWind 接收切变因子，把水平风矢量旋转到机体系；DCM 为 BODY-FRD→NED。
    steady = SteadyWind("steady", SteadyWindConfig(enable_wind_shear=True))
    # DrydenTurbulence 用空速、高度和噪声生成阵风速度与角速率；此处关闭三个
    # 参数暴露开关，改用配置里的固定值。
    dryden = DrydenTurbulence(
        "dryden",
        DrydenConfig(
            expose_wind_speed_low=False,
            expose_scale_length_high=False,
            expose_wing_span=False,
            wind_speed_low=12.0,
            scale_length_high=533.4,
            wing_span=10.0,
        ),
    )
    # #endregion 04-physics-1
    # #region 04-physics-2
    # 高度同时送入切变与湍流模型，空速只参与湍流时间尺度的计算。
    altitude >> shear.altitude
    altitude >> dryden.altitude
    airspeed >> dryden.airspeed
    # 风速与风向送入稳定风，风向同时给湍流决定阵风方向。
    wind_speed >> steady.wind_speed
    wind_direction >> steady.wind_direction
    wind_direction >> dryden.wind_direction
    # 同一个 DCM 送给两个风模型，保证输出都落在机体系。
    dcm >> steady.DCM
    dcm >> dryden.DCM
    # 四路噪声对应 u/v/w 速度与角速率的随机激励，湍流概率控制其生效程度。
    noise >> dryden.noise
    turbulence_probability >> dryden.turb_prob
    # 切变因子从 WindShear 流入 SteadyWind，形成随高度变化的风速。
    shear.shear_factor >> steady.wind_shear_factor
    # 导出四组结果：切变因子、机体系稳定风、机体系阵风速度与阵风角速率。
    fr.export(
        shear_factor=shear.shear_factor,
        steady_wind=steady.steady_wind,
        gust_velocity=dryden.gust_vel_body,
        gust_rate=dryden.gust_omega_body,
    )


# #endregion 04-physics-2


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="编译产物目录；省略时自动清理")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="flyruler-wind-") as temporary:
        artifact_dir = args.output or Path(temporary)
        artifact_dir.mkdir(parents=True, exist_ok=True)
        model_program = compilation.prepare(
            WindSystem.build("Root"),
            settings=ModelSettings(dt=0.02),
            context=OperationContext(store=artifact_dir, cache="refresh"),
        )
        model_target = compilation.compile(
            model_program,
            target=targets.casadi,
            context=OperationContext(store=artifact_dir, cache="refresh"),
        )
        model = runtime.bind(model_target)
        # 基准工况：单位 DCM（机体系与 NED 重合）、100 m 高度、55 m/s 空速、
        # 8 m/s 北风、零湍流概率与全零噪声。
        u = model.u.build(
            {
                "Root::DCM": np.eye(3),
                "Root::altitude": [100.0],
                "Root::airspeed": [55.0],
                "Root::wind_speed": [8.0],
                "Root::wind_direction": [0.0],
                "Root::turb_prob": [0.0],
                "Root::noise": np.zeros(4),
            }
        )
        # 在 t=0 调一次连续函数取输出，不推进状态。
        _, _, output, _ = model.continuous_fn(
            0.0, model.x.build(), model.xd.build(), u, model.p.build()
        )
        values = model.y.read(output, by="path")
        # 按完整路径取四个导出量并打印，便于核对数值与符号。
        for name in ("shear_factor", "steady_wind", "gust_velocity", "gust_rate"):
            print(
                f"{name}={model.to_numpy(values[f'Root::{name}']).reshape(-1).tolist()}"
            )


if __name__ == "__main__":
    main()
