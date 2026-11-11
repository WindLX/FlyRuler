"""分离测量一维直接查表、静态 CSC 预排及其组合，不读取飞机资产。

在根目录运行：uv run --no-sync python
packages/fly_ruler/benchmarks/compilation/linear_preparation.py
--stage matrix --variant model --output build/linear-model。
每次新进程只测一个变体，保持相同 float64 输入、Release/O3 和原节点数。
计量 CasADi 解释求值与独立 C 驱动的热调用；后者不含 Python/native wrapper。
legacy/direct/preordered 是仅用于对照的数学图，不是生产后端开关或旧算子入口。
"""

from __future__ import annotations

import argparse
import json
import os
import re
import resource
import statistics
import subprocess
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
from fly_ruler_core.codegen.casadi.resources import build_linear_interpolant


def legacy_table(name: str, grid: np.ndarray, values: np.ndarray) -> ca.Function:
    """冻结优化前的坐标定位→整数节点读取→外层加权图，供同条件对照。"""
    q = ca.MX.sym("q")
    coordinate = ca.interpolant(
        name + "_axis", "linear", [grid.tolist()], list(range(grid.size))
    )(q)
    index = ca.fmin(ca.fmax(ca.floor(coordinate), 0), grid.size - 2)
    fraction = coordinate - index
    gather = ca.interpolant(
        name + "_nodes",
        "linear",
        [list(range(grid.size))],
        values.reshape(-1).tolist(),
        {"lookup_mode": ["exact"]},
    )
    corners = gather.map(2)(ca.horzcat(index, index + 1))
    result = (1 - fraction) * corners[:, 0] + fraction * corners[:, 1]
    return ca.Function(name, [q], [result], {"never_inline": True, "ad_weight": 0})


