"""比较同一 RK4 模型的构图、冷编译、缓存命中与热运行成本。

运行 `uv run --no-sync python packages/fly_ruler/scripts/benchmark_backends.py`。
输出 JSON；Torch 热运行关闭梯度并同步 CUDA，结果是普通 Linux 计时。
"""

from __future__ import annotations

import argparse
import json
import platform
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from typing import Literal, cast

import fly_ruler_core as fr
from fly_ruler_core.targets import _BuiltinTarget


@fr.block
def BenchmarkPlant() -> None:
    x = fr.state("x", 2, default=[1.0, 0.0])
    u = fr.input("u", 1)
    fr.dynamics({x: fr.math.vector([x[1], -fr.math.sin(x[0]) - 0.1 * x[1] + u[0]])})
    fr.output("y", x)


@fr.system
def BenchmarkSystem() -> None:
    u = fr.input("u", 1)
    plant = BenchmarkPlant("plant")
    u >> plant.u
    fr.export(y=plant.y)


def measure_hot[ArrayT](
    runtime: fr.CompiledModel[ArrayT] | fr.BatchModel[ArrayT], iterations: int
) -> float:
    """同步并计时固定输入上的热运行。

    Args:
        runtime: 单实例模型或批量视图。
        iterations: 十次预热之后的测量次数。

    Returns:
        每次调用的平均秒数。
    """
    import torch

    x, xd, u, p = (
        runtime.x.build(),
        runtime.xd.build(),
        runtime.u.build(),
        runtime.p.build(),
    )
    with torch.no_grad():
        for _ in range(10):
            runtime.discrete_fn(0.0, x, xd, u, p)
        if torch.cuda.is_available():
            torch.cuda.synchronize()
        started = perf_counter()
        for _ in range(iterations):
            runtime.discrete_fn(0.0, x, xd, u, p)
        if torch.cuda.is_available():
            torch.cuda.synchronize()
        return (perf_counter() - started) / iterations


def main() -> None:
    """测量可复现的标量与批量调用成本。"""
    import torch

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--iterations", type=int, default=200)
    parser.add_argument("--native-threads", type=int, default=1)
    args = parser.parse_args()
    rows: list[dict[str, object]] = []
    targets: list[
        _BuiltinTarget[Literal["numpy"]]
        | _BuiltinTarget[Literal["casadi"]]
        | fr.targets.NativeTarget
        | fr.targets.TorchTarget
    ] = [
        fr.targets.numpy,
        fr.targets.casadi,
        fr.targets.NativeTarget(),
        fr.targets.TorchTarget(dtype="float64"),
    ]
    if torch.cuda.is_available():
        targets.append(fr.targets.TorchTarget(device="cuda", dtype="float64"))
    with TemporaryDirectory(prefix="flyruler-benchmark-") as temporary:
        for index, target in enumerate(targets):
            compiler = fr.Compiler(
                fr.CompilerSpec(
                    integrator="rk4", artifact_dir=Path(temporary) / str(index)
                )
            )
            started = perf_counter()
            builder = BenchmarkSystem.build("Root")
            graph_seconds = perf_counter() - started
            started = perf_counter()
            model = compiler.compile(builder, target=target)
            cold_seconds = perf_counter() - started
            started = perf_counter()
            compiler.compile(builder, target=target)
            cached_seconds = perf_counter() - started
            batches = (
                [None, 1, 16, 64, 256]
                if isinstance(model, fr.TorchModel | fr.NativeModel)
                else [None]
            )
            runtime: (
                fr.CompiledModel[fr.NumpyArray]
                | fr.CasadiModel
                | fr.TorchModel
                | fr.BatchModel[fr.NumpyArray]
                | fr.BatchModel[fr.TorchArray]
            )
            for size in batches:
                started = perf_counter()
                if size is None:
                    runtime = model
                elif isinstance(model, fr.TorchModel):
                    runtime = model.batched(batch_size=size)
                else:
                    runtime = compiler.compile(
                        builder,
                        target=fr.targets.NativeBatchTarget(
                            batch_size=size, num_threads=args.native_threads
                        ),
                    )
                view_seconds = perf_counter() - started
                match runtime:
                    case fr.TorchModel():
                        hot_seconds = measure_hot(runtime, args.iterations)
                    case fr.CasadiModel():
                        hot_seconds = measure_hot(runtime, args.iterations)
                    case fr.BatchModel():
                        if isinstance(model, fr.TorchModel):
                            hot_seconds = measure_hot(
                                cast(fr.BatchModel[fr.TorchArray], runtime),
                                args.iterations,
                            )
                        else:
                            hot_seconds = measure_hot(
                                cast(fr.BatchModel[fr.NumpyArray], runtime),
                                args.iterations,
                            )
                    case _:
                        hot_seconds = measure_hot(runtime, args.iterations)
                rows.append(
                    {
                        "backend": runtime.backend.name,
                        "target": runtime.provenance.kind.value,
                        "options": dict(runtime.backend.options),
                        "batch_size": size,
                        "graph_s": graph_seconds,
                        "scalar_cold_compile_s": cold_seconds,
                        "scalar_cache_hit_s": cached_seconds,
                        "batch_setup_s": view_seconds,
                        "hot_call_s": hot_seconds,
                        "hot_per_row_s": hot_seconds / (size or 1),
                    }
                )
    print(
        json.dumps(
            {
                "platform": platform.platform(),
                "python": platform.python_version(),
                "processor": platform.processor(),
                "torch": torch.__version__,
                "cuda": torch.version.cuda,
                "gpu": torch.cuda.get_device_name(0)
                if torch.cuda.is_available()
                else None,
                "iterations": args.iterations,
                "native_threads": args.native_threads,
                "method": (
                    "RK4, two-state pendulum, ten warmups, "
                    "CUDA synchronization, no_grad"
                ),
                "results": rows,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
