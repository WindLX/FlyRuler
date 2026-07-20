"""Run a short fr_quad simulation and save it with Recorder."""

from pathlib import Path
from typing import cast

import fly_ruler_core as fr
import numpy as np
from fly_ruler_std.runtime import Recorder

from fr_quad import QuadSystem, build_initial_state, load_config


def main() -> None:
    root = Path(__file__).resolve().parent.parent
    cfg = load_config(root / "config.toml")
    model = fr.Compiler(
        fr.CompilerSpec(backend=fr.backends.numpy, integrator="rk4", dt=0.01)
    ).compile(cast(fr.PyIrBuilder, QuadSystem(cfg, name="Root")))
    x = build_initial_state(model, cfg, altitude_agl_m=1.0)
    xd = model.xd.build()
    u = model.u.build(
        {
            "Root::motor_cmds": np.zeros(4),
            "Root::wind_ned": np.zeros(3),
            "Root::sensor_noise": np.zeros(19),
        }
    )
    p = model.p.default()
    recorder = Recorder(model, Path("results/quad_nominal"))

    for step in range(300):
        x, xd, y, effects = model.discrete_fn(step * 0.01, x, xd, u, p)
        recorder.record(
            step, (step + 1) * 0.01, x=x, xd=xd, y=y, u=u, p=p, effect=effects
        )

    recorder.save("simulation")
    output = model.y.read(y, by="path")
    print("saved: results/quad_nominal/simulation.parquet")
    print("final pos_ned:", output["Root::pos_ned"])
    print("final vel_ned:", output["Root::vel_ned"])


if __name__ == "__main__":
    main()
