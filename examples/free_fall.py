"""Free-fall simulation example.

The quadcopter starts at the origin with zero velocity and zero motor
commands.  Under gravity it free-falls along the NED z-axis.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from fly_ruler_core import Compiler, CompilerSpec
from fly_ruler_std.backends import CasADiBackend
from fly_ruler_std.codegen import codegen
from fly_ruler_std.integrator import RK4Integrator
from fly_ruler_std.runtime.record import Recorder

from fr_quad.blocks import QuadRotorConfig
from fr_quad.config import load_config
from fr_quad.system import build_initial_state, build_quad_system


def main() -> None:
    config = QuadRotorConfig()
    sys = build_quad_system(CasADiBackend, config)
    model = Compiler(CompilerSpec(integrator_cls=RK4Integrator, dt=0.01)).compile(sys)
    model = codegen(model)

    # Create a Recorder to save simulation data
    recorder = Recorder(model, output_dir="./results")

    # Load physical parameters from config.toml
    rb = sys.blocks["rigid_body"]
    gravity_force = sys.blocks["gravity_force"]
    config_path = Path(__file__).parent.parent / "config.toml"
    _rotor_cfg, rb_params = load_config(config_path)
    p0 = model.build_p(
        {
            rb.params["mass"].path: rb_params["mass"],
            rb.params["inertia"].path: rb_params["inertia"],
            rb.params["inertia_inv"].path: rb_params["inertia_inv"],
            rb.params["ref_lla"].path: rb_params["ref_lla"],
            gravity_force.params["mass"].path: rb_params["mass"],
        }
    )

    x0 = build_initial_state(model, sys, config)
    xd0 = model.build_xd()
    u0 = model.build_u({sys.motor_cmds.path: np.zeros(4)})

    x = x0
    xd = xd0
    print("Free-fall simulation (dt=0.01 s, 500 steps = 5 s)")
    print(
        f"{'t/s':>6}  {'x/m':>8}  {'y/m':>8}  {'z/m':>8}  {'vx/(m/s)':>10}\
  {'vy/(m/s)':>10}  {'vz/(m/s)':>10}"
    )
    for i in range(501):
        t = i * 0.01
        x, xd, y, _ = model.discrete_fn(t, x, xd, u0, p0)
        if i % 50 == 0:
            y_group = model.get_y(y)
            pos = y_group[sys.pos_ned.path]
            vel = y_group[sys.vel_ned.path]
            print(
                f"{t:6.2f}  {pos[0]:8.3f}  {pos[1]:8.3f}  {pos[2]:8.3f}  "
                f"{vel[0]:10.3f}  {vel[1]:10.3f}  {vel[2]:10.3f}"
            )
        recorder.record(
            step=i,
            time=t,
            x=x,
            y=y,
            u=u0,
        )

    recorder.save()

    print("\nExpected: NED z increases during free fall, vz becomes positive.")


if __name__ == "__main__":
    main()
