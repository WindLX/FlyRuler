"""Run a short baseline simulation and save Recorder output."""

from __future__ import annotations

from pathlib import Path
from typing import cast

import fly_ruler_core as fr
import numpy as np
from fly_ruler_std.runtime import Recorder

from __MODEL_PACKAGE__ import AircraftConfig, AircraftSystem, build_initial_state


def main() -> None:
    cfg = AircraftConfig()
    model = fr.Compiler(
        fr.CompilerSpec(backend=fr.backends.numpy, integrator="rk4", dt=0.01)
    ).compile(cast(fr.PyIrBuilder, AircraftSystem(cfg, name="Root")))
    x = build_initial_state(model, cfg)
    xd = model.xd.build()
    u = model.u.build({"Root::throttle": np.array([0.5])})
    p = model.p.default()
    recorder = Recorder(model, Path("results") / "baseline")

    for step in range(100):
        t = step * 0.01
        x, xd, y, effects = model.discrete_fn(t, x, xd, u, p)
        recorder.record(
            step=step,
            time=t + 0.01,
            x=x,
            xd=xd,
            y=y,
            u=u,
            p=p,
            effect=effects,
        )

    recorder.save("simulation")
    print("saved results/baseline/simulation.parquet")


if __name__ == "__main__":
    main()
