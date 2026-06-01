"""StateSpace 仿真示例 (Signal-first API)."""

import fly_ruler_core as fr
import numpy as np

from fly_ruler_std.backends import NumpyBackend
from fly_ruler_std.blocks.continous import StateSpace
from fly_ruler_std.integrator import EulerIntegrator


def main():
    A = np.array([[0.0, 1.0], [-2.0, -3.0]])
    B = np.array([[0.0], [1.0]])
    C = np.array([[1.0, 0.0]])
    D = np.array([[0.0]])

    @fr.system
    def Sys():
        u = fr.input("input_u", (1,))
        ss = StateSpace(StateSpace.Config(xdim=2, udim=1, ydim=1), key="ss")
        fr.connect(u, ss.u)
        return fr.outputs(output_y=ss.y)

    sys_ir = Sys(backend=NumpyBackend, name="Ba Ba")
    model = fr.Compiler(
        fr.CompilerSpec(integrator_cls=EulerIntegrator, dt=0.1)
    ).compile(sys_ir)

    p = model.build_p(
        {"Root.ss::A": A, "Root.ss::B": B, "Root.ss::C": C, "Root.ss::D": D}
    )
    x = model.build_x({"x": model.backend.ones((2,))})
    xd = model.build_xd()
    u = model.build_u({"input_u": model.backend.scalar(1.0)})

    discrete_fn = model.discrete_fn
    T = 10.0
    steps = int(T / 0.1)
    for i in range(steps):
        t = model.backend.scalar(i * 0.1)
        x, xd, y, mon = discrete_fn(t, x, xd, u, p)
        x_map = model.get_x(x)
        y_map = model.get_y(y)
        print(
            f"Time: {i * 0.1:.1f} s, State: {x_map['x']}, Output: {y_map['output_y']}"
        )


if __name__ == "__main__":
    main()
