"""Hover simulation example (Signal-first API).

Uses TrimSolver (CasADi backend) to find a steady hover operating point,
then simulates small collective command offsets using the Numpy backend.

Requires: casadi (optional dependency for trim)
"""

from pathlib import Path

import fly_ruler_core as fr
import numpy as np
from fly_ruler_core.core.api.resource_namespace import _RESOURCE_REGISTRY
from fly_ruler_std.runtime.trim import TrimResult, TrimSolver, TrimSpec

from fr_quad.config import load_config
from fr_quad.system import QuadSystem


def _param_path_to_short(path: str) -> str:
    """Extract short name from path key, e.g. 'Root.rb::mass' -> 'mass'."""
    return path.split("::")[-1] if "::" in path else path


def _build_p_map(
    model: fr.CompiledModel, rb_params: dict[str, np.ndarray]
) -> dict[str, np.ndarray]:
    """Map rb_params short names to path-based p_keys using exact suffix match."""
    p_map: dict[str, np.ndarray] = {}
    for pk in model.p_keys:
        short = _param_path_to_short(pk)
        if short in rb_params:
            p_map[pk] = rb_params[short]
    for pk in model.p_keys:
        if pk not in p_map and "g0" in pk:
            p_map[pk] = np.array([9.80665])
    return p_map


def trim_model(model: fr.CompiledModel, rb_params: dict[str, np.ndarray]) -> TrimResult:
    """Find hover trim point using CasADi-based TrimSolver."""
    p_map = _build_p_map(model, rb_params)

    spec = TrimSpec(
        param_value=p_map,
        state_value={
            "quat": np.array([1.0, 0.0, 0.0, 0.0]),
            "vel_body": np.zeros(3),
            "omega_body": np.zeros(3),
        },
        state_derivative={"motor_rpms": np.zeros(4)},
        input_bounds={"motor_cmds": (np.full(4, -1.0), np.full(4, 1.0))},
        initial_guess={
            "pos_ned": np.zeros(3),
            "vel_body": np.zeros(3),
            "omega_body": np.zeros(3),
            "motor_cmds": np.zeros(4),
            "motor_rpms": np.full(4, 5271.21),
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


def _get_resource_map(ir: fr.PyIrBuilder) -> dict:
    return {
        p: _RESOURCE_REGISTRY[p] for p in ir.resource_paths if p in _RESOURCE_REGISTRY
    }


def main() -> None:
    config_path = Path(__file__).parent.parent / "config.toml"
    rotor_config, rb_params = load_config(config_path)

    # Step 1: Trim with CasADi backend (symbolic optimization)
    ir_casadi = QuadSystem(rotor_config, name="hover")
    fr.dump_system_to_file(ir_casadi, "quad_system.json")
    model_casadi = fr.Compiler(
        fr.CompilerSpec(backend="casadi", integrator="rk4", dt=0.01)
    ).compile(ir_casadi)

    trim_result = trim_model(model_casadi, rb_params)
    x_trim, u_trim = trim_result.x_opt, trim_result.u_opt

    rpm_trim = model_casadi.get_x(x_trim)
    rpm_key = [k for k in rpm_trim if "motor_rpms" in k][0]
    print("Hover trim:")
    print(f"  success: {trim_result.success}")
    print(f"  motor_cmds: {u_trim}")
    print(f"  motor_rpms: {rpm_trim[rpm_key].full().flatten()}")
    print(f"  max |x_dot|: {np.max(np.abs(trim_result.x_dot_opt)):.3e}")

    # Step 2: Simulate with Numpy backend (faster, no CasADi SO3 integrator issues)
    ir_numpy = QuadSystem(rotor_config, name="hover")
    model = fr.Compiler(
        fr.CompilerSpec(backend="numpy", integrator="rk4", dt=0.01)
    ).compile(ir_numpy)
    resources = _get_resource_map(ir_numpy)

    p_map = _build_p_map(model, rb_params)
    p0 = model.p.build(p_map)
    xd0 = model.xd.build()

    for _batch_idx, delta in enumerate([-0.05, 0.0, 0.05]):
        u_cmd = np.clip(u_trim + delta, -1.0, 1.0)
        u = model.u.build({"motor_cmds": u_cmd})
        x = x_trim.copy()
        print(f"\nCollective trim offset = {delta:+.2f}")
        print(f"{'t/s':>6}  {'z/m':>10}  {'vz/(m/s)':>12}  {'rpm_mean':>12}")
        for i in range(501):
            t = i * 0.01
            xs, ys, _effects = model.discrete_fn(
                t, x, xd0, u, p0, 1, resource_data=resources
            )
            x = xs[0]
            y = model.get_y(ys[0])
            if i % 50 == 0:
                pos = y["Root::pos_ned"]
                vel_ned = y["Root::vel_ned"]
                rpm = y["Root::rpm"]
                print(
                    f"{t:6.2f}  {pos[2]:10.3f}  {vel_ned[2]:12.3f}  {rpm.mean():12.1f}"
                )

    print("\nNote: NED z is positive downward. Negative z means above ground.")


if __name__ == "__main__":
    main()
