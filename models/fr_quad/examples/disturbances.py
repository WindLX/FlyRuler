"""从相同初态推进 0.1 s，比较差动电机指令和 NED 风的响应。"""

from pathlib import Path

import fly_ruler_core as fr
import numpy as np

from fr_quad import (
    QuadSystem,
    build_initial_state,
    build_input,
    load_config,
    read_observation,
)


def main() -> None:
    """等待电机滞后产生实际转速变化后比较物理反馈。"""
    cfg = load_config(Path(__file__).resolve().parent.parent / "config.toml")
    program = fr.compiler.prepare(
        QuadSystem.build("Root", cfg),
        settings=fr.ModelSettings(integrator="rk4", dt=0.005),
    )
    model = fr.runtime.bind(fr.compiler.compile(program, target=fr.targets.casadi))
    x0 = build_initial_state(model, cfg, altitude_agl_m=1.0)
    p = model.p.default()
    # FR/RL/FL/RR：正滚转由左侧增推，正俯仰由前侧增推。
    cases = {
        "nominal": ((0.0, 0.0, 0.0, 0.0), (0.0, 0.0, 0.0)),
        "roll": ((-0.08, 0.08, 0.08, -0.08), (0.0, 0.0, 0.0)),
        "pitch": ((0.08, -0.08, 0.08, -0.08), (0.0, 0.0, 0.0)),
        "collective": ((0.08,) * 4, (0.0, 0.0, 0.0)),
        "north wind": ((0.0,) * 4, (5.0, 0.0, 0.0)),
    }
    # #region 03-simulate-1
    for name, (command, wind) in cases.items():
        x, xd = x0, model.xd.build()
        u = build_input(model, command, wind_ned=wind)
        for step in range(20):
            x, xd, y, _ = model.discrete_fn(step * 0.005, x, xd, u, p)
        observation = read_observation(model, y, clean=True)
        print(
            f"{name:>12}: rates={observation.rates_body}, "
            f"rpm_mean={np.mean(observation.motor_rpms):.1f}"
        )
    # #endregion 03-simulate-1


if __name__ == "__main__":
    main()
