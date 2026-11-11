"""公开合成的 MX/线性表/稀疏乘积规模复现，不读取飞机资产。

分别用待测环境执行本脚本；sparse 用统一矩阵表声明，存储布局由编译器决定。
例如：uv run --no-sync python packages/fly_ruler/benchmarks/compilation/hybrid.py
--case sparse --output build/hybrid-sparse。编译保持默认 Release/O3，无 fast-math。
"""

from __future__ import annotations

import argparse
import json
import os
import re
import resource
import statistics
from pathlib import Path
from time import perf_counter

import casadi as ca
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
from fly_ruler_core import runtime as rt


def main() -> None:
    """分开记录声明、符号构图、native 冷构建和预热后的求值。"""
    parser = argparse.ArgumentParser()
    parser.add_argument("--case", choices=("matrix", "linear", "sparse"), required=True)
    parser.add_argument("--channels", type=int, default=32768)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--graph-only", action="store_true")
    args = parser.parse_args()
    directory = args.output.resolve()
    directory.mkdir(parents=True, exist_ok=True)
    grid = np.linspace(-1, 2, 26)
    if args.case == "matrix":
        rows, cols = 56, 544
        matrix = np.sin(np.arange(rows * cols).reshape(rows, cols) * 0.13) / cols
        query = np.cos(np.arange(cols) * 0.17)
        expected = matrix @ query
        input_size = cols
        data = np.zeros(0)
    else:
        cols = 680
        # 每行固定 48 个不同列，不把小值或恰好零值删除。
        per_row = 48
        columns = np.sort(
            (np.arange(cols)[:, None] + np.arange(per_row)[None, :] * 7) % cols, axis=1
        ).reshape(-1)
        channels = args.channels if args.case == "linear" else columns.size
        data = np.sin(grid[:, None] * 0.37 + np.arange(channels)[None, :] * 0.17)
        point = 0.41
        index = int(np.searchsorted(grid, point, side="right") - 1)
        alpha = (point - grid[index]) / (grid[index + 1] - grid[index])
        interpolated = (1 - alpha) * data[index] + alpha * data[index + 1]
        query = (
            np.array([point])
            if args.case == "linear"
            else np.r_[point, np.cos(np.arange(cols) * 0.1)]
        )
        expected = (
            interpolated
            if args.case == "linear"
            else np.sum(
                interpolated.reshape(cols, per_row)
                * query[1:][columns].reshape(cols, per_row),
                axis=1,
            )
        )
        input_size = query.size

    @fr.block
    def Kernel() -> None:
        u = fr.input("u", input_size)
        if args.case == "matrix":
            a = fr.param("matrix", default=matrix)
            result = a @ u
        elif args.case == "sparse":
            matrices = np.zeros((grid.size, cols, cols))
            matrices[:, np.repeat(np.arange(cols), per_row), columns] = data
            table = fr.resource.matrix_table("table", [grid], matrices, sparse=True)
            result = table(u[0]) @ u[1:]
        else:
            table = fr.resource.interpolator("table", [grid], data)
            result = table(u[0])
        fr.output("y", result)

    @fr.system
    def System() -> None:
        u = fr.input("u", input_size)
        kernel = Kernel("kernel")
        u >> kernel.u
        fr.export(y=kernel.y)

    started = perf_counter()
    source = System.build("Root")
    declared = perf_counter()
    compiler_settings = ModelSettings()
    compiler_options = CompileOptions()
    compiler_context = OperationContext()
    program = compiler.prepare(
        source, settings=compiler_settings, context=compiler_context
    )
    model_program = compiler.compile(
        program,
        target=targets.casadi,
        options=compiler_options,
        context=compiler_context,
    )
    model = execution.bind(model_program)
    traced = perf_counter()
    if not isinstance(model, rt.CasadiModel):
        raise TypeError("expected a CasADi model")
    native = (
        None
        if args.graph_only
        else execution.bind(
            compiler.compile(
                model.program,
                target=targets.NativeTarget(),
                options=compiler_options,
                context=compiler_context,
            )
        )
    )
    built = perf_counter()
    candidate = model if native is None else native
    inputs = (
        0.0,
        candidate.x.build(),
        candidate.xd.build(),
        query,
        candidate.p.default(),
    )
    for _ in range(5):
        actual = candidate.continuous_fn(*inputs).y
    np.testing.assert_allclose(
        candidate.to_numpy(actual).reshape(-1), expected, rtol=2e-11, atol=1e-12
    )
    samples = []
    for _ in range(100):
        before = perf_counter()
        candidate.continuous_fn(*inputs)
        samples.append(perf_counter() - before)
    generator = ca.CodeGenerator("functions.c")
    for fn in (
        model.function_set.continuous,
        model.function_set.constrain,
        model.function_set.discrete,
        model.function_set.flow,
    ):
        if fn is not None:
            generator.add(fn)
    generator.generate(str(directory) + "/")
    c = (directory / "functions.c").read_text()
    bodies = re.findall(
        r"^[^\n;{}]*\b\w+\([^;{}]*\)\s*\{.*?^}", c, re.MULTILINE | re.DOTALL
    )
    workspace = re.search(
        r"int continuous_fn_work\([^{}]+\{.*?\*sz_w = (\d+);", c, re.DOTALL
    )
    result = {
        "native_stages": {
            event.stage: event.elapsed_seconds
            for event in native.compilation_report.events
            if event.elapsed_seconds is not None
        }
        if native is not None and native.compilation_report is not None
        else {},
        "case": args.case,
        "package_path": fr.__file__,
        "casadi": ca.__version__,
        "cpu_affinity": sorted(os.sched_getaffinity(0)),
        "declaration_seconds": declared - started,
        "symbolic_compile_seconds": traced - declared,
        "native_build_seconds": None if native is None else built - traced,
        "cold_compile_seconds": built - declared,
        "python_peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "largest_child_peak_rss_kib": resource.getrusage(
            resource.RUSAGE_CHILDREN
        ).ru_maxrss,
        "original_table_numbers": int(data.size),
        "original_table_bytes": int(data.nbytes),
        "largest_constant_numbers": max(
            (int(n) for n in re.findall(r"static const casadi_real \w+\[(\d+)\]", c)),
            default=0,
        ),
        "continuous_work_reals": int(workspace.group(1)) if workspace else None,
        "c_bytes": len(c.encode()),
        "c_lines": len(c.splitlines()),
        "largest_function_lines": max((len(b.splitlines()) for b in bodies), default=0),
        "steady_seconds_median": statistics.median(samples),
        "steady_seconds_series": samples,
        "steady_backend": "casadi" if native is None else "native",
        "maximum_value_error": float(
            np.max(np.abs(candidate.to_numpy(actual).reshape(-1) - expected))
        ),
        "compiler_options": "Release/O3; no fast-math",
    }
    (directory / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    print(
        json.dumps(
            {
                k: v
                for k, v in result.items()
                if not k.endswith("series") and k != "cpu_affinity"
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
