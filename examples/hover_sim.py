"""Step-response simulation example.

Applies a constant collective throttle and observes the quadcopter's
altitude and motor-RPM response over 5 s.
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

    rb = sys.blocks["rigid_body"]
    config_path = Path(__file__).parent.parent / "config.toml"
    _rotor_cfg, rb_params = load_config(config_path)
    p0 = model.build_p(
        {
            rb.params["mass"].path: rb_params["mass"],
            rb.params["inertia"].path: rb_params["inertia"],
            rb.params["inertia_inv"].path: rb_params["inertia_inv"],
            rb.params["ref_lla"].path: rb_params["ref_lla"],
        }
    )

    x0 = build_initial_state(model, sys, config)
    xd0 = model.build_xd()

    # Try a few throttle levels
    for cmd in [0.0, 0.5, 1.0]:
        u = model.build_u({sys.motor_cmds.path: np.full(4, cmd)})
        x = x0
        xd = xd0
        print(f"\nCollective throttle = {cmd:.2f}")
        print(f"{'t/s':>6}  {'z/m':>10}  {'vz/(m/s)':>12}  {'rpm_mean':>12}")
        for i in range(501):
            t = i * 0.01
            x, xd, y, _ = model.discrete_fn(t, x, xd, u, p0)
            if i % 50 == 0:
                y_group = model.get_y(y)
                pos = y_group[sys.pos_ned.path]
                vel = y_group[sys.vel_ned.path]
                rpm = y_group[sys.rpm.path]
                print(f"{t:6.2f}  {pos[2]:10.3f}  {vel[2]:12.3f}  {rpm.mean():12.1f}")
            recorder.record(
                step=i,
                time=t,
                x=x,
                y=y,
                u=u,
            )

    print("\nNote: NED z is positive downward.  Negative z means above ground.")


if __name__ == "__main__":
    main()
