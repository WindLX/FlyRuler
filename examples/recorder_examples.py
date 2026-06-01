"""Recorder API 示例 (Signal-first API)."""

import fly_ruler_core as fr
import numpy as np

from fly_ruler_std.backends import NumpyBackend
from fly_ruler_std.blocks.continous import StateSpace
from fly_ruler_std.integrator import EulerIntegrator
from fly_ruler_std.runtime.record import Recorder

A_np = np.array([[0.0, 1.0], [-2.0, -3.0]])
B_np = np.array([[0.0], [1.0]])
C_np = np.array([[1.0, 0.0]])
D_np = np.array([[0.0]])


def example_step_by_step():
    print("=== 示例1: 逐步记录 ===")

    @fr.system
    def Sys():
        u = fr.input("input_u", (1,))
        ss = StateSpace(StateSpace.Config(xdim=2, udim=1, ydim=1), key="ss")
        fr.connect(u, ss.u)
        return fr.outputs(output_y=ss.y)

    sys_ir = Sys(backend=NumpyBackend, name="SS System")
    model = fr.Compiler(
        fr.CompilerSpec(integrator_cls=EulerIntegrator, dt=0.1)
    ).compile(sys_ir)

    p_paths = {
        k: v for k, v in zip(model.p_keys, [A_np, B_np, C_np, D_np], strict=True)
    }
    p = model.build_p(p_paths)
    x = model.build_x({"x": model.backend.ones((2,))})
    xd = model.build_xd()
    u = model.build_u({"input_u": model.backend.scalar(1.0)})

    recorder = Recorder(model, output_dir="./results_step")
    discrete_fn = model.discrete_fn

    for i in range(100):
        t = i * 0.1
        x_next, xd_next, y, mon = discrete_fn(model.backend.scalar(t), x, xd, u, p)
        recorder.record(step=i, time=t, x=x, y=y, u=u)
        x, xd = x_next, xd_next

    recorder.save()


def example_batch_recording():
    print("=== 示例2: 批量记录 ===")

    @fr.system
    def Sys():
        u = fr.input("input_u", (1,))
        ss = StateSpace(StateSpace.Config(xdim=2, udim=1, ydim=1), key="ss")
        fr.connect(u, ss.u)
        return fr.outputs(output_y=ss.y)

    sys_ir = Sys(backend=NumpyBackend, name="SS System")
    model = fr.Compiler(
        fr.CompilerSpec(integrator_cls=EulerIntegrator, dt=0.1)
    ).compile(sys_ir)

    batch_size = 3
    steps = 100
    dt = 0.1

    x_batch = np.zeros((batch_size, steps, 2))
    y_batch = np.zeros((batch_size, steps, 1))
    u_batch = np.zeros((batch_size, steps, 1))
    times = np.arange(steps) * dt

    p_paths = {
        k: v for k, v in zip(model.p_keys, [A_np, B_np, C_np, D_np], strict=True)
    }

    for batch_idx in range(batch_size):
        x0 = np.array([1.0 + batch_idx, 0.0])
        x = model.build_x({"x": x0})
        xd = model.build_xd()
        p = model.build_p(p_paths)
        u = model.build_u({"input_u": model.backend.scalar(1.0)})

        for step_idx in range(steps):
            t = model.backend.scalar(step_idx * dt)
            x_batch[batch_idx, step_idx] = model.backend.asarray(x)
            u_batch[batch_idx, step_idx] = model.backend.asarray(u)
            x_next, xd_next, y, mon = model.discrete_fn(t, x, xd, u, p)
            y_batch[batch_idx, step_idx] = model.backend.asarray(y)
            x, xd = x_next, xd_next

    recorder = Recorder(model, output_dir="./results_batch")
    recorder.record_batch(times=times, x=x_batch, y=y_batch, u=u_batch)
    recorder.save()


if __name__ == "__main__":
    example_step_by_step()
    example_batch_recording()
    print("所有示例完成！")
