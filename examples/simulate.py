"""Run a short nominal fr_quad simulation and save it with std Recorder."""

from __future__ import annotations

from pathlib import Path

import fly_ruler_core as fr
import numpy as np
from _common import DT, compile_model, load_example_config, nominal_state
from fly_ruler_std.runtime import Recorder


def main() -> None:
    cfg = load_example_config()
    model = compile_model(cfg, fr.backends.numpy)

    x = nominal_state(model, cfg, altitude_m=0.0)
    xd = model.xd.build()
    u = model.u.build({"Root::motor_cmds": np.zeros(4)})
    p = model.p.default()

    output_dir = Path("results") / "quad_nominal"
    recorder = Recorder(model, output_dir)

    y = None
    for step in range(300):
        t = step * DT
        x, xd, y, effects = model.discrete_fn(t, x, xd, u, p)
        x = np.asarray(x, dtype=float)
        recorder.record(step=step, time=t + DT, x=x, xd=xd, y=y, u=u, p=p)

    if y is None:
        raise RuntimeError("simulation produced no output")
    final = model.y.read(np.asarray(y, dtype=float))
    print(f"saved: {output_dir / 'simulation.parquet'}")
    print(f"final pos_ned: {final['pos_ned']}")
    print(f"final vel_ned: {final['vel_ned']}")

    recorder.save("simulation")


if __name__ == "__main__":
    main()
