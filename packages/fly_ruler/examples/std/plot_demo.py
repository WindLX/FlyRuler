"""Plot 示例数据生成 (Signal-first API).

在无头环境生成一组可供 `fr-plot` 直接加载的示例数据：输出目录同时包含
`simulation_data.parquet` 和 `simulation_data_metadata.json`。省略
`--output-dir` 时写入系统临时目录，便于在 CI 中执行而不污染工作区。
"""

import argparse
import tempfile
from pathlib import Path
from typing import cast

import fly_ruler_core as fr
import numpy as np
from fly_ruler_std.blocks.continous import StateSpace
from fly_ruler_std.runtime.record import Recorder


def generate_sample_data(output_dir: Path) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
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
        ss = StateSpace(StateSpace.Config(xdim=2, udim=1, ydim=1), name="plant")
        u >> ss.u
        fr.export(position=ss.y)

    compiler: fr.Compiler[fr.NumpyArray] = fr.Compiler(
        fr.CompilerSpec(
            integrator="euler",
            dt=0.01,
            artifact_dir=output_dir / "build",
        )
    )
    model = compiler.compile(cast(fr.PyIrBuilder, Sys()))

    batch_size = 3
    steps = 500
    dt = 0.01

    x_batch = np.zeros((batch_size, steps, 2))
    y_batch = np.zeros((batch_size, steps, 1))
    u_batch = np.zeros((batch_size, steps, 1))
    times = np.arange(steps) * dt

    for batch_idx in range(batch_size):
        print(f"运行 Batch {batch_idx}...")
        x0 = np.array([1.0 + batch_idx * 0.5, 0.0])
        x = model.x.build({"x": x0})
        xd = model.xd.build()
        p = model.p.build({"A": A_np, "B": B_np, "C": C_np, "D": D_np})

        for step_idx in range(steps):
            t = step_idx * dt
            u_value = 1.0 + batch_idx * 0.5 if t > 1.0 else 0.0
            u = model.u.build({"control_input": np.array([u_value])})
            x_batch[batch_idx, step_idx] = x
            u_batch[batch_idx, step_idx] = u
            x, xd, y, effects = model.discrete_fn(t, x, xd, u, p)
            y_batch[batch_idx, step_idx] = y
            x = x

    print(f"保存数据到 {output_dir} ...")
    recorder = Recorder(model, output_dir=str(output_dir))
    recorder.record_batch(times=times, x=x_batch, y=y_batch, u=u_batch)
    recorder.save()
    return output_dir


def main() -> None:
    parser = argparse.ArgumentParser(description="生成 fr-plot 示例数据")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="输出目录；省略时使用系统临时目录（CI 无头运行）",
    )
    args = parser.parse_args()

    if args.output_dir is None:
        output_dir = Path(tempfile.mkdtemp(prefix="fly-ruler-plot-demo-"))
    else:
        output_dir = args.output_dir
    saved_dir = generate_sample_data(output_dir)
    print(f"示例数据已写入 {saved_dir}")


if __name__ == "__main__":
    main()
