"""Plot 示例数据生成 (Signal-first API)."""

import fly_ruler_core as fr
import numpy as np

from fly_ruler_std.backends import NumpyBackend
from fly_ruler_std.blocks.continous import StateSpace
from fly_ruler_std.integrator import EulerIntegrator
from fly_ruler_std.runtime.record import Recorder


def generate_sample_data():
    print("=" * 60)
    print("生成 FlyRuler Plot 示例数据")
    print("=" * 60)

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

    sys_ir = Sys(backend=NumpyBackend, name="Demo System")
    model = fr.Compiler(
        fr.CompilerSpec(integrator_cls=EulerIntegrator, dt=0.01)
    ).compile(sys_ir)

    batch_size = 3
    steps = 500
    dt = 0.01

    x_batch = np.zeros((batch_size, steps, 2))
    y_batch = np.zeros((batch_size, steps, 1))
    u_batch = np.zeros((batch_size, steps, 1))
    times = np.arange(steps) * dt

    p_paths = {
        k: v for k, v in zip(model.p_keys, [A_np, B_np, C_np, D_np], strict=True)
    }

    for batch_idx in range(batch_size):
        print(f"运行 Batch {batch_idx}...")
        x0 = np.array([1.0 + batch_idx * 0.5, 0.0])
        x = model.build_x({"x": x0})
        xd = model.build_xd()
        p = model.build_p(p_paths)

        for step_idx in range(steps):
            t = step_idx * dt
            u_value = 1.0 + batch_idx * 0.5 if t > 1.0 else 0.0
            u = model.build_u({"control_input": model.backend.scalar(u_value)})
            x_batch[batch_idx, step_idx] = model.backend.asarray(x)
            u_batch[batch_idx, step_idx] = model.backend.asarray(u)
            x_next, xd_next, y, mon = model.discrete_fn(
                model.backend.scalar(t), x, xd, u, p
            )
            y_batch[batch_idx, step_idx] = model.backend.asarray(y)
            x, xd = x_next, xd_next

    print("保存数据到 ./results_plot_demo_data ...")
    recorder = Recorder(model, output_dir="./results_plot_demo_data")
    recorder.record_batch(times=times, x=x_batch, y=y_batch, u=u_batch)
    recorder.save()


if __name__ == "__main__":
    generate_sample_data()
