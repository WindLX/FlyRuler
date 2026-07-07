"""Hover simulation example (Signal-first API).

Uses TrimSolver (CasADi backend) to find a steady hover operating point,
then simulates small collective command offsets using the Numpy backend.

Requires: casadi (optional dependency for trim)
"""

from pathlib import Path
from typing import cast

import fly_ruler_core as fr
import numpy as np
from fly_ruler_std.runtime.trim import TrimResult, TrimSolver, TrimSpec

from fr_quad.config import load_config
from fr_quad.system import QuadSystem


def _to_numpy_param(value: object) -> np.ndarray:
    """Convert backend parameter values to NumPy for TrimSpec validation."""
    if hasattr(value, "full"):
        arr = np.asarray(value.full(), dtype=float)
    else:
        arr = np.asarray(value, dtype=float)

    if arr.ndim == 2 and arr.shape[1] == 1:
        return arr.reshape(-1)
    return arr


def trim_model(model: fr.CompiledModel) -> TrimResult:
    """Find hover trim point using CasADi-based TrimSolver."""
    p_map: dict[str, float | np.ndarray] = {
        name: _to_numpy_param(value)
        for name, value in model.p.read(model.p.default(), by="path").items()
    }

    spec = TrimSpec(
        param_value=p_map,
        state_value={
            "Root.rb::quat": np.array([1.0, 0.0, 0.0, 0.0]),
            "Root.rb::vel_body": np.zeros(3),
            "Root.rb::omega_body": np.zeros(3),
        },
        state_derivative={"Root.rotor::motor_rpms": np.zeros(4)},
        input_bounds={"Root::motor_cmds": (np.full(4, -1.0), np.full(4, 1.0))},
        initial_guess={
            "Root.rb::pos_ned": np.zeros(3),
            "Root.rb::vel_body": np.zeros(3),
            "Root.rb::omega_body": np.zeros(3),
            "Root::motor_cmds": np.zeros(4),
            "Root.rotor::motor_rpms": np.full(4, 5271.21),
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
    config_path = Path(__file__).parent.parent / "config.toml"
    rotor_config = load_config(config_path)

    # Step 1: Trim with CasADi backend (symbolic optimization)
    ir_casadi = cast(fr.PyIrBuilder, QuadSystem(rotor_config, name="hover"))
    fr.dump_system_to_file(ir_casadi, "quad_system.json")
    model_casadi = fr.Compiler(
        fr.CompilerSpec(
            backend=fr.backends.casadi, integrator="rk4", dt=0.01, output_dir="./"
        )
    ).compile(ir_casadi)

    trim_result = trim_model(model_casadi)
    x_trim, u_trim = trim_result.x_opt, trim_result.u_opt

    rpm_trim = model_casadi.x.read(x_trim, by="path")
    rpm_key = [k for k in rpm_trim if "motor_rpms" in k][0]
    print("Hover trim:")
    print(f"  success: {trim_result.success}")
    print(f"  motor_cmds: {u_trim}")
    print(f"  motor_rpms: {rpm_trim[rpm_key].full().flatten()}")
    print(f"  max |x_dot|: {np.max(np.abs(trim_result.x_dot_opt)):.3e}")

    # Step 2: Simulate with Numpy backend (faster, no CasADi SO3 integrator issues)
    ir_numpy = cast(fr.PyIrBuilder, QuadSystem(rotor_config, name="hover"))
    model = fr.Compiler(
        fr.CompilerSpec(backend=fr.backends.numpy, integrator="rk4", dt=0.01)
    ).compile(ir_numpy)

    p0 = model.p.default()
    xd0 = model.xd.build()

    for _batch_idx, delta in enumerate([-0.05, 0.0, 0.05]):
        u_cmd = np.clip(u_trim + delta, -1.0, 1.0)
        u = model.u.build({"Root::motor_cmds": u_cmd})
        x = x_trim.copy()
        xd = xd0.copy()
        print(f"\nCollective trim offset = {delta:+.2f}")
        print(f"{'t/s':>6}  {'z/m':>10}  {'vz/(m/s)':>12}  {'rpm_mean':>12}")
        for i in range(501):
            t = i * 0.01
            x, xd, y, effects = model.discrete_fn(t, x, xd, u, p0)
            y_map = model.y.read(y, by="path")
            if i % 50 == 0:
                pos = y_map["Root::pos_ned"]
                vel_ned = y_map["Root::vel_ned"]
                rpm = y_map["Root::rpm"]
                print(
                    f"{t:6.2f}  {pos[2]:10.3f}  {vel_ned[2]:12.3f}  {rpm.mean():12.1f}"
                )

    print("\nNote: NED z is positive downward. Negative z means above ground.")


if __name__ == "__main__":
    main()
