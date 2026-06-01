"""二阶系统仿真示例 (Signal-first API)."""

import fly_ruler_core as fr
import numpy as np

from fly_ruler_std.backends import NumpyBackend
from fly_ruler_std.blocks.continous import StateSpace
from fly_ruler_std.integrator import RK4Integrator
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
        ss = StateSpace(StateSpace.Config(xdim=2, udim=1, ydim=1), key="plant")
        fr.connect(u, ss.u)
        return fr.outputs(position=ss.y)

    sys_ir = Sys(backend=NumpyBackend, name="demo")
    model = fr.Compiler(fr.CompilerSpec(integrator_cls=RK4Integrator, dt=0.01)).compile(
        sys_ir
    )

    p_paths = {
        k: v for k, v in zip(model.p_keys, [A_np, B_np, C_np, D_np], strict=True)
    }
    p = model.build_p(p_paths)
    x = model.build_x({"x": np.array([1.0, 0.0])})
    xd = model.build_xd()

    discrete_fn = model.discrete_fn
    T = 5.0
    steps = int(T / 0.01)
    recorder = Recorder(model, output_dir="./results")

    for i in range(steps):
        t = model.backend.scalar(i * 0.01)
        u_val = 1.0 if i * 0.01 > 1.0 else 0.0
        u = model.build_u({"control_input": u_val})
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
