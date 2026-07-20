"""Run a short nominal F-16 simulation and save it with the standard Recorder."""

from __future__ import annotations

from pathlib import Path
from typing import cast

import fly_ruler_core as fr
from fly_ruler_core import PyIrBuilder
from fly_ruler_std.runtime import Recorder

from fr_f16 import F16Config, F16System, build_initial_state, build_input


def main() -> None:
    cfg = F16Config.default()
    builder = cast(PyIrBuilder, F16System(cfg, name="Root"))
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
        recorder.record(
            step,
            (step + 1) * 0.01,
            x=x,
            xd=xd,
            y=y,
            u=u,
            p=p,
            effect=effects,
        )

    recorder.save("nominal")
    if y is None:
        raise RuntimeError("simulation produced no output")
    final = model.y.read(y, by="path")
    print(f"saved: {output_dir / 'nominal.parquet'}")
    print("final pos_ned (m):", final["Root::pos_ned"])
    print("final vel_body (m/s):", final["Root::vel_body"])
    print("final quat:", final["Root::quat"])
    print("mach/qbar_pa:", final["Root::mach"], final["Root::qbar_pa"])
    print("force_aero (N):", final["Root::force_aero"])
    print("moment_aero (N*m):", final["Root::moment_aero"])


if __name__ == "__main__":
    main()
