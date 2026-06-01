import numpy as np
from fly_ruler_core import Compiler, CompilerSpec, System

from fly_ruler_std.backends import NumpyBackend
from fly_ruler_std.blocks.continous import StateSpace
from fly_ruler_std.integrator import RK4Integrator
from fly_ruler_std.runtime.record import Recorder


def main():
    system = System(NumpyBackend, name="demo")

    ss = system.add_block(
        StateSpace,
        name="plant",
        config=StateSpace.Config(xdim=2, udim=1, ydim=1),
    )

    system.add_input("control_input", dim=ss.u.dim)
    system.connect(system.control_input, ss.u)
    system.add_output("position", dim=ss.y.dim)
    system.connect(ss.y, system.position)

    model = Compiler(CompilerSpec(integrator_cls=RK4Integrator, dt=0.01)).compile(
        system
    )

    omega = 2.0
    zeta = 0.3

    A = np.array([[0.0, 1.0], [-(omega**2), -2 * zeta * omega]])
    B = np.array([[0.0], [1.0]])
    C = np.array([[1.0, 0.0]])
    D = np.array([[0.0]])

    p = model.build_p(
        {
            ss.A.path: A,
            ss.B.path: B,
            ss.C.path: C,
            ss.D.path: D,
        }
    )

    x = model.build_x({ss.x.path: np.array([1.0, 0.0])})  # 初值
    xd = model.build_xd()  # 离散状态初值（本例无离散状态）

    discrete_fn = model.discrete_fn
    T = 5.0
    steps = int(T / 0.01)

    recorder = Recorder(model, output_dir="./results")

    for i in range(steps):
        t = model.backend.scalar(i * 0.01)
        u_val = 1.0 if t > 1.0 else 0.0  # 1s 时阶跃
        u = model.build_u({system.control_input.path: u_val})

        x, xd, y, mon = discrete_fn(t, x, xd, u, p)

        recorder.record(
            step=i,
            time=i * 0.01,
            x=model.backend.asarray(x),
            y=model.backend.asarray(y),
            u=model.backend.asarray(u),
            batch_idx=0,
        )

    recorder.save()


if __name__ == "__main__":
    main()
