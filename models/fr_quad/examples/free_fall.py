"""初始转速为零，从离地 10 m 开始下落并观察 5 s 内的地面接触。"""

from pathlib import Path

import fly_ruler_core as fr

from fr_quad import (
    QuadSystem,
    build_initial_state,
    build_input,
    load_config,
    read_observation,
)


def main() -> None:
    """不修改物理配置，直接设置无动力初态与最低指令。"""
    # #region 04-scenarios-1
    cfg = load_config(Path(__file__).resolve().parent.parent / "config.toml")
    program = fr.compiler.prepare(
        QuadSystem.build("Root", cfg),
        settings=fr.ModelSettings(integrator="rk4", dt=0.01),
    )
    model = fr.runtime.bind(fr.compiler.compile(program, target=fr.targets.casadi))
    x = build_initial_state(model, cfg, altitude_agl_m=10.0, motor_rpm=0.0)
    xd = model.xd.build()
    u = build_input(model, (-1.0,) * 4)
    p = model.p.default()
    # #endregion 04-scenarios-1
    print("t/s    position NED/m                     velocity NED/(m/s)")
    for step in range(500):
        x, xd, y, _ = model.discrete_fn(step * 0.01, x, xd, u, p)
        if (step + 1) % 50 == 0:
            observation = read_observation(model, y, clean=True)
            print(
                f"{(step + 1) * 0.01:.2f}  {observation.position_ned}  "
                f"{observation.velocity_ned}"
            )


if __name__ == "__main__":
    main()
