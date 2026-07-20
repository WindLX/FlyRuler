"""Simulate an unpowered quad falling onto the ground model."""

from pathlib import Path
from typing import cast

import fly_ruler_core as fr
import numpy as np

from fr_quad.config import load_config
from fr_quad.system import QuadSystem, build_initial_state


def main() -> None:
    config_path = Path(__file__).parent.parent / "config.toml"
    rotor_cfg = load_config(config_path)
    rotor_cfg = rotor_cfg.model_copy(update={"initial_rpm": 0.0})

    ir = cast(fr.PyIrBuilder, QuadSystem(rotor_cfg, name="Root"))
    model = fr.Compiler(
        fr.CompilerSpec(backend=fr.backends.numpy, integrator="rk4", dt=0.01)
    ).compile(ir)

    p0 = model.p.default()
    x0 = build_initial_state(model, rotor_cfg, altitude_agl_m=10.0)
    xd0 = model.xd.build()
    u0 = model.u.build(
        {
            "Root::motor_cmds": np.full(4, -1.0),
            "Root::wind_ned": np.zeros(3),
            "Root::sensor_noise": np.zeros(19),
        }
    )

    x, xd = x0, xd0
    print("Free-fall simulation (dt=0.01 s, 500 steps = 5 s)")
    print(
        f"{'t/s':>6}  {'x/m':>8}  {'y/m':>8}  {'z/m':>8}  "
        f"{'vx/(m/s)':>10}  {'vy/(m/s)':>10}  {'vz/(m/s)':>10}"
    )

    for i in range(501):
        t = i * 0.01
        x, xd, y, _ = model.discrete_fn(t, x, xd, u0, p0)
        y_map = model.y.read(y, by="path")
        if i % 50 == 0:
            pos, vel = y_map["Root::pos_ned"], y_map["Root::vel_ned"]
            print(
                f"{t:6.2f}  {pos[0]:8.3f}  {pos[1]:8.3f}  {pos[2]:8.3f}  "
                f"{vel[0]:10.3f}  {vel[1]:10.3f}  {vel[2]:10.3f}"
            )

    print("\nExpected: the vehicle falls, contacts the ground, and settles.")


if __name__ == "__main__":
    main()
