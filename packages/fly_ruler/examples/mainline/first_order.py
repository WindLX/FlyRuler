"""用 NumPy 推进一阶模型，比较参数并可选打开曲线。

运行：python first_order.py [--gain 1 2] [--show] [--output 目录]。
默认输入为 1、初态为 0；Euler 步长 0.1 秒，运行 5 秒。
增益为 1、2 时末态约为 0.994846、1.989692；所有量无量纲，时间单位为秒。
"""

# #region lesson
import argparse
from pathlib import Path

import numpy as np
from fly_ruler_core import ModelSettings, compiler, runtime, targets
from fly_ruler_core import api as fr
from fly_ruler_std.runtime import plot


@fr.block
def Plant() -> None:
    """一阶响应：dx/dt = -x + gain * u。"""
    x = fr.state("x", (1,))
    u = fr.input("u", (1,))
    gain = fr.param("gain", default=[1.0])
    fr.dynamics({x: -x + gain * u})
    fr.output("response", x)


@fr.system
def System() -> None:
    """连接外部输入，把块的响应导出为根输出。"""
    u = fr.input("u", (1,))
    plant = Plant("plant")
    u >> plant.u
    fr.export(response=plant.response)


def _main() -> None:
    """准备模型并比较增益；--show 打开网页，--output 保存 CSV。"""
    parser = argparse.ArgumentParser(description="比较一阶模型的增益")
    parser.add_argument("--gain", type=float, nargs="+", default=[1.0, 2.0])
    parser.add_argument("--show", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    dt, steps = 0.1, 50
    program = compiler.prepare(
        System.build("Root"), settings=ModelSettings(integrator="euler", dt=dt)
    )
    model = runtime.bind(compiler.compile(program, target=targets.numpy))
    times = np.arange(steps + 1) * dt
    view = plot.View(columns=1)
    panel = view.panel("response", title="一阶响应", x_label="时间 / s", y_label="x")
    columns = [times]
    for index, gain in enumerate(args.gain):
        # 每次实验重置初态，只改变参数向量，不重新编译。
        x = model.x.build({"Root.plant::x": [0.0]})
        xd = model.xd.build()  # 没有离散状态，仍传入空向量。
        u = model.u.build({"Root::u": [1.0]})
        p = model.p.build({"Root.plant::gain": [gain]})
        samples = [0.0]
        for step in range(steps):
            result = model.discrete_fn(step * dt, x, xd, u, p)
            x, xd = result.x_next, result.xd_next
            value = model.y.read(result.y, by="path")["Root::response"]
            samples.append(float(value.reshape(-1)[0]))
        values = np.asarray(samples)
        columns.append(values)
        panel.line(f"run-{index}", x=times, y=values, label=f"gain={gain:g}")
        print(f"gain={gain:g}, t={times[-1]:.1f}, x={values[-1]:.6f}")

    if args.output is not None:
        args.output.mkdir(parents=True, exist_ok=True)
        np.savetxt(
            args.output / "first_order.csv", np.column_stack(columns), delimiter=","
        )
    if args.show:
        plot.serve(view, port=0)


if __name__ == "__main__":
    _main()
# #endregion lesson
