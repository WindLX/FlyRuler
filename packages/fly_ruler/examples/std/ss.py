"""StateSpace 仿真示例 (Signal-first API)."""

import fly_ruler_core as fr
import numpy as np
from fly_ruler_std.blocks.continous import StateSpace


def main():
    A = np.array([[0.0, 1.0], [-2.0, -3.0]])
    B = np.array([[0.0], [1.0]])
    C = np.array([[1.0, 0.0]])
    D = np.array([[0.0]])

    @fr.system
    def Sys():
        u = fr.input("input_u", (1,))
        ss = StateSpace("ss", StateSpace.Config(xdim=2, udim=1, ydim=1))
        u >> ss.u
        fr.export(output_y=ss.y)

    compiler = fr.Compiler(fr.CompilerSpec(integrator="euler", dt=0.1))
    model = compiler.compile(Sys.build("Sys"))

    p = model.p.build(
        {"Root.ss::A": A, "Root.ss::B": B, "Root.ss::C": C, "Root.ss::D": D}
    )
    x = model.x.build()
    xd = model.xd.build()
    u = model.u.build({"input_u": np.array([1.0])})

    T = 10.0
    steps = int(T / 0.1)
    for i in range(steps):
        t = i * 0.1
        # discrete_fn returns (x_next, xd_next, y, effects) for one step
        x, xd, y, effects = model.discrete_fn(t, x, xd, u, p)
        x = x
        x_map = model.x.read(x)
        y_map = model.y.read(y)
        print(
            f"Time: {i * 0.1:.1f} s, State: {x_map['x']}, Output: {y_map['output_y']}"
        )


if __name__ == "__main__":
    main()
