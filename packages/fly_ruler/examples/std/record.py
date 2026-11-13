"""同步/批量/异步记录、Parquet 保存与按完整变量路径回读。

运行：在仓库根目录执行 ``python packages/fly_ruler/examples/std/record.py
[--output 目录]``；本例固定用 CasADi 编译，需要安装 CasADi。
预期：先打印一条预清空的样本，再打印同步 5 步的样本；批量记录两条 4 步轨迹后
用 Loader 打印批次数与状态；随后按完整路径过滤回读；最后用 AsyncRecorder 写
async_data 并读回。三种写法都落盘为 Parquet，回读路径的写法是重点。
"""

from __future__ import annotations

import argparse
import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from fly_ruler_core import ModelSettings, OperationContext, runtime, targets
from fly_ruler_core import api as fr
from fly_ruler_core import compiler as compilation
from fly_ruler_core.runtime import CasadiModel
from fly_ruler_std.runtime.record import AsyncRecorder, Loader, Recorder, RecordSample


# #region 03-record-1
@fr.block
def Oscillator() -> None:
    """带参数的一维振子，提供 x/y/u/p/effect 记录样本。"""
    # 状态为 [位移, 速度]；阻尼系数是参数，能量作为 effect 便于观察衰减。
    command = fr.input("command", (1,), unit="N")
    state = fr.state("state", (2,), unit="mixed", description="位移与速度")
    damping = fr.param("damping", default=0.15, unit="1/s")
    fr.output("position", state[0], unit="m")
    fr.effect("energy", state[0] ** 2 + state[1] ** 2, description="状态平方和诊断")
    # 状态方程 state_dot = [v, F - c*v]；状态含位移与速度，故单位标注 mixed。
    fr.dynamics({state: fr.math.stack([state[1], command[0] - damping * state[1]])})


@fr.system
def OscillatorSystem() -> None:
    # 系统只暴露位置输出，阻尼参数由调用者通过 p 传入。
    command = fr.input("command", (1,), unit="N")
    plant = Oscillator("plant")
    command >> plant.command
    fr.export(position=plant.position)


def build_model(output: Path) -> CasadiModel:
    """用 rk4、0.02 s 步长编译 CasADi 模型，缓存目录放在 output/cache。"""
    compiler_settings = ModelSettings(integrator="rk4", dt=0.02)
    compiler_context = OperationContext(store=output / "cache")
    model_program = compilation.prepare(
        OscillatorSystem.build("Root"),
        settings=compiler_settings,
        context=compiler_context,
    )
    model_target = compilation.compile(
        model_program, target=targets.casadi, context=compiler_context
    )
    return runtime.bind(model_target)


# #endregion 03-record-1


