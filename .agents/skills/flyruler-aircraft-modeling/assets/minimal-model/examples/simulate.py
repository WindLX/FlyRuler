"""运行基线短仿真，并用 Recorder 保存 Parquet 记录。"""

from __future__ import annotations

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from fly_ruler_core import ModelSettings, OperationContext, compiler, runtime, targets
from fly_ruler_std.runtime.record import Recorder

from __MODEL_PACKAGE__ import AircraftConfig, AircraftSystem, build_initial_state


def run(output: Path) -> None:
    cfg = AircraftConfig()
    program = compiler.prepare(
        AircraftSystem.build("Root", cfg),
        settings=ModelSettings(integrator="rk4", dt=0.01),
    )
    target = compiler.compile(
        program,
        target=targets.numpy,
        context=OperationContext(store=output / "artifacts", cache="refresh"),
    )
    model = runtime.bind(target)
    x = build_initial_state(model)
    xd = model.xd.build()
    u = model.u.build({"Root::throttle": np.array([0.5])})
    p = model.p.default()
    recording_dir = output / "recording"
    recorder = Recorder(model, output_dir=recording_dir)

    for step in range(100):
        t = step * model.dt
        result = model.discrete_fn(t, x, xd, u, p)
        x, xd = result.x_next, result.xd_next
        # 连续输出对应新状态；本例无离散状态，含离散状态时输出仍用旧 xd。
        recorder.record(
            step=step + 1,
            time=t + model.dt,
            x=model.to_numpy(x),
            xd=model.to_numpy(xd),
            y=model.to_numpy(result.y),
            u=model.to_numpy(u),
            p=model.to_numpy(p),
            effect=model.to_numpy(result.effects),
        )

    recorder.save("simulation")
    print(f"saved {recording_dir / 'simulation.parquet'}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        help="保留编译缓存与 Parquet 记录的目录；省略时使用并清理临时目录。",
    )
    args = parser.parse_args()
    if args.output is not None:
        args.output.mkdir(parents=True, exist_ok=True)
        run(args.output)
        return
    with TemporaryDirectory(prefix="aircraft-simulation-") as directory:
        run(Path(directory))


if __name__ == "__main__":
    main()
