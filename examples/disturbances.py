"""Evaluate F-16 response to simple control and attitude disturbances."""

from __future__ import annotations

from typing import Any

import fly_ruler_core as fr
import numpy as np
from fly_ruler_core import PyIrBuilder
from fly_ruler_std.libs.units import Force

from fr_f16 import F16Config, F16System, build_initial_state, build_input


def _evaluate(
    label: str, x: np.ndarray, u: np.ndarray, model: fr.CompiledModel
) -> None:
    _, _, y, _ = model.continuous_fn(0.0, x, model.xd.build(), u, model.p.default())
    output = model.y.read(y)
    print(f"{label}:")
    print(
        f"  alpha/beta deg: {output['alpha_deg'][0]: .4f}, {output['beta_deg'][0]: .4f}"
    )
    print(f"  mach/qbar_pa:   {output['mach'][0]: .4f}, {output['qbar_pa'][0]: .3f}")
    print(f"  force_aero N:   {output['force_aero']}")
    print(f"  moment_aero Nm: {output['moment_aero']}")


def main() -> None:
    cfg = F16Config.default()
    builder = F16System(cfg, name="Root")
    if not isinstance(builder, PyIrBuilder):
        raise TypeError("expected top-level F-16 builder")
    model = fr.Compiler(
        fr.CompilerSpec(backend=fr.backends.numpy, integrator="euler", dt=0.01)
    ).compile(builder)

    x_nominal = build_initial_state(model, cfg)
    u_nominal = build_input(model, cfg.initial.control)
    _evaluate("nominal", x_nominal, u_nominal, model)

    u_control = build_input(
        model,
        [
            Force.lbf_to_n(1200.0),
            np.deg2rad(2.0),
            np.deg2rad(-1.0),
            np.deg2rad(3.0),
        ],
    )
    paths = model.x.read(x_nominal, by="path")
    control_update: dict[Any, Any] = dict(paths)
    control_update["Root.actuator::position"] = np.array(
        [
            Force.lbf_to_n(1200.0),
            np.deg2rad(2.0),
            np.deg2rad(-1.0),
            np.deg2rad(3.0),
        ]
    )
    x_control = model.x.build(control_update)
    _evaluate("control perturbation", np.asarray(x_control), u_control, model)

    state_update: dict[Any, Any] = dict(paths)
    state_update["Root.eom::vel_body"] = np.array([150.0, 3.0, 8.0])
    x_attitude = model.x.build(state_update)
    _evaluate("velocity perturbation", np.asarray(x_attitude), u_nominal, model)


if __name__ == "__main__":
    main()
