"""比较同一 RK4 模型的构图、冷编译、缓存命中与热运行成本。

运行 `uv run --no-sync python packages/fly_ruler/scripts/benchmark_backends.py`。
输出 JSON；使用CPU目标，十次预热后记录普通Linux计时。
"""

from __future__ import annotations

import argparse
import json
import platform
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from typing import Literal, cast

from fly_ruler_core import (
    CompileOptions,
    ModelSettings,
    OperationContext,
    compiler,
    targets,
)
from fly_ruler_core import api as fr
from fly_ruler_core import runtime as execution
from fly_ruler_core import runtime as rt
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
    runtime: rt.RuntimeInstance[ArrayT] | rt.BatchModel[ArrayT],
    iterations: int,
) -> float:
    """同步并计时固定输入上的热运行。

    Args:
        runtime: 单实例模型或批量视图。
        iterations: 十次预热之后的测量次数。

    Returns:
        每次调用的平均秒数。
    """

    x, xd, u, p = (
        runtime.x.build(),
        runtime.xd.build(),
        runtime.u.build(),
        runtime.p.build(),
    )
    for _ in range(10):
        runtime.discrete_fn(0.0, x, xd, u, p)
    started = perf_counter()
    for _ in range(iterations):
        runtime.discrete_fn(0.0, x, xd, u, p)
    return (perf_counter() - started) / iterations


def main() -> None:
    """测量可复现的标量与批量调用成本。"""

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--iterations", type=int, default=200)
    parser.add_argument("--native-threads", type=int, default=1)
    args = parser.parse_args()
    rows: list[dict[str, object]] = []
    target_specs: list[
        _BuiltinTarget[Literal["numpy"]]
        | _BuiltinTarget[Literal["casadi"]]
        | targets.NativeTarget
    ] = [
        targets.numpy,
        targets.casadi,
        targets.NativeTarget(),
    ]
    with TemporaryDirectory(prefix="flyruler-benchmark-") as temporary:
        for index, target in enumerate(target_specs):
            compiler_settings = ModelSettings(integrator="rk4")
            compiler_options = CompileOptions()
            compiler_context = OperationContext(store=Path(temporary) / str(index))
            started = perf_counter()
            builder = BenchmarkSystem.build("Root")
            graph_seconds = perf_counter() - started
            started = perf_counter()
            program = compiler.prepare(
                builder, settings=compiler_settings, context=compiler_context
            )
            model_program = compiler.compile(
                program,
                target=target,
                options=compiler_options,
                context=compiler_context,
            )
            # 目标列表只含这三种标量后端；联合选择在绑定后显式收窄。
            model = cast(
                rt.RuntimeInstance[rt.NumpyArray] | rt.CasadiModel,
                execution.bind(model_program),
            )
            cold_seconds = perf_counter() - started
            started = perf_counter()
            program = compiler.prepare(
                builder, settings=compiler_settings, context=compiler_context
            )
            target_program = compiler.compile(
                program,
                target=target,
                options=compiler_options,
                context=compiler_context,
            )
            execution.bind(target_program)
            cached_seconds = perf_counter() - started
            batches = (
                [None, 1, 16, 64, 256] if isinstance(model, rt.NativeModel) else [None]
            )
            runtime: (
                rt.RuntimeInstance[rt.NumpyArray]
                | rt.CasadiModel
                | rt.BatchModel[rt.NumpyArray]
            )
            for size in batches:
                started = perf_counter()
                if size is None:
                    runtime = model
                else:
                    program = compiler.prepare(
                        builder, settings=compiler_settings, context=compiler_context
                    )
                    runtime_program = compiler.compile(
                        program,
                        target=targets.NativeBatchTarget(
                            batch_size=size, num_threads=args.native_threads
                        ),
                        options=compiler_options,
                        context=compiler_context,
                    )
                    runtime = execution.bind(runtime_program)
                view_seconds = perf_counter() - started
                match runtime:
                    case rt.CasadiModel():
                        hot_seconds = measure_hot(runtime, args.iterations)
                    case rt.BatchModel():
                        hot_seconds = measure_hot(
                            runtime,
                            args.iterations,
                        )
                    case _:
                        hot_seconds = measure_hot(runtime, args.iterations)
                rows.append(
                    {
                        "backend": runtime.backend.name,
                        "target": runtime.target_program.description.kind.value,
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
                "iterations": args.iterations,
                "native_threads": args.native_threads,
                "method": ("RK4, two-state pendulum, ten warmups, CPU"),
                "results": rows,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
