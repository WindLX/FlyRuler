"""Hover simulation example.

Uses TrimSolver to find a steady initial condition, then simulates small
collective command offsets around the trimmed input.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from fly_ruler_core import CompiledModel, Compiler, CompilerSpec
from fly_ruler_std.backends import CasADiBackend
from fly_ruler_std.codegen import codegen
from fly_ruler_std.integrator import RK4Integrator
from fly_ruler_std.runtime.record import Recorder
from fly_ruler_std.runtime.trim import TrimResult, TrimSolver, TrimSpec

from fr_quad.config import load_config
from fr_quad.system import build_quad_system


def build_model() -> tuple[CompiledModel, dict[str, np.ndarray]]:
    config_path = Path(__file__).parent.parent / "config.toml"
    rotor_config, rb_params = load_config(config_path)
    sys = build_quad_system(CasADiBackend, rotor_config)
    model = Compiler(CompilerSpec(integrator_cls=RK4Integrator, dt=0.01)).compile(sys)
    return model, rb_params


def build_param_values(
    model: CompiledModel,
    rb_params: dict[str, np.ndarray],
) -> dict[str, np.ndarray]:
    return {
        "mass": rb_params["mass"],
        "inertia": rb_params["inertia"],
        "inertia_inv": rb_params["inertia_inv"],
        "ref_lla": rb_params["ref_lla"],
    }


def trim_model(
    model: CompiledModel,
    rb_params: dict[str, np.ndarray],
) -> TrimResult:
    sys = model.system
    rotor = sys.blocks["rotor"]
    rotor_cfg = rotor.config
    param_values = build_param_values(model, rb_params)

    spec = TrimSpec(
        param_value=param_values,
        state_value={
            "quat": np.array([1.0, 0.0, 0.0, 0.0]),
            "vel_body": np.zeros(3),
            "omega_body": np.zeros(3),
        },
        state_derivative={
            "motor_rpms": np.zeros(4),
        },
        input_bounds={
            "motor_cmds": (
                np.full(4, rotor_cfg.cmd_min),
                np.full(4, rotor_cfg.cmd_max),
            )
        },
        initial_guess={
            "pos_ned": np.zeros(3),
            "vel_body": np.zeros(3),
            "omega_body": np.zeros(3),
            "motor_cmds": np.zeros(4),
            "motor_rpms": np.full(4, rotor_cfg.initial_rpm),
        },
        objective_weights={"u": 1e-4, "x_dot": 1.0},
        solver_opts={
            "ipopt.max_iter": 1000,
            "ipopt.tol": 1e-7,
            "ipopt.constr_viol_tol": 1e-7,
        },
    )
    solver = TrimSolver(model, spec)
    result = solver.solve(verbose=False)
    if not result.success:
        raise RuntimeError(f"Hover trim failed: {result.stats.get('return_status')}")
    return result


def main() -> None:
    model, rb_params = build_model()
    param_values = build_param_values(model, rb_params)
    trim_result = trim_model(model, rb_params)

    native_model = codegen(model)

    # Create a Recorder to save simulation data
    recorder = Recorder(native_model, output_dir="./results")

    p0 = native_model.p.build(param_values)
    x_trim = trim_result.x_opt
    u_trim = trim_result.u_opt
    xd0 = native_model.xd.build()

    x_group = native_model.x.read(x_trim)
    rpm_trim = x_group["motor_rpms"]
    print("Hover trim:")
    print(f"  success: {trim_result.success}")
    print(f"  motor_cmds: {u_trim}")
    print(f"  motor_rpms: {rpm_trim}")
    print(f"  max |x_dot|: {np.max(np.abs(trim_result.x_dot_opt)):.3e}")

    # Try small command offsets around the trimmed input.
    for batch_idx, delta in enumerate([-0.05, 0.0, 0.05]):
        u_cmd = np.clip(u_trim + delta, -1.0, 1.0)
        u = native_model.u.build({"motor_cmds": u_cmd})
        x = x_trim.copy()
        xd = xd0
        print(f"\nCollective trim offset = {delta:+.2f}")
        print(f"{'t/s':>6}  {'z/m':>10}  {'vz/(m/s)':>12}  {'rpm_mean':>12}")
        for i in range(501):
            t = i * 0.01
            x, xd, y, monitor = native_model.discrete_fn(t, x, xd, u, p0)
            if i % 50 == 0:
                y_group = native_model.y.read(y)
                pos = y_group["pos_ned"]
                vel = y_group["vel_ned"]
                rpm = y_group["rpm"]
                print(f"{t:6.2f}  {pos[2]:10.3f}  {vel[2]:12.3f}  {rpm.mean():12.1f}")
            recorder.record(
                step=i,
                time=t,
                x=x,
                xd=xd,
                y=y,
                u=u,
                p=p0,
                monitor=monitor,
                batch_idx=batch_idx,
            )

    recorder.save()

    print("\nNote: NED z is positive downward. Negative z means above ground.")


if __name__ == "__main__":
    main()
