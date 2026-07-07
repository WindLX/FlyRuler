"""Run a short nominal F-16 simulation and save it with the standard Recorder."""

from __future__ import annotations

from pathlib import Path

import fly_ruler_core as fr
import numpy as np
from fly_ruler_core import PyIrBuilder
from fly_ruler_std.runtime import Recorder

from fr_f16 import F16Config, F16System, build_initial_state, build_input


def main() -> None:
    cfg = F16Config.default()
    builder = F16System(cfg, name="Root")
    assert isinstance(builder, PyIrBuilder)
    model = fr.Compiler(
        fr.CompilerSpec(backend=fr.backends.numpy, integrator="rk4", dt=0.01)
    ).compile(builder)
    x = build_initial_state(model, cfg)
    xd = model.xd.build()
    u = build_input(model, cfg.initial.control)
    p = model.p.default()
    output_dir = Path("results") / "f16_nominal"
    recorder = Recorder(model, output_dir)

    y = None
    for step in range(100):
        x, xd, y, effects = model.discrete_fn(
            step * 0.01,
            x,
            xd,
            u,
            p,
        )
        x = np.asarray(x)
        y = np.asarray(y)
        recorder.record(step=step, time=(step + 1) * 0.01, x=x, y=y, u=u, p=p)

    recorder.save("nominal")
    if y is None:
        raise RuntimeError("simulation produced no output")
    final = model.y.read(y)
    print(f"saved: {output_dir / 'nominal.parquet'}")
    print("final pos_ned (m):", final["pos_ned"])
    print("final vel_body (m/s):", final["vel_body"])
    print("final quat:", final["quat"])
    print("mach/qbar_pa:", final["mach"], final["qbar_pa"])
    print("force_aero (N):", final["force_aero"])
    print("moment_aero (N*m):", final["moment_aero"])
    print("coefficients [Cx,Cz,Cm,Cy,Cn,Cl]:", final["coefficients"])


if __name__ == "__main__":
    main()
