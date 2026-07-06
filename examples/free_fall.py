"""Free-fall simulation example (Signal-first API)."""

from pathlib import Path
from typing import cast

import fly_ruler_core as fr
import numpy as np

from fr_quad.config import load_config
from fr_quad.system import QuadSystem, build_initial_state


def main() -> None:
    # Load config
    config_path = Path(__file__).parent.parent / "config.toml"
    rotor_cfg = load_config(config_path)
    rotor_cfg = rotor_cfg.model_copy(update={"initial_rpm": 0.0})

    # Build quadcopter system
    ir = cast(fr.PyIrBuilder, QuadSystem(rotor_cfg, name="free_fall"))
    # Compile the system to a discrete-time model with RK4 integration
    model = fr.Compiler(
        fr.CompilerSpec(backend=fr.backends.numpy, integrator="rk4", dt=0.01)
    ).compile(ir)

    # Build initial parameters and state vectors
    p0 = model.p.default()
    x0 = build_initial_state(model, rotor_cfg)
    xd0 = model.xd.build()
    u0 = model.u.build({"Root::motor_cmds": np.full(4, -1.0)})

    x, xd = x0, xd0
    print("Free-fall simulation (dt=0.01 s, 500 steps = 5 s)")
    print(
        f"{'t/s':>6}  {'x/m':>8}  {'y/m':>8}  {'z/m':>8}  "
        f"{'vx/(m/s)':>10}  {'vy/(m/s)':>10}  {'vz/(m/s)':>10}"
    )

    for i in range(501):
        t = i * 0.01
        xs, ys, _effects = model.discrete_fn(t, x, xd, u0, p0, 1)
        x = xs[0]
        y = model.y.read(ys[0], by="path")
        if i % 50 == 0:
            pos, vel = y["Root::pos_ned"], y["Root::vel_ned"]
            print(
                f"{t:6.2f}  {pos[0]:8.3f}  {pos[1]:8.3f}  {pos[2]:8.3f}  "
                f"{vel[0]:10.3f}  {vel[1]:10.3f}  {vel[2]:10.3f}"
            )

    print("\nExpected: NED z and vz increase because down is positive.")


if __name__ == "__main__":
    main()