def main() -> None:
    """各变体生成相同签名的 C 核，独立进程记录构图/构建/RSS 和原始时序。"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=["table", "matrix"], required=True)
    parser.add_argument(
        "--variant", choices=["legacy", "direct", "preordered", "model"], required=True
    )
    parser.add_argument("--size", type=int, default=680)
    parser.add_argument("--per-row", type=int, default=62)
    parser.add_argument("--samples", type=int, default=50)
    parser.add_argument("--repeats", type=int, default=100)
    parser.add_argument("--graph-only", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.stage == "table" and args.variant == "preordered":
        parser.error("table stage has no matrix layout; use legacy, direct or model")
    if min(args.size, args.per_row, args.samples, args.repeats) < 1:
        parser.error("sizes, samples and repeats must be positive")
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    rng = np.random.default_rng(211)
    n = args.size
    per_row = min(args.per_row, n)
    columns = np.sort(
        np.stack([rng.choice(n, per_row, replace=False) for _ in range(n)]), axis=1
    ).reshape(-1)
    rows = np.repeat(np.arange(n), per_row)
    grid = -1 + 3 * np.linspace(0, 1, 26) ** 1.3
    values = np.sin(grid[:, None] * 0.37 + np.arange(columns.size)[None, :] * 0.17)
    point = np.r_[0.41, np.cos(np.arange(n) * 0.1)]
    cell = np.searchsorted(grid, point[0], side="right") - 1
    weight = (point[0] - grid[cell]) / (grid[cell + 1] - grid[cell])
    coefficients = (1 - weight) * values[cell] + weight * values[cell + 1]
    expected = (
        coefficients
        if args.stage == "table"
        else np.bincount(rows, weights=coefficients * point[1:][columns], minlength=n)
    )
    source_shape = values.shape
    start = perf_counter()
    if args.variant == "model":
        matrices = np.zeros((grid.size, n, n)) if args.stage == "matrix" else None
        if matrices is not None:
            matrices[:, rows, columns] = values

        @fr.block
        def Kernel() -> None:
            z = fr.input("z", point.size)
            if matrices is None:
                table = fr.resource.interpolator("table", [grid], values)
                y = table(z[0])
            else:
                table = fr.resource.matrix_table("table", [grid], matrices, sparse=True)
                y = table(z[0]) @ z[1:]
            fr.output("y", y)

        @fr.system
        def System() -> None:
            z = fr.input("z", point.size)
            block = Kernel("kernel")
            z >> block.z
            fr.export(y=block.y)

        program = compiler.prepare(
            System.build("Root"), settings=ModelSettings(), context=OperationContext()
        )
        model_program = compiler.compile(
            program,
            target=targets.casadi,
            options=CompileOptions(),
            context=OperationContext(),
        )
        model = execution.bind(model_program)
        z = ca.MX.sym("z", point.size)
        result = model.mx.continuous_fn(0, [], [], z, []).y
        function = ca.Function("kernel", [z], [result])
    else:
        preordered = args.variant == "preordered"
        order = np.lexsort((rows, columns))
        table_values = values[:, order] if preordered else values
        if args.variant == "direct":
            table = build_linear_interpolant(
                "table", [grid.tolist()], table_values.T.tolist()
            )
        else:
            table = legacy_table("table", grid, table_values)
        z = ca.MX.sym("z", point.size)
        result = table(z[0])
        if args.stage == "matrix":
            pointers = np.r_[0, np.cumsum(np.bincount(columns, minlength=n))]
            sparsity = ca.Sparsity(n, n, pointers.tolist(), rows[order].tolist())
            result = ca.MX(sparsity, result if preordered else result[order]) @ z[1:]
        function = ca.Function("kernel", [z], [result])
    symbolic_seconds = perf_counter() - start
    np.testing.assert_allclose(
        np.asarray(function(point)).reshape(-1), expected, rtol=2e-11, atol=2e-11
    )
    # 系数重排可融合成稀疏矩阵输出：numel 是 m*n，nnz 才是系数数。
    permutations = 0
    functions = [function, *function.find_functions(-1)]
    for dependency in functions:
        if dependency.class_name() != "MXFunction":
            continue
        for i in range(dependency.n_instructions()):
            instruction = dependency.instruction_MX(i)
            if (
                instruction.op() == ca.OP_GETNONZEROS
                and instruction.nnz() == columns.size
                and instruction.dep(0).nnz() == columns.size
            ):
                permutations += 1
    structure = {
        "runtime_permutations": permutations,
        "linear_interpolants": sum(
            f.class_name() == "LinearInterpolant" for f in functions
        ),
    }
    if args.graph_only:
        (out / "graph.json").write_text(json.dumps(structure, indent=2) + "\n")
        print(json.dumps(structure))
        return
    for _ in range(10):
        function(point)
    casadi_samples = []
    for _ in range(args.samples):
        start = perf_counter()
        function(point)
        casadi_samples.append(perf_counter() - start)
    start = perf_counter()
    generator = ca.CodeGenerator("kernel.c", {"with_header": True})
    generator.add(function)
    generator.generate(str(out) + "/")
    emission_seconds = perf_counter() - start
    # 直接调用生成 C：运行输入、输出和工作区只分配一次，计时中没有 Python 传参。
    inputs = ", ".join(repr(float(x)) for x in point)
    driver = """#include "kernel.h"
