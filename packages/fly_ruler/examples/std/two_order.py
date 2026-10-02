"""二阶系统仿真示例 (Signal-first API)."""

import fly_ruler_core as fr
import numpy as np
from fly_ruler_std.blocks.continous import StateSpace
from fly_ruler_std.runtime.record import Recorder


def main():
    omega = 2.0
    zeta = 0.3
    A_np = np.array([[0.0, 1.0], [-(omega**2), -2 * zeta * omega]])
    B_np = np.array([[0.0], [1.0]])
    C_np = np.array([[1.0, 0.0]])
    D_np = np.array([[0.0]])

    @fr.system
    def Sys():
        u = fr.input("control_input", (1,))
        ss = StateSpace("plant", StateSpace.Config(xdim=2, udim=1, ydim=1))
        u >> ss.u
        fr.export(position=ss.y)

    compiler = fr.Compiler(fr.CompilerSpec(integrator="rk4", dt=0.01))
    model = compiler.compile(Sys.build("Sys"))

    p = model.p.build({"A": A_np, "B": B_np, "C": C_np, "D": D_np})
    x = model.x.build({"x": np.array([1.0, 0.0])})
    xd = model.xd.build()

    T = 5.0
    steps = int(T / 0.01)
    recorder = Recorder(model, output_dir="./results")

    for i in range(steps):
        t = i * 0.01
        u_val = 1.0 if t > 1.0 else 0.0
        u = model.u.build({"control_input": u_val})
        x, xd, y, effects = model.discrete_fn(t, x, xd, u, p)
        x = x
        y = y
        recorder.record(
            step=i,
            time=t,
            x=x,
            y=y,
            u=u,
            batch_idx=0,
        )

    recorder.save()


if __name__ == "__main__":
    main()
