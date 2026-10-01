"""Evaluate several fr_quad command and wind disturbances."""

from pathlib import Path
from typing import cast

import fly_ruler_core as fr
import numpy as np

from fr_quad import QuadSystem, build_initial_state, load_config


def main() -> None:
    cfg = load_config(Path(__file__).resolve().parent.parent / "config.toml")
    model = fr.Compiler(
        fr.CompilerSpec(backend=fr.backends.numpy, integrator="rk4", dt=0.01)
    ).compile(cast(fr.PyIrBuilder, QuadSystem(cfg, name="Root")))
    x = build_initial_state(model, cfg, altitude_agl_m=1.0)
    xd = model.xd.build()
    p = model.p.default()
    cases = {
        "hover": (np.zeros(4), np.zeros(3)),
        "roll": (np.array([0.08, -0.08, -0.08, 0.08]), np.zeros(3)),
        "pitch": (np.array([0.08, 0.08, -0.08, -0.08]), np.zeros(3)),
        "collective": (np.full(4, 0.08), np.zeros(3)),
        "north wind": (np.zeros(4), np.array([5.0, 0.0, 0.0])),
    }

    print(f"{'case':>12}  {'max|xdot|':>12}  {'rpm mean':>10}")
    for name, (command, wind) in cases.items():
        u = model.u.build(
            {
                "Root::motor_cmds": command,
                "Root::wind_ned": wind,
                "Root::sensor_noise": np.zeros(19),
            }
        )
        xdot, _, y, _ = model.continuous_fn(0.0, x, xd, u, p)
        output = model.y.read(y, by="path")
        print(
            f"{name:>12}  {np.max(np.abs(xdot)):12.3e}  "
            f"{np.mean(output['Root::rpm']):10.1f}"
        )


if __name__ == "__main__":
    main()