#include <chrono>
#include <iomanip>
#include <iostream>
#include <vector>
int main() {
    casadi_int na, nr, ni, nw;
    kernel_work(&na, &nr, &ni, &nw);
    std::vector<const casadi_real*> arg(na);
    std::vector<casadi_real*> res(nr);
    std::vector<casadi_int> iw(ni);
    std::vector<casadi_real> w(nw), output(OUTPUT_SIZE);
    const casadi_real input[] = {INPUT_VALUES};
    arg[0] = input; res[0] = output.data();
    auto invoke = [&]() {
        return kernel(arg.data(), res.data(), iw.data(), w.data(), 0);
    };
    for (int i=0; i<50; ++i) if (invoke()) return 1;
    volatile double observed = 0.;
    std::cout << std::setprecision(17) << "[";
    for (int sample=0; sample<SAMPLES; ++sample) {
        auto start = std::chrono::steady_clock::now();
        for (int i=0; i<REPEATS; ++i) {
            if (invoke()) return 2;
            observed = output[0];
        }
        const auto duration = std::chrono::steady_clock::now()-start;
        const auto elapsed = std::chrono::duration<double>(duration).count()/REPEATS;
        if (sample) std::cout << ",";
        std::cout << elapsed;
    }
    std::cout << "]";
    return observed == output[0] ? 0 : 3;
}
"""
    for key, value in {
        "OUTPUT_SIZE": expected.size,
        "INPUT_VALUES": inputs,
        "SAMPLES": args.samples,
        "REPEATS": args.repeats,
    }.items():
        driver = driver.replace(key, str(value))
    (out / "driver.cpp").write_text(driver)
    (out / "CMakeLists.txt").write_text("""cmake_minimum_required(VERSION 3.20)
project(linear_preparation LANGUAGES C CXX)
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_INTERPROCEDURAL_OPTIMIZATION OFF)
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)
add_library(kernel SHARED kernel.c)
if(UNIX)
  target_link_libraries(kernel PRIVATE m)
endif()
add_executable(driver driver.cpp)
target_link_libraries(driver PRIVATE kernel)
""")
    start = perf_counter()
    commands = [
        [
            "cmake",
            "-S",
            str(out),
            "-B",
            str(out / "build"),
            "-DCMAKE_BUILD_TYPE=Release",
        ],
        [
            "cmake",
            "--build",
            str(out / "build"),
            "--config",
            "Release",
            "--parallel",
            "2",
        ],
    ]
    for index, command in enumerate(commands):
        completed = subprocess.run(command, check=True, capture_output=True, text=True)
        (out / f"cmake-{index}.log").write_text(completed.stdout + completed.stderr)
    build_seconds = perf_counter() - start
    executable = out / "build" / ("driver.exe" if os.name == "nt" else "driver")
    completed = subprocess.run(
        [str(executable)], check=True, capture_output=True, text=True
    )
    c_samples = json.loads(completed.stdout)
    libraries = [
        p
        for p in (out / "build").rglob("*kernel.*")
        if p.suffix in {".so", ".dll", ".dylib"}
    ]
    if len(libraries) != 1:
        raise RuntimeError(f"Expected one compiled kernel, got {libraries}")
    native = ca.external("kernel", str(libraries[0]))
    np.testing.assert_allclose(
        np.asarray(native(point)).reshape(-1), expected, rtol=2e-11, atol=2e-11
    )
    compiled = json.loads((out / "build" / "compile_commands.json").read_text())
    compiler_flags = [item["command"].split(" -o ")[0].split()[1:] for item in compiled]
    c_source = (out / "kernel.c").read_text()
    result = {
        "stage": args.stage,
        "variant": args.variant,
        "size": n,
        "per_row": per_row,
        "table_shape": list(source_shape),
        "nnz": columns.size,
        "dtype": "float64",
        "casadi_version": ca.__version__,
        "numpy_version": np.__version__,
        "affinity": sorted(os.sched_getaffinity(0)),
        "symbolic_seconds": symbolic_seconds,
        "emission_seconds": emission_seconds,
        "build_seconds": build_seconds,
        "compiler_flags": compiler_flags,
        "python_peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "children_peak_rss_kib": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
        "c_bytes": len(c_source.encode()),
        "c_work_reals": native.sz_w(),
        "largest_constant_numbers": max(
            [
                int(n)
                for n in re.findall(r"static const casadi_real \w+\[(\d+)\]", c_source)
            ],
            default=0,
        ),
        **structure,
        "casadi_seconds": casadi_samples,
        "casadi_median_seconds": statistics.median(casadi_samples),
        "c_seconds": c_samples,
        "c_median_seconds": statistics.median(c_samples),
        "c_calls_per_sample": args.repeats,
        "value_oracle": "passed",
    }
    (out / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
