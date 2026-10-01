"""Find a partial hover trim and linearize fr_quad with full paths."""

from pathlib import Path
from typing import cast

import fly_ruler_core as fr
import numpy as np
from fly_ruler_std.runtime import (
    LinearizationSolver,
    LinearizationSpec,
    TrimSolver,
    TrimSpec,
)

from fr_quad import QuadSystem, load_config


def main() -> None:
    cfg = load_config(Path(__file__).resolve().parent.parent / "config.toml")
    model = fr.Compiler(
        fr.CompilerSpec(backend=fr.backends.casadi, integrator="rk4", dt=0.01)
    ).compile(cast(fr.PyIrBuilder, QuadSystem(cfg, name="Root")))
    params: dict[str, float | np.ndarray] = {
        path: np.asarray(value, dtype=float).reshape(-1)
        for path, value in model.p.read(model.p.default(), by="path").items()
    }
    flight_position = np.array(
        [
            0.0,
            0.0,
            cfg.ground.ground_down
            - max(contact.point_body[2] for contact in cfg.ground.contacts)
            - 1.0,
        ]
    )
    g0 = float(np.asarray(params["Root.gravity::g0"]).reshape(-1)[0])
    hover_thrust = cfg.mass * g0 / 4.0
    hover_rpm = float(
        np.interp(
            hover_thrust,
            cfg.rpm_to_thrust_values,
            cfg.rpm_to_thrust_breakpoints,
        )
    )
    hover_pwm = float(
        np.interp(hover_rpm, cfg.pwm_to_rpm_values, cfg.pwm_to_rpm_breakpoints)
    )
    hover_command = (hover_pwm - cfg.pwm_min) / (cfg.pwm_max - cfg.pwm_min) * 2.0 - 1.0
    state: dict[str, float | np.ndarray | None] = {
        "Root.rb::pos_ned": flight_position,
        "Root.rb::vel_body": np.zeros(3),
        "Root.rb::quat": np.array([1.0, 0.0, 0.0, 0.0]),
        "Root.rb::omega_body": np.zeros(3),
    }
    inputs: dict[str, float | np.ndarray | None] = {
        "Root::motor_cmds": np.full(4, hover_command),
        "Root::wind_ned": np.zeros(3),
        "Root::sensor_noise": np.zeros(19),
    }
    trim = TrimSolver(
        model,
        TrimSpec(
            param_value=params,
            state_value=state,
            input_value=inputs,
            state_derivative={"Root.rotor::motor_rpms": np.zeros(4)},
            initial_guess={
                "Root.rb::pos_ned": flight_position,
                "Root.rb::vel_body": np.zeros(3),
                "Root.rb::quat": np.array([1.0, 0.0, 0.0, 0.0]),
                "Root.rb::omega_body": np.zeros(3),
                "Root.rotor::motor_rpms": np.full(4, hover_rpm),
                "Root::motor_cmds": np.full(4, hover_command),
                "Root::wind_ned": np.zeros(3),
                "Root::sensor_noise": np.zeros(19),
            },
            objective_weights={"u": 1e-8, "x_dot": 1e-4},
            solver_opts={
                "ipopt.max_iter": 1000,
                "ipopt.tol": 1e-7,
                "ipopt.constr_viol_tol": 1e-7,
            },
        ),
    ).solve(verbose=False)
    if not trim.success:
        raise RuntimeError(f"partial hover trim failed: {trim.stats}")

    x_by_path = model.x.read(trim.x_opt, by="path")
    u_by_path = model.u.read(trim.u_opt, by="path")
    motor_xdot = model.xdot.read(trim.x_dot_opt, by="path")["Root.rotor::motor_rpms"]
    print("motor_cmds:", np.asarray(u_by_path["Root::motor_cmds"]).reshape(-1))
    print("motor_rpms:", np.asarray(x_by_path["Root.rotor::motor_rpms"]).reshape(-1))
    print("max |motor_rpms_dot|:", float(np.max(np.abs(motor_xdot))))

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
                "Root.rb::vel_body",
                "Root.rb::omega_body",
                "Root.rotor::motor_rpms",
            ],
            u_keys=["Root::motor_cmds"],
            y_keys=["Root::vel_body", "Root::omega_body", "Root::rpm"],
        ),
    ).solve()
    print(f"A={linear.A.shape}, B={linear.B.shape}")
    print(f"C={linear.C.shape}, D={linear.D.shape}")


if __name__ == "__main__":
    main()
