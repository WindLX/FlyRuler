"""Linux 上对同一份 Release/O3 多单元源码交错测量单/双任务重编译。

从工作区运行本脚本，--output 指定结果与缓存目录。完整保存六次构建日志和
wait4 的单进程最大 RSS；没有设置进程资源限制。CPU 亲和性由调用方设置。
合成八个独立的 SX 计算 Block，用于隔离构建并发，不代表飞机整机收益。
"""

from __future__ import annotations

import argparse
import json
import os
import statistics
import subprocess
from pathlib import Path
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
from fly_ruler_core.artifacts import ArtifactFile
from fly_ruler_core.compiler.options import CasadiOptions


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    directory = args.output.resolve()
    directory.mkdir(parents=True, exist_ok=True)
    width = 384

    @fr.block
    def Kernel() -> None:
        u = fr.input("u", width)
        gain = fr.param("gain", default=np.linspace(0.1, 0.9, width))
        fr.output("y", fr.math.sin(gain * u) + fr.math.cos(u) * gain)

    @fr.system
    def System() -> None:
        u = fr.input("u", width)
        # 这是声明期构造八个组件，不是模型中的运行期循环算子。
        for index in range(8):
            kernel = Kernel(f"kernel{index}")
            u >> kernel.u
            fr.export(**{f"y{index}": kernel.y})

    compiler_settings = ModelSettings()
    compiler_options = CompileOptions(casadi=CasadiOptions(block_mode="sx"))
    compiler_context = OperationContext(store=directory / "cache")
    before = perf_counter()
    program = compiler.prepare(
        System.build("Root"), settings=compiler_settings, context=compiler_context
    )
    symbolic_program = compiler.compile(
        program,
        target=targets.casadi,
        options=compiler_options,
        context=compiler_context,
    )
    symbolic = execution.bind(symbolic_program)
    target = targets.NativeTarget(
        build=targets.NativeBuildOptions(
            parallel_jobs=2,
            cmake_defines={"CMAKE_EXPORT_COMPILE_COMMANDS": "ON"},
        )
    )
    native_program = compiler.compile(
        symbolic.program,
        target=target,
        options=compiler_options,
        context=compiler_context,
    )
    native = execution.bind(native_program)
    cold = perf_counter() - before
    if native.artifact is None:
        raise RuntimeError("benchmark requires a persisted native build")
    root = native.artifact.path
    source = native.artifact.file(ArtifactFile.GENERATED_C_SOURCE).parent
    plan = json.loads((source / "units" / "plan.json").read_text())
    samples: list[dict[str, int | float]] = []
    for index, jobs in enumerate((1, 2, 2, 1, 1, 2)):
        log = directory / f"build-{index}-j{jobs}.log"
        started = perf_counter()
        command = [
            "cmake",
            "--build",
            str(root / "build"),
            "--clean-first",
            "--parallel",
            str(jobs),
        ]
        with log.open("w") as stream:
            child = subprocess.Popen(command, stdout=stream, stderr=subprocess.STDOUT)
            _, wait_status, usage = os.wait4(child.pid, 0)
            child.returncode = os.waitstatus_to_exitcode(wait_status)
            if child.returncode != 0:
                raise subprocess.CalledProcessError(child.returncode, command)
        samples.append(
            {
                "jobs": jobs,
                "seconds": perf_counter() - started,
                "largest_child_rss_kib": usage.ru_maxrss,
            }
        )
    point = np.linspace(-0.4, 0.6, width)
    expected = symbolic.continuous_fn(0, [], [], point, symbolic.p.default()).y
    actual = native.continuous_fn(0, [], [], point, native.p.default()).y
    np.testing.assert_allclose(actual, np.asarray(expected).reshape(-1), atol=2e-14)
    result = {
        "cpu_affinity": sorted(os.sched_getaffinity(0)),
        "exclusive_cpu": False,
        "build": "Release/O3; default IPO off; no fast-math",
        "blocks": 8,
        "width": width,
        "block_mode": "sx",
        "cold_compile_seconds": cold,
        "compilation_units": len(plan["sources"]),
        "largest_unit_bytes": max(
            (source / path).stat().st_size for path in plan["sources"]
        ),
        "samples": samples,
        "median_seconds": {
            str(j): statistics.median(s["seconds"] for s in samples if s["jobs"] == j)
            for j in (1, 2)
        },
    }
    (directory / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
