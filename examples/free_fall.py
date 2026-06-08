"""Free-fall simulation example (Signal-first API)."""

from pathlib import Path

import fly_ruler_core as fr
import numpy as np

from fr_quad.blocks import QuadRotorConfig
from fr_quad.config import load_config
from fr_quad.system import QuadSystem, build_initial_state


def _get_resource_map(ir: fr.PyIrBuilder) -> dict:
    from fly_ruler_core.core.api.resource_namespace import _RESOURCE_REGISTRY

    return {
        p: _RESOURCE_REGISTRY[p] for p in ir.resource_paths if p in _RESOURCE_REGISTRY
    }


def main() -> None:
    config = QuadRotorConfig()
    ir = QuadSystem(config, name="free_fall")
    model = fr.Compiler(
        fr.CompilerSpec(backend="numpy", integrator="rk4", dt=0.01)
    ).compile(ir)
    resources = _get_resource_map(ir)

    config_path = Path(__file__).parent.parent / "config.toml"
    _rotor_cfg, rb_params = load_config(config_path)
    # Map rb_params short names → path-based p_keys
    p0 = model.p.build(
        {
            "Root.rb::mass": rb_params["mass"],
            "Root.rb::inertia": rb_params["inertia"],
            "Root.rb::inertia_inv": rb_params["inertia_inv"],
            "Root.rb::ref_lla": rb_params["ref_lla"],
        }
    )

    x0 = build_initial_state(model, config)
    xd0 = model.xd.build()
    u0 = model.u.build({"motor_cmds": np.zeros(4)})

    x, xd = x0, xd0
    print("Free-fall simulation (dt=0.01 s, 500 steps = 5 s)")
    print(
        f"{'t/s':>6}  {'x/m':>8}  {'y/m':>8}  {'z/m':>8}  "
        f"{'vx/(m/s)':>10}  {'vy/(m/s)':>10}  {'vz/(m/s)':>10}"
    )

    for i in range(501):
        t = i * 0.01
        xs, ys, _effects = model.discrete_fn(
            t, x, xd, u0, p0, 1, resource_data=resources
        )
        x = xs[0]
        y = model.get_y(ys[0])
        if i % 50 == 0:
            pos, vel = y["Root::pos_ned"], y["Root::vel_ned"]
            print(
                f"{t:6.2f}  {pos[0]:8.3f}  {pos[1]:8.3f}  {pos[2]:8.3f}  "
                f"{vel[0]:10.3f}  {vel[1]:10.3f}  {vel[2]:10.3f}"
            )

    print("\nExpected: NED z increases during free fall, vz becomes positive.")


if __name__ == "__main__":
    main()