def run(output: Path) -> None:
    """依次演示同步、批量、异步三种记录方式与 Loader 回读。"""

    output.mkdir(parents=True, exist_ok=True)
    model = build_model(output)
    # 初值：位移 1.0 m、速度 0；恒力 0.25 N。
    x = model.x.build({"Root.plant::state": [1.0, 0.0]})
    xd = model.xd.build()
    u = model.u.build({"Root::command": [0.25]})
    p = model.p.default()
    # 先单独算一步，后面三种记录都复用它的输出作为样本值。
    initial_result = model.discrete_fn(0.0, x, xd, u, p)

    # #region 03-record-2
    # 同步记录：先写一条 step=999、time=-1.0 的样本，再用 clear() 验证清空行为。
    sync_dir = output / "sync"
    recorder = Recorder(model, output_dir=sync_dir)
    recorder.record(
        step=999,
        time=-1.0,
        x=model.to_numpy(x),
        y=model.to_numpy(initial_result.y),
        u=model.to_numpy(u),
        p=model.to_numpy(p),
        effect=model.to_numpy(initial_result.effects),
    )
    # RecordSample 是落盘前的最小样本单元，values 按变量全路径分类存放。
    first_sample: RecordSample = recorder.samples[0]
    print(
        f"pre-clear sample={first_sample}; batch={first_sample.batch_idx}; "
        f"step={first_sample.step}; time={first_sample.time}; "
        f"values={first_sample.values}; metadata={recorder.metadata}; "
        f"output_dir={recorder.output_dir}; model={recorder.model}"
    )
    recorder.clear()
    # 推进 5 步并逐样本记录；x 记录的是每个周期开始时的状态。
    for step in range(5):
        time = step * model.dt
        result = model.discrete_fn(time, x, xd, u, p)
        recorder.record(
            step=step,
            time=time,
            x=model.to_numpy(x),
            xd=model.to_numpy(xd),
            y=model.to_numpy(result.y),
            u=model.to_numpy(u),
            p=model.to_numpy(p),
            effect=model.to_numpy(result.effects),
        )
        x, xd = result.x_next, result.xd_next
    # 清空后只剩这 5 条样本，batch_idx 均为 0。
    sample: RecordSample = recorder.samples[0]
    print(
        f"sync sample={sample}; batch={sample.batch_idx}; step={sample.step}; "
        f"time={sample.time}; values={sample.values}; count={len(recorder.samples)}"
    )
    recorder.save("sync_data")
    # #endregion 03-record-2

    # #region 03-record-3
    # 批量记录：数组形状为 (batch, step, dim)，这里造两条各 4 步的轨迹。
    batch_dir = output / "batch"
    batch_recorder = Recorder(model, output_dir=batch_dir)
    times = np.arange(4, dtype=float) * model.dt
    batch_x = np.zeros((2, 4, 2), dtype=float)
    batch_y = np.zeros((2, 4, 1), dtype=float)
    batch_u = np.full((2, 4, 1), 0.25, dtype=float)
    batch_p = np.tile(np.asarray(model.p.default(), dtype=float).reshape(1, -1), (2, 1))
    batch_effect = np.zeros((2, 4, 1), dtype=float)
    # 两条轨迹的状态分别从 0 与 1 附近出发，y 取状态本身，effect 取状态平方。
    for batch_idx in range(2):
        batch_x[batch_idx, :, 0] = batch_idx + times
        batch_y[batch_idx, :, 0] = batch_x[batch_idx, :, 0]
        batch_effect[batch_idx, :, 0] = batch_x[batch_idx, :, 0] ** 2
    batch_recorder.record_batch(
        times=times,
        x=batch_x,
        y=batch_y,
        u=batch_u,
        p=batch_p,
        effect=batch_effect,
    )
    # 若使用 native BatchModel，也直接绑定它；记录数组仍是 (batch, steps, dim)。
    # 不要用同布局标量模型替代，否则 metadata 的 target/artifact 会指向错误产物。
    batch_recorder.save("batch_data")
    # Loader 用完整路径取回，batch_id=1 时返回第二条轨迹的状态。
    batch_loader = Loader(batch_dir, filename="batch_data", model=model)
    print(
        f"batch loader batches={batch_loader.batches}; "
        f"records={batch_loader.total_records}; "
        f"batch 1 states={batch_loader.get_x('Root.plant::state', batch_id=1)}"
    )
    # #endregion 03-record-3

    # #region 03-record-4
    # 回读同步文件：变量名必须写完整路径，例如 Root.plant::state。
    loader = Loader(sync_dir, filename="sync_data", model=model)
    # time_range 按 [start, end] 过滤，batch_id 选择第几条轨迹。
    x_rows = loader.get_x("Root.plant::state", time_range=(0.0, 0.04))
    y_rows = loader.get_y("Root::position", batch_id=0)
    u_rows = loader.get_u("Root::command")
    p_rows = loader.get_p("Root.plant::damping")
    effect_rows = loader.get_effect("Root.plant::energy")
    xd_rows = loader.get_xd(batch_id=0)
    print(
        f"loader: batches={loader.batches}; range={loader.time_range}; "
        f"records={loader.total_records}; columns={loader.columns}; "
        f"timestamp={loader.timestamp}; saved={loader.save_timestamp}; "
        f"compiled_model={loader.compiled_model_info}; metadata={loader.metadata}; "
        f"model={loader.model}"
    )
    print(
        f"dataframe={loader.dataframe}; "
        f"batch_frame={loader.get_dataframe(batch_id=0)}; "
        f"x={x_rows}; xd={xd_rows}; y={y_rows}; u={u_rows}; p={p_rows}; "
        f"effect={effect_rows}"
    )
    # #endregion 03-record-4

    async_dir = output / "async"

    # #region 03-record-5
    # 异步记录：队列容量 8，写满即抛错，用 async with 管理后台写盘任务。
    async def record_asynchronously() -> None:
        async with AsyncRecorder(
            model,
            output_dir=async_dir,
            max_queue_size=8,
            drop_policy="raise",
        ) as async_recorder:
            print(
                f"async recorder: queue_policy={async_recorder.drop_policy}; "
                f"inner output={async_recorder.recorder.output_dir}; "
                f"inner model={async_recorder.recorder.model}"
            )
            # record_nowait 入队成功返回 True；drop_newest 策略下队列满返回 False，
            # 此时退回 await record 等待队列腾出空间（本例用 raise，属防御分支）。
            for step in range(5):
                now = async_recorder.record_nowait(
                    step=step,
                    time=step * model.dt,
                    x=model.to_numpy(x),
                    y=model.to_numpy(initial_result.y),
                    u=model.to_numpy(u),
                    p=model.to_numpy(p),
                    effect=model.to_numpy(initial_result.effects),
                )
                if not now:
                    # #endregion 03-record-5
                    await async_recorder.record(
                        step=step,
                        time=step * model.dt,
                        x=model.to_numpy(x),
                        y=model.to_numpy(initial_result.y),
                        u=model.to_numpy(u),
                        p=model.to_numpy(p),
                        effect=model.to_numpy(initial_result.effects),
                    )
            await async_recorder.record(
                step=5,
                time=5 * model.dt,
                x=model.to_numpy(x),
                y=model.to_numpy(initial_result.y),
                u=model.to_numpy(u),
                p=model.to_numpy(p),
                effect=model.to_numpy(initial_result.effects),
            )
            await async_recorder.flush()
            # flush 后队列应为空，已收集样本数包含前面五次入队与补写的一条。
            print(
                f"async pending after flush={async_recorder.pending}; "
                f"collected samples={len(async_recorder.recorder.samples)}; "
                f"metadata={async_recorder.recorder.metadata}"
            )
            await async_recorder.save("async_data")
            await async_recorder.close()

    asyncio.run(record_asynchronously())
    # 用 Loader 读回异步文件，确认与前面两种写法落盘结构一致。
    async_loader = Loader(async_dir, filename="async_data", model=model)
    print(
        f"async saved records={async_loader.total_records}; "
        f"time_range={async_loader.time_range}; "
        f"state_rows={async_loader.get_x('Root.plant::state')}"
    )


def main() -> None:
    # 只保留一个可选的输出目录；省略时用临时目录并在退出时清理。
    parser = argparse.ArgumentParser(
        description="记录离散仿真结果到 Parquet，并用 Loader 按完整路径过滤回读。"
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="保留 Parquet 和缓存的目录；省略时自动清理临时目录。",
    )
    args = parser.parse_args()
    if args.output is not None:
        run(args.output)
        return
    with TemporaryDirectory(prefix="flyruler-record-") as directory:
        run(Path(directory))


if __name__ == "__main__":
    main()
