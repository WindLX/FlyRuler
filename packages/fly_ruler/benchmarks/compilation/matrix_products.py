"""固定节点的三种一维 linear 矩阵向量计算，公开种子 221。

从工作区根运行 .venv/bin/python 本文件 --scheme node-products --output 新目录。
用 --storage sparse 覆盖固定结构；三个方案使用完全相同的资源布局和输入。
"""

import argparse
import ctypes
import json
import resource
import subprocess
from pathlib import Path
from time import perf_counter

import casadi as ca
import numpy as np
from fly_ruler_core.codegen.casadi.native_resources import (
    _add_interpolation,
    _build_interpolation,
    _build_linear_matrix_product,
    _NativeResourcePlan,
)
from fly_ruler_core.codegen.casadi.units import _emit_c_units


def main():
    """计量生成 C、O3 编译、工作区与同步热调用，逐值核对独立 NumPy。"""
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--scheme",
        choices=["materialized", "node-products", "row-interpolation"],
        required=True,
    )
    parser.add_argument("--storage", choices=["dense", "sparse"], default="dense")
    parser.add_argument("--rows", type=int, default=680)
    parser.add_argument("--columns", type=int, default=699)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    m, n = args.rows, args.columns
    rng = np.random.default_rng(221)
    grid = np.linspace(-1, 2, 26)
    table = rng.normal(size=(26, m, n))
    plan = _NativeResourcePlan()
    pointers = None
    column_entry = None
    if args.storage == "sparse":
        mask = np.zeros((m, n), dtype=bool)
        for row in mask:
            row[rng.choice(n, min(62, n), replace=False)] = True
        table *= mask
        rows, cols = np.nonzero(mask)
        pointers = np.r_[0, np.cumsum(mask.sum(axis=1))]
        values = table[:, rows, cols]
        offsets = plan.add("A", "row_offsets", pointers[:-1])
        column_entry = plan.add("A", "columns", cols)
    else:
        values = table
        offsets = plan.add("A", "row_offsets", np.arange(m) * n)
    layout = _add_interpolation(plan, "A", [grid], values)
    plan.seal()
    q = ca.MX.sym("q")
    z = ca.MX.sym("z", n)
    if args.scheme == "materialized":
        interpolated = _build_interpolation("table", plan, layout)(q, plan.symbol)
        if pointers is None:
            result = ca.mtimes(z.T, ca.reshape(interpolated, n, m)).T
        else:
            result = ca.vertcat(
                *[
                    ca.dot(
                        interpolated[int(pointers[row]) : int(pointers[row + 1])],
                        z[
                            plan.view(column_entry)[
                                int(pointers[row]) : int(pointers[row + 1])
                            ]
                        ],
                    )
                    for row in range(m)
                ]
            )
        f = ca.Function(
            "matrix_product",
            [q, z, plan.symbol],
            [result],
            {"is_diff_in": [True, True, False]},
        )
    else:
        f = _build_linear_matrix_product(
            "matrix_product",
            plan,
            layout,
            (m, n),
            offsets,
            pointers=pointers,
            columns=column_entry,
            strategy=args.scheme.replace("-", "_"),
        )
    started = perf_counter()
    units = _emit_c_units(
        [f], args.output, resource_abi_version=1, symbol_prefix="probe_"
    )
    generate = perf_counter() - started
    library = args.output / "product.so"
    command = [
        "gcc",
        "-O3",
        "-DNDEBUG",
        "-fPIC",
        "-shared",
        *[str(args.output / p) for p in units.sources],
        "-o",
        str(library),
        "-lm",
    ]
    started = perf_counter()
    subprocess.run(command, check=True, capture_output=True, text=True)
    compile_seconds = perf_counter() - started
    dll = ctypes.CDLL(str(library.resolve()))
    work = dll.probe_matrix_product_work
    sizes = [ctypes.c_longlong() for _ in range(4)]
    assert work(*[ctypes.byref(v) for v in sizes]) == 0
    ptr = ctypes.POINTER(ctypes.c_double)
    arena = plan.array()
    query = np.array([0.41])
    rhs = np.cos(np.arange(n) * 0.1)
    output = np.zeros(m)
    inputs = (ptr * max(3, sizes[0].value))()
    outputs = (ptr * max(1, sizes[1].value))()
    for i, array in enumerate([query, rhs, arena]):
        inputs[i] = array.ctypes.data_as(ptr)
    outputs[0] = output.ctypes.data_as(ptr)
    iw = (ctypes.c_longlong * max(1, sizes[2].value))()
    w = (ctypes.c_double * max(1, sizes[3].value))()
    mem = dll.probe_matrix_product_checkout()
    call = dll.probe_matrix_product
    call.argtypes = [
        ctypes.POINTER(ptr),
        ctypes.POINTER(ptr),
        ctypes.POINTER(ctypes.c_longlong),
        ptr,
        ctypes.c_int,
    ]

    def run():
        status = call(inputs, outputs, iw, w, mem)
        if status != 0:
            raise RuntimeError(f"matrix_product returned {status}")

    for _ in range(100):
        run()
    cell = np.searchsorted(grid, query[0], side="right") - 1
    weight = (query[0] - grid[cell]) / (grid[cell + 1] - grid[cell])
    expected = ((1 - weight) * table[cell] + weight * table[cell + 1]) @ rhs
    np.testing.assert_allclose(output, expected, rtol=2e-11, atol=2e-11)
    samples = []
    for _ in range(30):
        started = perf_counter()
        for _ in range(100):
            run()
        samples.append((perf_counter() - started) / 100)
    dll.probe_matrix_product_release(mem)
    report = {
        "scheme": args.scheme,
        "storage": args.storage,
        "rows": m,
        "columns": n,
        "nodes": 26,
        "seed": 221,
        "dtype": "float64",
        "casadi": ca.__version__,
        "generate_seconds": generate,
        "compile_seconds": compile_seconds,
        "source_bytes": sum((args.output / p).stat().st_size for p in units.sources),
        "library_bytes": library.stat().st_size,
        "resource_bytes": arena.nbytes,
        "work_real_elements": sizes[3].value,
        "process_peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "compile_peak_rss_kib": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
        "value_seconds": samples,
        "max_absolute_error": float(np.max(np.abs(output - expected))),
        "compiler_command": [
            "gcc",
            "-O3",
            "-DNDEBUG",
            "-fPIC",
            "-shared",
            "generated_units",
            "-lm",
        ],
    }
    (args.output / "measurement.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
