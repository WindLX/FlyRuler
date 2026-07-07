"""Partial hover trim and linearize fr_quad with std runtime APIs.

The example fixes a nominal hover rigid-body condition and command, then uses
``TrimSolver`` to settle the motor internal state so ``motor_rpms_dot = 0``.
That keeps the script deterministic while still demonstrating complete-path
trim and linearization workflows.
"""

from __future__ import annotations

from typing import Any

import fly_ruler_core as fr
import numpy as np
from _common import compile_model, load_example_config
from fly_ruler_std.runtime import (
    LinearizationSolver,
    LinearizationSpec,
    TrimSolver,
    TrimSpec,
)
from fly_ruler_std.runtime.trim import TrimResult


def _array(value: Any) -> np.ndarray:
    if hasattr(value, "full"):
        return np.asarray(value.full(), dtype=float).reshape(-1)
    return np.asarray(value, dtype=float).reshape(-1)


def _param_values(model: fr.CompiledModel[Any]) -> dict[str, float | np.ndarray]:
    return {
        path: _array(value)
        for path, value in model.p.read(model.p.default(), by="path").items()
    }


def trim_hover(model: fr.CompiledModel[Any]) -> TrimResult:
    """Find a partial hover trim point using full-path std constraints."""
    params = model.p.read(model.p.default(), by="path")
    mass = float(_array(params["Root.rb::mass"])[0])
    g0 = float(_array(params["Root.gravity::g0"])[0])
    hover_thrust = mass * g0 / 4.0

    cfg = load_example_config()
    hover_rpm = float(
        np.interp(
            hover_thrust,
            cfg.rpm_to_thrust_values,
            cfg.rpm_to_thrust_breakpoints,
        )
    )
    hover_pwm = float(
        np.interp(
            hover_rpm,
            cfg.pwm_to_rpm_values,
            cfg.pwm_to_rpm_breakpoints,
        )
    )
    hover_cmd = (hover_pwm - cfg.pwm_min) / (cfg.pwm_max - cfg.pwm_min) * 2.0 - 1.0

    spec = TrimSpec(
        param_value=_param_values(model),
        state_value={
            "Root.rb::pos_ned": np.zeros(3),
            "Root.rb::vel_body": np.zeros(3),
            "Root.rb::quat": np.array([1.0, 0.0, 0.0, 0.0]),
            "Root.rb::omega_body": np.zeros(3),
        },
        input_value={
            "Root::motor_cmds": np.full(4, hover_cmd),
        },
        state_derivative={
            "Root.rotor::motor_rpms": np.zeros(4),
        },
        initial_guess={
            "Root.rb::pos_ned": np.zeros(3),
            "Root.rb::vel_body": np.zeros(3),
            "Root.rb::quat": np.array([1.0, 0.0, 0.0, 0.0]),
            "Root.rb::omega_body": np.zeros(3),
            "Root.rotor::motor_rpms": np.full(4, hover_rpm),
            "Root::motor_cmds": np.full(4, hover_cmd),
        },
        objective_weights={"u": 1e-8, "x_dot": 1e-4},
        solver_opts={
            "ipopt.max_iter": 1000,
            "ipopt.tol": 1e-7,
            "ipopt.constr_viol_tol": 1e-7,
        },
    )
    result = TrimSolver(model, spec).solve(verbose=False)
    if not result.success:
        status = result.stats.get("return_status")
        raise RuntimeError(f"partial hover trim failed: {status}")
    return result


def main() -> None:
    cfg = load_example_config()
    model = compile_model(cfg, fr.backends.casadi)

    trim = trim_hover(model)
    x_by_path = model.x.read(trim.x_opt, by="path")
    u_by_path = model.u.read(trim.u_opt, by="path")
    rpm = _array(x_by_path["Root.rotor::motor_rpms"])

    xdot_by_path = model.xdot.read(trim.x_dot_opt, by="path")
    motor_xdot = _array(xdot_by_path["Root.rotor::motor_rpms"])

    print("Partial hover trim:")
    print(f"  motor_cmds: {_array(u_by_path['Root::motor_cmds'])}")
    print(f"  motor_rpms: {rpm}")
    print(f"  max |motor_rpms_dot|: {float(np.max(np.abs(motor_xdot))):.3e}")

    linear = LinearizationSolver(
        model,
        LinearizationSpec(
            x_op={key: _array(value).tolist() for key, value in x_by_path.items()},
            u_op={key: _array(value).tolist() for key, value in u_by_path.items()},
            x_keys=[
                "Root.rb::vel_body",
                "Root.rb::omega_body",
                "Root.rotor::motor_rpms",
            ],
            u_keys=["Root::motor_cmds"],
            y_keys=["Root::vel_body", "Root::omega_body", "Root::rpm"],
        ),
    ).solve()
    print(f"A shape: {linear.A.shape}, B shape: {linear.B.shape}")
    print(f"C shape: {linear.C.shape}, D shape: {linear.D.shape}")


if __name__ == "__main__":
    main()
