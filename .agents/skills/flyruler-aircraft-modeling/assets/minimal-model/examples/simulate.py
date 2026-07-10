"""Run a short baseline simulation and save Recorder output."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from _common import compile_model
from fly_ruler_std.runtime import Recorder

from __MODEL_PACKAGE__.system import build_initial_state


def main() -> None:
    model = compile_model()
    x = build_initial_state(model)
    xd = model.xd.build()
    u = model.u.build({"Root::throttle": np.array([0.5])})
    p = model.p.default()
    recorder = Recorder(model, Path("results") / "baseline")

    for step in range(100):
        t = step * 0.01
        x, xd, y, _effects = model.discrete_fn(t, x, xd, u, p)
        recorder.record(step=step, time=t + 0.01, x=x, xd=xd, y=y, u=u, p=p)

    recorder.save("simulation")
    print("saved results/baseline/simulation.parquet")


if __name__ == "__main__":
    main()
