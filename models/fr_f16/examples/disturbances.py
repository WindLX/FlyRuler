"""评估 F-16 的风、Dryden、传感器噪声与不确定度输入。

在 models/fr_f16 下运行：

    just example-disturbances

脚本用 RK4、0.01 s 步长编译 CasADi 目标的默认 F-16，再构造五种情形：
标称、12 m/s 稳态风、叠加 Dryden 紊流、23 通道传感器噪声，以及质量、惯量、
气动与推力各 10% 的不确定度。每个情形只做一次连续求值，然后打印 TAS、
马赫数、稳态风与阵风输出、质量与推力，以及噪声通道带来的输出偏差范数。

需要的依赖只有 NumPy 与 std。预期结果：五行情形各自打印一组数值，
稳态风与 Dryden 两行的 wind_steady/wind_gust 非零，标称行的偏差范数为零。
"""

from collections.abc import Mapping
from typing import Any, cast

import fly_ruler_core as fr
import numpy as np
from fly_ruler_core.model.layout import VariableInfo

from fr_f16 import (
    F16Config,
    F16InitialCondition,
    F16System,
    build_initial_state,
    build_input,
)


def main() -> None:
    # 五种情形只改参数、输入或状态，因此编译一次模型即可全部覆盖。
    cfg = F16Config.default()
    model = fr.runtime.bind(
        fr.compiler.compile(
            fr.compiler.prepare(
                F16System.build("Root", cfg),
                settings=fr.ModelSettings(integrator="rk4", dt=0.01),
            ),
            target=fr.targets.casadi,
        )
    )
    # 先准备标称状态、输入与参数，后面每个情形只替换其中一部分。
    x = model.to_numpy(build_initial_state(model, cfg))
    xd = model.xd.build()
    nominal_u = model.to_numpy(build_input(model, F16InitialCondition().control))
    nominal_p = model.to_numpy(model.p.default())

    # 参数按完整路径读写：p.read 取字典，改字段后再用 p.build 打回向量。
    parameters = {
        path: model.to_numpy(value)
        for path, value in model.p.read(nominal_p, by="path").items()
    }
    # 稳态风取 12 m/s、来向 35°；方向以 NED 北向为基准，接口接收弧度。
    parameters["Root.wind.params::wind_speed"] = np.array([12.0])
    parameters["Root.wind.params::wind_direction"] = np.array([np.deg2rad(35.0)])
    steady_p = model.to_numpy(
        model.p.build(cast(Mapping[str | VariableInfo, Any], parameters))
    )

    parameters = {
        path: model.to_numpy(value)
        for path, value in model.p.read(nominal_p, by="path").items()
    }
    parameters["Root.wind.params::wind_speed"] = np.array([12.0])
    parameters["Root.wind.params::wind_direction"] = np.array([np.deg2rad(35.0)])
    # turbulence_level 打开 Dryden 紊流，四个白噪声通道驱动 u/v/w 与角速率。
    parameters["Root.wind.params::turbulence_level"] = np.array([3.0])
    dryden_p = model.to_numpy(
        model.p.build(cast(Mapping[str | VariableInfo, Any], parameters))
    )
    # dryden_noise 的四个分量是本步注入的标准化白噪声，量级在 0.1 到 1 之间。
    dryden_u_native = build_input(
        model,
        F16InitialCondition().control,
        dryden_noise=np.array([0.4, -0.2, 0.3, -0.1]),
    )
    dryden_u = model.to_numpy(dryden_u_native)
    # Dryden 紊流带自己的状态，必须先推进一步才能得到有意义的阵风输出。
    dryden_x = model.to_numpy(model.discrete_fn(0.0, x, xd, dryden_u, dryden_p)[0])

    # 传感器噪声占满 23 个输出通道，这里用 -1 到 1 的线性分布激发。
    sensor_u_native = build_input(
        model,
        F16InitialCondition().control,
        sensor_noise=np.linspace(-1.0, 1.0, 23),
    )

    sensor_u = model.to_numpy(sensor_u_native)
    # 不确定度按相对比例给出：质量、气动与推力各 10%，惯量只扰动第一项。
    parameters = {
        path: model.to_numpy(value)
        for path, value in model.p.read(nominal_p, by="path").items()
    }
    parameters["Root.mass::mass_unc"] = np.array([0.10])
    parameters["Root.mass::inertia_unc"] = np.array([0.10, 0.0, 0.0, 0.0, 0.0, 0.0])
    parameters["Root.aero::coefficient_unc"] = np.array([0.10, 0.0, 0.0, 0.0, 0.0, 0.0])
    parameters["Root.propulsion::thrust_unc"] = np.array([0.10])
    uncertain_p = model.to_numpy(
        model.p.build(cast(Mapping[str | VariableInfo, Any], parameters))
    )

    # 五个情形共享同一份初值；Dryden 使用上一步推进后的状态。
    cases = [
        ("nominal", x, nominal_u, nominal_p),
        ("steady wind", x, nominal_u, steady_p),
        ("Dryden", dryden_x, dryden_u, dryden_p),
        ("sensor noise", x, sensor_u, nominal_p),
        ("uncertainty", x, nominal_u, uncertain_p),
    ]
    # 每个情形只做一次连续求值，观察同一时刻各输出的差异。
    for label, case_x, case_u, case_p in cases:
        _, _, y, effects = model.continuous_fn(0.01, case_x, xd, case_u, case_p)
        output = {
            **model.y.read(y, by="path"),
            **model.effects.read(effects, by="path"),
        }
        # 输出都用完整路径读取：Root::tas、Root::wind_steady 等。
        print(f"{label}:")
        print(
            "  TAS/mach:",
            model.to_numpy(output["Root.aero::tas"]),
            model.to_numpy(output["Root.aero::mach"]),
        )
        print(
            "  steady/gust wind:",
            model.to_numpy(output["Root.wind::steady"]),
            model.to_numpy(output["Root.wind::gust"]),
        )
        print(
            "  mass/thrust:",
            model.to_numpy(output["Root.mass::mass"]),
            model.to_numpy(output["Root.propulsion::force_body"]),
        )
        # y 与 clean_y 之差即噪声通道的总偏差，用二范数汇总成一个数。
        print(
            "  sensor delta norm:",
            np.linalg.norm(model.to_numpy(output["Root::y"] - output["Root::clean_y"])),
        )


if __name__ == "__main__":
    main()
