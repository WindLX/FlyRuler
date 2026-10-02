"""Plot 示例数据生成 (Signal-first API).

运行：在仓库根目录执行 ``python packages/fly_ruler/examples/std/plot_demo.py
[--output-dir 目录]``。
在无头环境生成一组可供 `fr-plot` 直接加载的示例数据：输出目录同时包含
`simulation_data.parquet` 和 `simulation_data_metadata.json`。省略
`--output-dir` 时写入系统临时目录，便于在 CI 中执行而不污染工作区。
数据是三条批次二阶系统在阶跃输入下的位置响应，批次之间只改初始位移。
"""

import argparse
import tempfile
from pathlib import Path

import fly_ruler_core as fr
import numpy as np
from fly_ruler_std.blocks.continous import StateSpace
from fly_ruler_std.runtime.record import Recorder


def generate_sample_data(output_dir: Path) -> Path:
    """生成三条批次的阶跃响应样本并存成 Parquet，返回输出目录。"""

    output_dir.mkdir(parents=True, exist_ok=True)
    print("=" * 60)
    print("生成 FlyRuler Plot 示例数据")
    print("=" * 60)

    omega = 2.0
    zeta = 0.3
    # 标准二阶系统 x_dot = A x + B u、y = C x + D u；
    # omega 是自然频率，zeta 是阻尼比，zeta<1 时阶跃响应带振荡。
    A_np = np.array([[0.0, 1.0], [-(omega**2), -2 * zeta * omega]])
    B_np = np.array([[0.0], [1.0]])
    C_np = np.array([[1.0, 0.0]])
    D_np = np.array([[0.0]])

    @fr.system
    def Sys():
        # StateSpace 暴露状态 x、矩阵参数 A/B/C/D 与输入 u、输出 y。
        u = fr.input("control_input", (1,))
        ss = StateSpace("plant", StateSpace.Config(xdim=2, udim=1, ydim=1))
        u >> ss.u
        fr.export(position=ss.y)

    # 无头 CI 用默认 numpy 目标与 euler 积分；编译产物放在 output_dir/build。
    compiler: fr.Compiler = fr.Compiler(
        fr.CompilerSpec(
            integrator="euler",
            dt=0.01,
            artifact_dir=output_dir / "build",
        )
    )
    model = compiler.compile(Sys.build("Sys"))

    batch_size = 3
    steps = 500
    dt = 0.01

    # 批量数组形状为 (batch, step, dim)，与 Recorder.record_batch 的约定一致。
    x_batch = np.zeros((batch_size, steps, 2))
    y_batch = np.zeros((batch_size, steps, 1))
    u_batch = np.zeros((batch_size, steps, 1))
    times = np.arange(steps) * dt

    for batch_idx in range(batch_size):
        print(f"运行 Batch {batch_idx}...")
        # 三条批次的初始位移分别为 1.0、1.5、2.0，便于对比响应幅值。
        x0 = np.array([1.0 + batch_idx * 0.5, 0.0])
        x = model.x.build({"x": x0})
        xd = model.xd.build()
        # 矩阵参数在一次批循环内固定；D 为零表示输入不直接馈通到输出。
        p = model.p.build({"A": A_np, "B": B_np, "C": C_np, "D": D_np})

        for step_idx in range(steps):
            t = step_idx * dt
            # 前 1 s 输入为 0，之后给一个随批次增大的阶跃。
            u_value = 1.0 + batch_idx * 0.5 if t > 1.0 else 0.0
            u = model.u.build({"control_input": np.array([u_value])})
            # 先记录本步开始时的状态与输入，再推进一步并记录本步输出。
            x_batch[batch_idx, step_idx] = x
            u_batch[batch_idx, step_idx] = u
            x, xd, y, effects = model.discrete_fn(t, x, xd, u, p)
            y_batch[batch_idx, step_idx] = y
            x = x

    # #region 03-record-1
    # 一次性写入整批样本，默认文件名 simulation_data（Parquet 与 metadata 同名）。
    print(f"保存数据到 {output_dir} ...")
    recorder = Recorder(model, output_dir=str(output_dir))
    recorder.record_batch(times=times, x=x_batch, y=y_batch, u=u_batch)
    recorder.save()
    return output_dir


# #endregion 03-record-1


def main() -> None:
    # 默认写临时目录；显式 --output-dir 时才落到用户指定目录。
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
