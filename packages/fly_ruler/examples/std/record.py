"""同步/批量/异步记录、Parquet 保存与按完整变量路径回读。"""

from __future__ import annotations

import argparse
import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory

import fly_ruler_core as fr
import numpy as np
from fly_ruler_std.runtime.record import AsyncRecorder, Loader, Recorder, RecordSample


@fr.block
def Oscillator() -> None:
    """带参数的一维振子，提供 x/y/u/p/effect 记录样本。"""
    command = fr.input("command", (1,), unit="N")
    state = fr.state("state", (2,), unit="mixed", description="位移与速度")
    damping = fr.param("damping", default=0.15, unit="1/s")
    fr.output("position", state[0], unit="m")
    fr.effects(energy=state[0] ** 2 + state[1] ** 2)
    fr.dynamics({state: fr.math.stack([state[1], command[0] - damping * state[1]])})


@fr.system
def OscillatorSystem() -> None:
    command = fr.input("command", (1,), unit="N")
    plant = Oscillator("plant")
    command >> plant.command
    fr.export(position=plant.position)


def build_model(output: Path) -> fr.CasadiModel:
    compiler = fr.Compiler(
        fr.CompilerSpec(
            integrator="rk4",
            dt=0.02,
            artifact_dir=output / "cache",
            cache_policy="reuse",
        )
    )
    return compiler.compile(OscillatorSystem.build("Root"), target=fr.targets.casadi)


def run(output: Path) -> None:
    output.mkdir(parents=True, exist_ok=True)
    model = build_model(output)
    x = model.x.build({"Root.plant::state": [1.0, 0.0]})
    xd = model.xd.build()
    u = model.u.build({"Root::command": [0.25]})
    p = model.p.default()
    initial_result = model.discrete_fn(0.0, x, xd, u, p)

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
    first_sample: RecordSample = recorder.samples[0]
    print(
        f"pre-clear sample={first_sample}; batch={first_sample.batch_idx}; "
        f"step={first_sample.step}; time={first_sample.time}; "
        f"values={first_sample.values}; metadata={recorder.metadata}; "
        f"output_dir={recorder.output_dir}; model={recorder.model}"
    )
    recorder.clear()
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
    sample: RecordSample = recorder.samples[0]
    print(
        f"sync sample={sample}; batch={sample.batch_idx}; step={sample.step}; "
        f"time={sample.time}; values={sample.values}; count={len(recorder.samples)}"
    )
    recorder.save("sync_data")

    batch_dir = output / "batch"
    batch_recorder = Recorder(model, output_dir=batch_dir)
    times = np.arange(4, dtype=float) * model.dt
    batch_x = np.zeros((2, 4, 2), dtype=float)
    batch_y = np.zeros((2, 4, 1), dtype=float)
    batch_u = np.full((2, 4, 1), 0.25, dtype=float)
    batch_p = np.tile(np.asarray(model.p.default(), dtype=float).reshape(1, -1), (2, 1))
    batch_effect = np.zeros((2, 4, 1), dtype=float)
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
    batch_recorder.save("batch_data")
    batch_loader = Loader(batch_dir, filename="batch_data", model=model)
    print(
        f"batch loader batches={batch_loader.batches}; "
        f"records={batch_loader.total_records}; "
        f"batch 1 states={batch_loader.get_x('Root.plant::state', batch_id=1)}"
    )

    loader = Loader(sync_dir, filename="sync_data", model=model)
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

    async_dir = output / "async"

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
            print(
                f"async pending after flush={async_recorder.pending}; "
                f"collected samples={len(async_recorder.recorder.samples)}; "
                f"metadata={async_recorder.recorder.metadata}"
            )
            await async_recorder.save("async_data")
            await async_recorder.close()

    asyncio.run(record_asynchronously())
    async_loader = Loader(async_dir, filename="async_data", model=model)
    print(
        f"async saved records={async_loader.total_records}; "
        f"time_range={async_loader.time_range}; "
        f"state_rows={async_loader.get_x('Root.plant::state')}"
    )


def main() -> None:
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
