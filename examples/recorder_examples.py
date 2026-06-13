"""Recorder API 示例 (Signal-first API)."""

import fly_ruler_core as fr
import numpy as np

from fly_ruler_std.blocks.continous import StateSpace
from fly_ruler_std.runtime import Recorder

A_np = np.array([[0.0, 1.0], [-2.0, -3.0]])
B_np = np.array([[0.0], [1.0]])
C_np = np.array([[1.0, 0.0]])
D_np = np.array([[0.0]])


def example_step_by_step():
    print("=== 示例1: 逐步记录 ===")

    @fr.system
    def Sys():
        u = fr.input("input_u", (1,))
        ss = StateSpace(StateSpace.Config(xdim=2, udim=1, ydim=1), name="ss")
        u >> ss.u
        fr.export(output_y=ss.y)

    compiler = fr.Compiler(fr.CompilerSpec(integrator="euler", dt=0.1))
    model = compiler.compile(Sys())

    p = model.p.build({"A": A_np, "B": B_np, "C": C_np, "D": D_np})
    x = model.x.build({"x": np.array([1.0, 0.0])})
    xd = model.xd.build()
    u = model.u.build({"input_u": np.array([1.0])})

    recorder = Recorder(model, output_dir="./results_step")

    for i in range(100):
        t = i * 0.1
        xs, ys, _ = model.discrete_fn(t, x, xd, u, p, n_steps=1)
        x = xs[0]
        y = ys[0]
        recorder.record(step=i, time=t, x=x, y=y, u=u)

    recorder.save()


def example_batch_recording():
    print("=== 示例2: 批量记录 ===")

    @fr.system
    def Sys():
        u = fr.input("input_u", (1,))
        ss = StateSpace(StateSpace.Config(xdim=2, udim=1, ydim=1), name="ss")
        u >> ss.u
        fr.export(output_y=ss.y)

    compiler = fr.Compiler(fr.CompilerSpec(integrator="euler", dt=0.1))
    model = compiler.compile(Sys())

    batch_size = 3
    steps = 100
    dt = 0.1

    x_batch = np.zeros((batch_size, steps, 2))
    y_batch = np.zeros((batch_size, steps, 1))
    u_batch = np.zeros((batch_size, steps, 1))
    times = np.arange(steps) * dt

    for batch_idx in range(batch_size):
        x0 = np.array([1.0 + batch_idx, 0.0])
        x = model.x.build({"x": x0})
        xd = model.xd.build()
        p = model.p.build({"A": A_np, "B": B_np, "C": C_np, "D": D_np})
        u = model.u.build({"input_u": np.array([1.0])})

        for step_idx in range(steps):
            t = step_idx * dt
            x_batch[batch_idx, step_idx] = x
            u_batch[batch_idx, step_idx] = u
            xs, ys, _ = model.discrete_fn(t, x, xd, u, p, n_steps=1)
            y_batch[batch_idx, step_idx] = ys[0]
            x = xs[0]

    recorder = Recorder(model, output_dir="./results_batch")
    recorder.record_batch(times=times, x=x_batch, y=y_batch, u=u_batch)
    recorder.save()


if __name__ == "__main__":
    example_step_by_step()
    example_batch_recording()
    print("所有示例完成！")
