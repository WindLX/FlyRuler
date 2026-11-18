"""从离地 1 m 开始推进 3 s，并记录状态、物理观测和诊断。"""

from pathlib import Path

import fly_ruler_core as fr
from fly_ruler_std.runtime.record import Recorder

from fr_quad import (
    QuadSystem,
    build_initial_state,
    build_input,
    load_config,
    read_observation,
)


def main() -> None:
    """运行标称模型并把端点样本保存为 Parquet。"""
    # #region quad-1
    root = Path(__file__).resolve().parent.parent
    cfg = load_config(root / "config.toml")
    program = fr.compiler.prepare(
        QuadSystem.build("Root", cfg),
        settings=fr.ModelSettings(integrator="rk4", dt=0.01),
    )
    model = fr.runtime.bind(fr.compiler.compile(program, target=fr.targets.casadi))
    x = build_initial_state(model, cfg, altitude_agl_m=1.0)
    xd = model.xd.build()
    u = build_input(model, (0.0,) * 4)
    p = model.p.default()
    # #region 03-simulate-1
    recorder = Recorder(model, root / "results/quad_nominal")
    for step in range(300):
        x, xd, y, effects = model.discrete_fn(step * 0.01, x, xd, u, p)
        recorder.record(
            step, (step + 1) * 0.01, x=x, xd=xd, y=y, u=u, p=p, effect=effects
        )
    recorder.save("simulation")
    # #endregion 03-simulate-1
    observation = read_observation(model, y, clean=True)
    print("saved: results/quad_nominal/simulation.parquet")
    print("final pos_ned:", observation.position_ned)
    print("final vel_ned:", observation.velocity_ned)
    # #endregion quad-1


if __name__ == "__main__":
    main()
