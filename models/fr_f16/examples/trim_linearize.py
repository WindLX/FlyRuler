"""Trim and linearize F-16 with the standard FlyRuler runtime APIs.

The std TrimSolver and LinearizationSolver require a CasADi-compiled model.  For
this SI/quaternion F-16 example we keep the flight condition fixed and use the
trim solve to make the actuator and LEF internal states consistent.  That mirrors
the practical workflow for linearizing around a known operating point without
over-constraining the full 6DOF dynamics.
"""

from __future__ import annotations

import fly_ruler_core as fr
import numpy as np
from fly_ruler_core import PyIrBuilder
from fly_ruler_std.runtime import (
    LinearizationSolver,
    LinearizationSpec,
    TrimSolver,
    TrimSpec,
)

from fr_f16 import F16Config, F16System, build_initial_state, build_input


def main() -> None:
    cfg = F16Config.default()
    builder = F16System(cfg, name="Root")
    if not isinstance(builder, PyIrBuilder):
        raise TypeError("expected top-level F-16 builder")

    model = fr.Compiler(
        fr.CompilerSpec(backend=fr.backends.casadi, integrator="rk4", dt=0.01)
    ).compile(builder)

    x0 = build_initial_state(model, cfg)
    u0 = build_input(model, cfg.initial.control)
    p0 = model.p.default()
    x_guess = model.x.read(x0, by="path")
    u_guess = model.u.read(u0, by="path")
    p_guess = model.p.read(p0, by="path")

    trim = TrimSolver(
        model,
        TrimSpec(
            param_value={
                path: np.asarray(value, dtype=float).reshape(-1)
                for path, value in p_guess.items()
            },
            state_value={
                "Root.eom::pos_ned": np.asarray(cfg.initial.pos_ned),
                "Root.eom::vel_body": np.asarray(cfg.initial.vel_body),
                "Root.eom::quat": np.asarray(cfg.initial.quat),
                "Root.eom::omega_body": np.zeros(3),
                "Root.wind.dryden::u_gw": np.zeros(1),
                "Root.wind.dryden::v_gw": np.zeros(2),
                "Root.wind.dryden::w_gw": np.zeros(2),
                "Root.wind.dryden::p_gw": np.zeros(1),
                "Root.wind.dryden::q_gw": np.zeros(1),
                "Root.wind.dryden::r_gw": np.zeros(1),
            },
            input_value={
                "Root::u": np.asarray(cfg.initial.control),
                "Root::d": np.zeros(4),
                "Root::n": np.zeros(23),
            },
            state_derivative={
                "Root.actuator::position": np.zeros(4),
                "Root.lef::lef": np.zeros(1),
                "Root.lef::feedback_state": np.zeros(1),
            },
            initial_guess={
                **{
                    path: np.asarray(value, dtype=float).reshape(-1).tolist()
                    for path, value in x_guess.items()
                },
                **{
                    path: np.asarray(value, dtype=float).reshape(-1).tolist()
                    for path, value in u_guess.items()
                },
            },
            objective_weights={"u": 1e-8, "x_dot": 1e-2},
        ),
    ).solve(verbose=False)
    if not trim.success:
        raise RuntimeError(f"trim failed: {trim.stats}")
    xdot_by_path = model.xdot.read(trim.x_dot_opt, by="path")
    constrained_error = max(
        float(np.max(np.abs(np.asarray(xdot_by_path[key], dtype=float))))
        for key in [
            "Root.actuator::position",
            "Root.lef::lef",
            "Root.lef::feedback_state",
        ]
    )
    print(f"trim constrained max |xdot|: {constrained_error:.3e}")

    x_by_path = model.x.read(trim.x_opt, by="path")
    u_by_path = model.u.read(trim.u_opt, by="path")
    linear = LinearizationSolver(
        model,
        LinearizationSpec(
            x_op={
                path: np.asarray(value, dtype=float).reshape(-1).tolist()
                for path, value in x_by_path.items()
            },
            u_op={
                path: np.asarray(value, dtype=float).reshape(-1).tolist()
                for path, value in u_by_path.items()
            },
            x_keys=[
                "Root.eom::vel_body",
                "Root.eom::omega_body",
                "Root.actuator::position",
                "Root.lef::lef",
            ],
            u_keys=["Root::u"],
            y_keys=[
                "Root::force_aero",
                "Root::moment_aero",
                "Root::alpha",
                "Root::beta",
            ],
        ),
    ).solve()
    print(f"A shape: {linear.A.shape}, B shape: {linear.B.shape}")
    print(f"C shape: {linear.C.shape}, D shape: {linear.D.shape}")


if __name__ == "__main__":
    main()
