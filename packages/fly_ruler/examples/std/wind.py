"""标准风模型：风切变、稳定风与 Dryden 湍流的信号连接。

运行：``python packages/fly_ruler/examples/std/wind.py [--output 目录]``。
坐标约定：DCM 为 BODY-FRD 到 NED；风向以弧度表示，风速和高度使用 SI。
零白噪声输入用于确定性演示，不代表湍流消失时的随机统计验证。
"""

from __future__ import annotations

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import fly_ruler_core as fr
import numpy as np
from fly_ruler_std.blocks.wind import (
    DrydenConfig,
    DrydenTurbulence,
    SteadyWind,
    SteadyWindConfig,
    WindShear,
    WindShearConfig,
)


@fr.system
def WindSystem() -> None:
    dcm = fr.input("DCM", (3, 3))
    altitude = fr.input("altitude", (1,))
    airspeed = fr.input("airspeed", (1,))
    wind_speed = fr.input("wind_speed", (1,))
    wind_direction = fr.input("wind_direction", (1,))
    turbulence_probability = fr.input("turb_prob", (1,))
    noise = fr.input("noise", (4,))
    shear = WindShear("shear", WindShearConfig(runway_altitude=0.0))
    steady = SteadyWind("steady", SteadyWindConfig(enable_wind_shear=True))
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
    altitude >> shear.altitude
    altitude >> dryden.altitude
    airspeed >> dryden.airspeed
    wind_speed >> steady.wind_speed
    wind_direction >> steady.wind_direction
    wind_direction >> dryden.wind_direction
    dcm >> steady.DCM
    dcm >> dryden.DCM
    noise >> dryden.noise
    turbulence_probability >> dryden.turb_prob
    shear.shear_factor >> steady.wind_shear_factor
    fr.export(
        shear_factor=shear.shear_factor,
        steady_wind=steady.steady_wind,
        gust_velocity=dryden.gust_vel_body,
        gust_rate=dryden.gust_omega_body,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="编译产物目录；省略时自动清理")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="flyruler-wind-") as temporary:
        artifact_dir = args.output or Path(temporary)
        artifact_dir.mkdir(parents=True, exist_ok=True)
        model = fr.Compiler(
            fr.CompilerSpec(dt=0.02, artifact_dir=artifact_dir, cache_policy="rebuild")
        ).compile(WindSystem.build("Root"), target=fr.targets.numpy)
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
        _, _, output, _ = model.continuous_fn(
            0.0, model.x.build(), model.xd.build(), u, model.p.build()
        )
        values = model.y.read(output, by="path")
        for name in ("shear_factor", "steady_wind", "gust_velocity", "gust_rate"):
            print(
                f"{name}={model.to_numpy(values[f'Root::{name}']).reshape(-1).tolist()}"
            )


if __name__ == "__main__":
    main()
