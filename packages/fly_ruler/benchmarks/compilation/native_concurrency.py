"""测量相同 native 产物的两个独立实例，保留串行/并行原始系列。

在根目录运行 uv run --no-sync python，加上脚本路径
packages/fly_ruler/benchmarks/compilation/native_concurrency.py
--output /tmp/native-concurrency.json。编译与预热不计入热调用；不承诺固定倍率。
"""

import argparse
import json
import platform
import statistics
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

import numpy as np
from fly_ruler_core import (
    CompileOptions,
    ModelSettings,
    OperationContext,
    compiler,
    targets,
)
from fly_ruler_core import api as fr
from fly_ruler_core import runtime as execution


def main() -> None:
    """相同总调用数下交错测量串行、同实例线程和独立实例线程。"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--calls", type=int, default=100)
    args = parser.parse_args()

    @fr.block
    def Kernel() -> None:
        z = fr.input("z", 8192)
        value = z
        for _ in range(24):
            value = fr.math.sin(value * 0.99 + 0.01)
        fr.output("value", value)

    @fr.system
    def System() -> None:
        z = fr.input("z", 8192)
        kernel = Kernel("kernel")
        z >> kernel.z
        fr.export(value=kernel.value)

    with TemporaryDirectory(prefix="fr-concurrency-benchmark-") as directory:
        compiler_settings = ModelSettings()
        compiler_options = CompileOptions()
        compiler_context = OperationContext(store=Path(directory))
        program = compiler.prepare(
            System.build("Benchmark"),
            settings=compiler_settings,
            context=compiler_context,
        )
        a_program = compiler.compile(
            program,
            target=targets.NativeTarget(),
            options=compiler_options,
            context=compiler_context,
        )
        a = execution.bind(a_program)
        assert a.artifact is not None
        b = execution.bind(a.artifact.path)
        point = np.linspace(-1, 1, 8192)
        expected = point.copy()
        for _ in range(24):
            expected = np.sin(expected * 0.99 + 0.01)

        def run(model):
            result = None
            for _ in range(args.calls):
                result = model.continuous_fn(
                    0.0, np.empty(0), np.empty(0), point, np.empty(0)
                ).y
            np.testing.assert_allclose(result, expected, rtol=1e-12, atol=1e-12)

        run(a)
        run(b)
        series = {
            "serial": [],
            "same_instance_threads": [],
            "independent_instances": [],
        }
        with ThreadPoolExecutor(2) as pool:
            for trial in range(7):
                modes = list(series)
                if trial % 2:
                    modes.reverse()
                for mode in modes:
                    start = perf_counter()
                    if mode == "serial":
                        run(a)
                        run(b)
                    else:
                        futures = [
                            pool.submit(run, a),
                            pool.submit(
                                run, a if mode == "same_instance_threads" else b
                            ),
                        ]
                        for future in futures:
                            future.result()
                    series[mode].append(perf_counter() - start)
        report = {
            "platform": platform.platform(),
            "python": platform.python_version(),
            "dtype": "float64",
            "size": 8192,
            "sin_layers": 24,
            "calls_per_trial": args.calls * 2,
            "warmup_calls_per_instance": args.calls,
            "seconds": series,
            "median_seconds": {
                name: statistics.median(values) for name, values in series.items()
            },
            "scope": (
                "Two scalar runtimes; same compiled artifact. "
                "Build/warmup excluded; host not exclusive."
            ),
        }
        args.output.write_text(json.dumps(report, indent=2) + "\n")
        print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
