"""统一矩阵稀疏/稠密存储的公开合成基准，各调用在新进程/独立目录运行。

在仓库根运行本脚本：
uv run --no-sync python
packages/fly_ruler/benchmarks/compilation/matrix_resources.py
--storage sparse --backend native --output /tmp/matrix-native。
固定26节点、680方阵、每行62项、float64，保留Release/O3。
CPU/GPU由--jax-platform明确选择，不自动切换设备；记录冷构建及同步热调用原始系列。
"""

from __future__ import annotations

import argparse
import json
import os
import resource
import zipfile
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
from fly_ruler_core.artifacts import ArtifactFile
from fly_ruler_core.runtime.jax_config import JaxRuntimePolicy, configure_jax_runtime


def main() -> None:
    """相同输入、输出和节点值比较矩阵的稀疏/稠密存储。"""
    parser = argparse.ArgumentParser()
    parser.add_argument("--storage", choices=["sparse", "dense"], default="sparse")
    parser.add_argument(
        "--backend", choices=["numpy", "casadi", "native", "jax"], required=True
    )
    parser.add_argument("--size", type=int, default=680)
    parser.add_argument("--rows", type=int)
    parser.add_argument("--rhs", type=int, default=1)
    parser.add_argument("--per-row", type=int, default=62)
    parser.add_argument(
        "--workload",
        choices=["interpolation", "product", "rk4-scan"],
        default="interpolation",
    )
    parser.add_argument("--jax-platform", choices=["cpu", "gpu"], default="cpu")
    parser.add_argument(
        "--jax-baseline",
        action="store_true",
        help="独立的稳定 gather/multiply/scatter 基线，仅适用于 JAX sparse",
    )
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.jax_baseline and (args.backend != "jax" or args.storage != "sparse"):
        parser.error("--jax-baseline requires --backend jax --storage sparse")
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    rng = np.random.default_rng(214)
    n = args.size
    m = args.rows if args.rows is not None else n
    if args.workload == "rk4-scan" and (
        args.backend != "jax" or m != n or args.rhs != 1
    ):
        parser.error("rk4-scan requires JAX, a square matrix and one RHS")
    per_row = min(args.per_row, n)
    columns = np.sort(
        np.stack([rng.choice(n, per_row, replace=False) for _ in range(m)]), axis=1
    ).reshape(-1)
    rows = np.repeat(np.arange(m), per_row)
    grid = np.linspace(-1, 2, 26)
    coefficients = np.sin(
        grid[:, None] * 0.37 + np.arange(columns.size)[None, :] * 0.17
    )
    dense = np.zeros((26, m, n))
    dense[:, rows, columns] = coefficients
    u = np.r_[0.41, np.cos(np.arange(n * args.rhs) * 0.1)]
    i = np.searchsorted(grid, u[0], side="right") - 1
    alpha = (u[0] - grid[i]) / (grid[i + 1] - grid[i])
    right = u[1:] if args.rhs == 1 else u[1:].reshape(n, args.rhs)
    expected = (((1 - alpha) * dense[i] + alpha * dense[i + 1]) @ right).reshape(-1)

    @fr.block
    def B() -> None:
        z = fr.input("z", u.size)
        rhs = z[1:] if args.rhs == 1 else fr.math.reshape(z[1:], (n, args.rhs))
        if args.workload == "product":
            matrix = fr.math.matrix(
                (1 - alpha) * dense[i] + alpha * dense[i + 1],
                sparse=args.storage == "sparse",
            )
        else:
            table = fr.resource.matrix_table(
                "A", [grid], dense, sparse=args.storage == "sparse"
            )
            matrix = table(z[0])
        y = matrix @ rhs
        fr.output("y", y)

    @fr.system
    def S() -> None:
        z = fr.input("z", u.size)
        b = B("matrix")
        z >> b.z
        fr.export(y=b.y)

    started = perf_counter()
    source = S.build("Root")
    declaration = perf_counter() - started
    compiler_settings = ModelSettings()
    compiler_options = CompileOptions()
    compiler_context = OperationContext(store=out / "cache")
    if args.backend == "jax":
        # 本基准的 GPU 目标是 NVIDIA；JAX 的 gpu 别名还会强制探测 ROCm。
        if args.jax_platform == "gpu":
            os.environ["JAX_PLATFORMS"] = "cuda"
        configure_jax_runtime(
            JaxRuntimePolicy(
                enable_x64=True,
                platforms=("cpu",) if args.jax_platform == "cpu" else None,
                preallocate=False,
            )
        )
    target = {
        "numpy": targets.numpy,
        "casadi": targets.casadi,
        "native": targets.casadi,
        "jax": targets.jax,
    }[args.backend]
    started = perf_counter()
    program = compiler.prepare(
        source, settings=compiler_settings, context=compiler_context
    )
    model_program = compiler.compile(
        program, target=target, options=compiler_options, context=compiler_context
    )
    model = execution.bind(model_program)
    compile_seconds = perf_counter() - started
    native_seconds = None
    if args.backend == "native":
        started = perf_counter()
        model_program = compiler.compile(
            model.program,
            target=targets.NativeTarget(),
            options=compiler_options,
            context=compiler_context,
        )
        model = execution.bind(model_program)
        native_seconds = perf_counter() - started
    x, xd, p = model.x.build(), model.xd.build(), model.p.build()
    device = None
    jit_seconds = None
    if args.backend == "jax":
        import jax
        import jax.numpy as jnp

        if args.jax_platform == "gpu":
            assert jax.default_backend() == "gpu", jax.devices()
        point = jnp.asarray(u)
        x = jnp.asarray(x)
        xd = jnp.asarray(xd)
        p = jnp.asarray(p)
        product = jax.jit(lambda z: model.continuous_fn(0.0, x, xd, z, p).y)
        if args.jax_baseline:
            # 对照原稳定原语路线，不调用模型生成器或已删除的 CSR 公共接口。
            knots = jnp.asarray(grid)
            samples = jnp.asarray(coefficients)
            row_indices = jnp.asarray(rows)
            col_indices = jnp.asarray(columns)
            fixed = jnp.asarray(
                (1 - alpha) * coefficients[i] + alpha * coefficients[i + 1]
            )

            def stable_product(z):
                if args.workload == "product":
                    values = fixed
                else:
                    cell = jnp.clip(
                        jnp.searchsorted(knots, z[0], side="right") - 1, 0, 24
                    )
                    weight = (z[0] - knots[cell]) / (knots[cell + 1] - knots[cell])
                    values = (1 - weight) * samples[cell] + weight * samples[cell + 1]
                rhs = z[1:] if args.rhs == 1 else z[1:].reshape(n, args.rhs)
                if args.rhs == 1:
                    return (
                        jnp.zeros(m, dtype=z.dtype)
                        .at[row_indices]
                        .add(values * rhs[col_indices])
                    )
                return (
                    jnp.zeros((m, args.rhs), dtype=z.dtype)
                    .at[row_indices]
                    .add(values[:, None] * rhs[col_indices])
                    .reshape(-1)
                )

            product = jax.jit(stable_product)
        if args.workload == "rk4-scan":
            # Synthetic dynamics: dz/dt=A(q)z/n, fixed q, 32 RK4 steps.
            # This measures composed execution, not a downstream aircraft model.
            def integrate(initial):
                q = initial[:1]

                def flow(state):
                    return product(jnp.concatenate([q, state])) / n

                def step(state, _):
                    k1 = flow(state)
                    k2 = flow(state + 0.005 * k1)
                    k3 = flow(state + 0.005 * k2)
                    k4 = flow(state + 0.01 * k3)
                    updated = state + (0.01 / 6) * (k1 + 2 * k2 + 2 * k3 + k4)
                    return updated, updated

                return jax.lax.scan(step, initial[1:], None, length=32)[1]

            f = jax.jit(integrate)
        else:
            f = product
        started = perf_counter()
        f(point).block_until_ready()
        jit_seconds = perf_counter() - started
        device = str(jax.devices()[0])

        def value():
            return f(point).block_until_ready()

        directions = jnp.asarray(
            np.cos(np.arange(4)[:, None] + np.arange(u.size)[None, :] * 0.13)
        )

        def directional(z):
            _, push = jax.linearize(f, z)
            return jax.vmap(push)(directions)

        differentiated = jax.jit(directional)
        started = perf_counter()
        differentiated(point).block_until_ready()
        ad_compile_seconds = perf_counter() - started

        def derivative():
            return differentiated(point).block_until_ready()
    else:

        def value():
            return model.continuous_fn(0.0, x, xd, u, p).y

        derivative = None
        ad_compile_seconds = None
    for _ in range(5):
        actual = value()
    if args.workload == "rk4-scan":
        matrix = ((1 - alpha) * dense[i] + alpha * dense[i + 1]) / n
        state = right.copy()
        trajectory = []
        for _ in range(32):
            k1 = matrix @ state
            k2 = matrix @ (state + 0.005 * k1)
            k3 = matrix @ (state + 0.005 * k2)
            k4 = matrix @ (state + 0.01 * k3)
            state = state + (0.01 / 6) * (k1 + 2 * k2 + 2 * k3 + k4)
            trajectory.append(state)
        expected = np.asarray(trajectory).reshape(-1)
    np.testing.assert_allclose(
        model.to_numpy(actual).reshape(-1), expected, rtol=2e-11, atol=2e-11
    )
    ad_max_absolute_error = None
    if args.backend == "jax":
        # 大规模 AD 用独立 dense NumPy 中心差分核对，避开同一稀疏图自证。
        def dense_value(z):
            cell = int(np.clip(np.searchsorted(grid, z[0], side="right") - 1, 0, 24))
            weight = (z[0] - grid[cell]) / (grid[cell + 1] - grid[cell])
            matrix = (
                (1 - alpha) * dense[i] + alpha * dense[i + 1]
                if args.workload == "product"
                else (1 - weight) * dense[cell] + weight * dense[cell + 1]
            )
            rhs = z[1:] if args.rhs == 1 else z[1:].reshape(n, args.rhs)
            if args.workload != "rk4-scan":
                return (matrix @ rhs).reshape(-1)
            matrix = matrix / n
            trajectory = []
            for _ in range(32):
                k1 = matrix @ rhs
                k2 = matrix @ (rhs + 0.005 * k1)
                k3 = matrix @ (rhs + 0.005 * k2)
                k4 = matrix @ (rhs + 0.01 * k3)
                rhs = rhs + (0.01 / 6) * (k1 + 2 * k2 + 2 * k3 + k4)
                trajectory.append(rhs)
            return np.asarray(trajectory)

        epsilon = 1e-5
        finite_difference = np.stack(
            [
                (
                    dense_value(u + epsilon * direction)
                    - dense_value(u - epsilon * direction)
                )
                / (2 * epsilon)
                for direction in np.asarray(directions)
            ]
        )
        actual_derivative = np.asarray(derivative())
        np.testing.assert_allclose(
            actual_derivative, finite_difference, rtol=2e-6, atol=2e-7
        )
        ad_max_absolute_error = float(
            np.max(np.abs(actual_derivative - finite_difference))
        )
    times = []
    ad_times = []
    for _ in range(30):
        started = perf_counter()
        value()
        times.append(perf_counter() - started)
        if derivative is not None:
            started = perf_counter()
            derivative()
            ad_times.append(perf_counter() - started)
    c_bytes = 0
    c_units = {}
    if model.artifact is not None and args.backend == "native":
        c_bytes = model.artifact.file(ArtifactFile.GENERATED_C_SOURCE).stat().st_size
        with zipfile.ZipFile(
            model.artifact.file(ArtifactFile.GENERATED_C_UNITS)
        ) as bundle:
            c_units = {
                item.filename: item.file_size
                for item in bundle.infolist()
                if item.filename.endswith(".c")
            }
    arrays = []
    for path in (out / "cache").rglob("assets.npz"):
        with np.load(path, allow_pickle=False) as archive:
            arrays.extend(
                [list(archive[key].shape), archive[key].nbytes] for key in archive.files
            )
    result = {
        "storage": args.storage,
        "implementation": "stable-reference" if args.jax_baseline else "model",
        "backend": args.backend,
        "workload": args.workload,
        "size": n,
        "rows": m,
        "rhs": args.rhs,
        "grid_nodes": 0 if args.workload == "product" else 26,
        "nnz": int(columns.size),
        "dtype": "float64",
        "casadi_version": ca.__version__,
        "numpy_version": np.__version__,
        "device": device,
        "jax_version": jax.__version__ if args.backend == "jax" else None,
        "jax_platform": args.jax_platform if args.backend == "jax" else None,
        "ad_max_absolute_error": ad_max_absolute_error,
        "cpu_affinity": sorted(os.sched_getaffinity(0)),
        "declaration_seconds": declaration,
        "compile_seconds": compile_seconds,
        "native_seconds": native_seconds,
        "jit_seconds": jit_seconds,
        "ad_compile_seconds": ad_compile_seconds,
        "value_seconds": times,
        "four_direction_seconds": ad_times,
        "generated_python_bytes": model.artifact.file(ArtifactFile.BACKEND_SOURCE)
        .stat()
        .st_size,
        "combined_entry_bytes": c_bytes,
        "generated_c_bytes": sum(c_units.values()),
        "c_unit_bytes": c_units,
        "assets_shapes_and_bytes": arrays,
        "process_peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "max_child_peak_rss_kib": resource.getrusage(
            resource.RUSAGE_CHILDREN
        ).ru_maxrss,
    }
    (out / "measurement.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
