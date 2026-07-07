"""Evaluate simple command disturbances around the quad hover operating point."""

from __future__ import annotations

import fly_ruler_core as fr
import numpy as np
from _common import compile_model, load_example_config, nominal_state


def main() -> None:
    cfg = load_example_config()
    model = compile_model(cfg, fr.backends.numpy)
    x = nominal_state(model, cfg)
    xd = model.xd.build()
    p = model.p.default()

    cases = {
        "hover command": np.zeros(4),
        "roll pulse": np.array([0.08, -0.08, -0.08, 0.08]),
        "pitch pulse": np.array([0.08, 0.08, -0.08, -0.08]),
        "collective up": np.full(4, 0.08),
    }

    print(f"{'case':>14}  {'max|xdot|':>12}  {'rpm mean':>10}  {'force-ish z':>12}")
    for name, command in cases.items():
        u = model.u.build({"Root::motor_cmds": command})
        xdot, _xd_next, y, _effects = model.continuous_fn(0.0, x, xd, u, p)
        output = model.y.read(y)
        vel_dot_norm = float(np.max(np.abs(np.asarray(xdot, dtype=float))))
        rpm_mean = float(np.mean(output["rpm"]))
        print(
            f"{name:>14}  {vel_dot_norm:12.3e}  "
            f"{rpm_mean:10.1f}  {command.mean():12.3f}"
        )


if __name__ == "__main__":
    main()
