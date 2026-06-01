import numpy as np
from fly_ruler_core import Compiler, CompilerSpec, System

from fly_ruler_std.backends import NumpyBackend
from fly_ruler_std.blocks.continous import StateSpace
from fly_ruler_std.integrator import EulerIntegrator


def main():
    system = System(NumpyBackend, name="Ba Ba")
    ss = system.add_block(
        StateSpace,
        name="ss",
        config=StateSpace.Config(xdim=2, udim=1, ydim=1),
    )
    system.add_input("input_u", dim=ss.u.dim)
    system.connect(system.input_u, ss.u)
    system.add_output("output_y", dim=ss.y.dim)
    system.connect(ss.y, system.output_y)

    print(ss.doc)

    # 设置状态空间模型参数
    A = np.array([[0.0, 1.0], [-2.0, -3.0]])
    B = np.array([[0.0], [1.0]])
    C = np.array([[1.0, 0.0]])
    D = np.array([[0.0]])

    model = Compiler(CompilerSpec(integrator_cls=EulerIntegrator, dt=0.1)).compile(
        system=system
    )

    p = model.build_p({ss.A.path: A, ss.B.path: B, ss.C.path: C, ss.D.path: D})
    x = model.build_x({ss.x.path: model.backend.ones((ss.config.xdim,))})
    xd = model.build_xd()
    u = model.build_u({system.input_u.path: model.backend.scalar(1.0)})

    discrete_fn = model.discrete_fn

    T = 10.0
    steps = int(T / 0.1)
    for i in range(steps):
        t = model.backend.scalar(i * 0.1)
        x, xd, y, mon = discrete_fn(t, x, xd, u, p)
        x_map = model.get_x(x)
        y_map = model.get_y(y)
        print(
            f"Time: {i * 0.1:.1f} s, State: {x_map[ss.x.path]}, "
            f"Output: {y_map[system.output_y.path]}"
        )


if __name__ == "__main__":
    main()
