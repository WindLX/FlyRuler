"""比较真实 GTM、Aero 导数及规则大表的 linear/cubic 成本。

运行：uv run --no-sync python packages/fly_ruler/scripts/benchmark_cubic.py
--case gtm --method cubic --target native --output build/cubic/gtm-cubic.json。
每组用独立进程和产物目录，记录冷编译、热调用、轨迹及进程/编译器峰值内存。
JAX 显式使用 --target jax --platform cpu|gpu --precision float32|float64。
"""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import os
import platform
import resource
from collections.abc import Callable
from pathlib import Path
from statistics import median
from time import perf_counter
from typing import Literal, cast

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
from fly_ruler_core.model.declaration import ModelDeclaration
from fly_ruler_core.runtime.functions import DiscreteResult
from fly_ruler_core.runtime.jax_config import JaxRuntimePolicy, configure_jax_runtime
from fr_gtm import GTMConfig, GTMSystem
from fr_gtm.components.aero import Aero

type JaxRolloutResult = tuple[
    tuple[rt.JaxArray, rt.JaxArray], tuple[rt.JaxArray, rt.JaxArray]
]


def table_system(method: str, dimension: int) -> ModelDeclaration:
    """构造含表值及公开 Jacobian 的三输出测试系统。"""
    sizes = (32, 27, 4, 6)[:dimension]
    grids = [np.linspace(0.0, 1.0, n) ** 1.15 for n in sizes]
    mesh = np.stack(np.meshgrid(*grids, indexing="ij"), axis=-1)
    values = np.stack(
        [
            np.sin(mesh[..., 0] + 2 * mesh[..., 1]) + np.prod(mesh, axis=-1),
            np.sum(mesh**3, axis=-1) + np.prod(mesh, axis=-1),
            1 + np.prod(mesh, axis=-1),
        ],
        axis=-1,
    )

    @fr.block
    def Table() -> None:
        q = fr.input("q", dimension)
        table = fr.resource.interpolator("table", grids, values, method=method, n_out=3)
        fr.output("value", table(*[q[i] for i in range(dimension)]))

    @fr.system
    def System() -> None:
        q = fr.input("query", dimension)
        table = Table("table")
        q >> table.q
        fr.export(value=table.value, gain=fr.jacobian(output=table.value, wrt=table.q))

    return System.build("Root")


def aero_system(cfg: GTMConfig) -> ModelDeclaration:
    """用真实 Aero 组合求气动力/力矩对舵面的效能。"""

    @fr.system
    def System() -> None:
        q = fr.input("query", 6)
        aero = Aero("aero", cfg.aero)
        q[:3] >> aero.velocity
        q[3:] >> aero.surfaces
        fr.math.vector([1000.0]) >> aero.altitude
        fr.math.vector([0.02, 0.03, 0.04]) >> aero.omega_body
        fr.math.vector([0.0, 0.0, 0.0]) >> aero.wind_uvw
        fr.math.vector([0.0, 0.0, 0.0]) >> aero.wind_omega
        loads = fr.math.concatenate([aero.force, aero.moment])
        gain = fr.math.concatenate(
            [
                fr.jacobian(output=aero.force, wrt=aero.surfaces),
                fr.jacobian(output=aero.moment, wrt=aero.surfaces),
            ]
        )
        fr.export(value=loads, gain=gain)

    return System.build("Root")


def measure[ArrayT](
    model: rt.RuntimeInstance[ArrayT],
    cfg: GTMConfig,
    case: str,
    iterations: int,
    steps: int,
    query: rt.NumpyArray,
) -> dict[str, object]:
    """固定输入热调用与实际连续轨迹分别计时，排除记录器 I/O。"""
    x = (
        model.x.build(
            {
                "Root.eom::pos_ned": [0.0, 0.0, -1000.0],
                "Root.eom::vel_body": [100.0, 0.0, 0.0],
                "Root.eom::quat": [1.0, 0.0, 0.0, 0.0],
                "Root.engine::lag_state": cfg.engine.lag.trim_state(40.0),
            }
        )
        if case == "gtm"
        else model.x.build()
    )
    xd = model.xd.build()
    u = (
        model.u.build({"Root::u": [0.0, 0.0, 0.0, 40.0]})
        if case == "gtm"
        else model.u.build({"Root::query": query})
    )
    p = model.p.default()
    function = model.discrete_fn if case == "gtm" else model.continuous_fn
    for _ in range(10):
        function(0.0, x, xd, u, p)
    samples = []
    for _ in range(5):
        started = perf_counter()
        for _ in range(iterations):
            function(0.0, x, xd, u, p)
        samples.append((perf_counter() - started) / iterations)
    result: dict[str, object] = {
        "hot_call_s": median(samples),
        "hot_samples_s": samples,
    }
    if case == "gtm":
        started = perf_counter()
        for step in range(steps):
            x, xd, _, _ = model.discrete_fn(step * 0.01, x, xd, u, p)
        result["trajectory_s"] = perf_counter() - started
        final = model.to_numpy(x).reshape(-1)
        if not np.all(np.isfinite(final)):
            raise ValueError("GTM trajectory produced nonfinite states")
        result["final_state"] = final.tolist()
    return result


def measure_jax_rollout(
    model: rt.RuntimeInstance[rt.JaxArray],
    cfg: GTMConfig,
    iterations: int,
    steps: int,
) -> dict[str, object]:
    """对照逐步主机同步与设备内 scan，保留每步全部输出与 effects。"""
    import jax
    import jax.numpy as jnp

    x = model.x.build(
        {
            "Root.eom::pos_ned": [0.0, 0.0, -1000.0],
            "Root.eom::vel_body": [100.0, 0.0, 0.0],
            "Root.eom::quat": [1.0, 0.0, 0.0, 0.0],
            "Root.engine::lag_state": cfg.engine.lag.trim_state(40.0),
        }
    )
    xd = model.xd.build()
    u = model.u.build({"Root::u": [0.0, 0.0, 0.0, 40.0]})
    p = model.p.default()
    step_fn = jax.jit(model.discrete_fn)
    wait_step = cast(
        Callable[[DiscreteResult[rt.JaxArray]], DiscreteResult[rt.JaxArray]],
        jax.block_until_ready,
    )
    wait_rollout = cast(
        Callable[[JaxRolloutResult], JaxRolloutResult], jax.block_until_ready
    )

    @jax.jit
    def rollout(
        initial: tuple[rt.JaxArray, rt.JaxArray],
    ) -> tuple[
        tuple[rt.JaxArray, rt.JaxArray],
        tuple[rt.JaxArray, rt.JaxArray],
    ]:
        def advance(
            carry: tuple[rt.JaxArray, rt.JaxArray], time: rt.JaxArray
        ) -> tuple[
            tuple[rt.JaxArray, rt.JaxArray],
            tuple[rt.JaxArray, rt.JaxArray],
        ]:
            state, discrete = carry
            result = step_fn(time, state, discrete, u, p)
            return (result.x_next, result.xd_next), (result.y, result.effects)

        return cast(
            tuple[
                tuple[rt.JaxArray, rt.JaxArray],
                tuple[rt.JaxArray, rt.JaxArray],
            ],
            jax.lax.scan(advance, initial, jnp.arange(steps, dtype=x.dtype) * 0.01),
        )

    started = perf_counter()
    device_result = wait_rollout(rollout((x, xd)))
    first = perf_counter() - started
    reference_x, reference_xd = x, xd
    reference_y: list[rt.JaxArray] = []
    reference_effects: list[rt.JaxArray] = []
    for index in range(steps):
        result = wait_step(
            step_fn(
                jnp.asarray(index * 0.01, dtype=x.dtype),
                reference_x,
                reference_xd,
                u,
                p,
            )
        )
        reference_x, reference_xd = result.x_next, result.xd_next
        reference_y.append(result.y)
        reference_effects.append(result.effects)
    tolerance = 1e-9 if x.dtype == jnp.float64 else 5e-5
    np.testing.assert_allclose(
        device_result[0][0], reference_x, rtol=tolerance, atol=tolerance
    )
    np.testing.assert_allclose(
        device_result[1][0], jnp.stack(reference_y), rtol=tolerance, atol=tolerance
    )
    np.testing.assert_allclose(
        device_result[1][1],
        jnp.stack(reference_effects),
        rtol=tolerance,
        atol=tolerance,
    )
    samples: dict[str, list[float]] = {"host_sync": [], "device_scan": []}
    for _ in range(10):
        wait_rollout(rollout((x, xd)))
    for _ in range(5):
        started = perf_counter()
        for _ in range(iterations):
            state, discrete = x, xd
            for index in range(steps):
                result = wait_step(
                    step_fn(
                        jnp.asarray(index * 0.01, dtype=x.dtype), state, discrete, u, p
                    )
                )
                state, discrete = result.x_next, result.xd_next
        samples["host_sync"].append((perf_counter() - started) / iterations)
        started = perf_counter()
        for _ in range(iterations):
            wait_rollout(rollout((x, xd)))
        samples["device_scan"].append((perf_counter() - started) / iterations)
    final = np.asarray(device_result[0][0]).reshape(-1)
    if not np.all(np.isfinite(final)):
        raise ValueError("GTM JAX rollout produced nonfinite states")
    return {
        "steps": steps,
        "rollout_first_call_s": first,
        "host_sync_rollout_s": median(samples["host_sync"]),
        "device_scan_rollout_s": median(samples["device_scan"]),
        "host_sync_samples_s": samples["host_sync"],
        "device_scan_samples_s": samples["device_scan"],
        "final_state": final.tolist(),
        "all_step_outputs_verified": True,
        "device": str(x.device),
        "jax_version": jax.__version__,
    }


def main() -> None:
    """运行一组独立进程基准并保存 JSON。"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", choices=["gtm", "aero", "table"], default="gtm")
    parser.add_argument("--method", choices=["linear", "cubic"], default="linear")
    parser.add_argument(
        "--target", choices=["casadi", "native", "jax"], default="native"
    )
    parser.add_argument("--platform", choices=["cpu", "gpu"], default="cpu")
    parser.add_argument(
        "--distribution", choices=["clustered", "uniform"], default="clustered"
    )
    parser.add_argument("--batch-order", choices=["input", "cell"], default="input")
    parser.add_argument(
        "--precision", choices=["float32", "float64"], default="float64"
    )
    parser.add_argument("--dimension", type=int, choices=[3, 4], default=4)
    parser.add_argument("--batch", type=int, default=256)
    parser.add_argument("--iterations", type=int, default=1000)
    parser.add_argument("--steps", type=int, default=100)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.batch < 1 or args.iterations < 1 or args.steps < 1:
        parser.error("batch, iterations and steps must be positive")
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    cfg = GTMConfig.fullscale()
    cfg.aero.interpolation_method = cast(Literal["linear", "cubic"], args.method)
    started = perf_counter()
    builder = (
        GTMSystem.build("Root", cfg)
        if args.case == "gtm"
        else aero_system(cfg)
        if args.case == "aero"
        else table_system(str(args.method), int(args.dimension))
    )
    result: dict[str, object] = {
        "case": str(args.case),
        "method": str(args.method),
        "target": str(args.target),
        "build_s": perf_counter() - started,
        "platform": platform.platform(),
        "python_version": platform.python_version(),
        "cpu_affinity": sorted(os.sched_getaffinity(0)),
        "casadi_version": importlib.metadata.version("casadi"),
    }
    query: rt.NumpyArray = np.asarray(
        np.array([99.0, 3.0, 8.0, 2.31, 0.4, 0.3])
        if args.case == "aero"
        else np.arange(int(args.dimension)) * 0.1 + 0.31,
        dtype=np.float64,
    )
    compiler_settings = ModelSettings(integrator="rk4", dt=0.01)
    compiler_options = CompileOptions()
    compiler_context = OperationContext(
        store=output.parent / (output.stem + "-artifacts"), cache="refresh"
    )
    started = perf_counter()
    if args.target == "jax":
        configure_jax_runtime(
            JaxRuntimePolicy(
                platforms=("cpu",) if args.platform == "cpu" else None,
                enable_x64=args.precision == "float64",
                preallocate=False,
            )
        )
        import jax
        import jax.numpy as jnp

        if args.platform == "gpu":
            cast(Callable[[str, object], None], jax.config.update)(
                "jax_default_device", jax.devices("gpu")[0]
            )

        program = compiler.prepare(
            builder, settings=compiler_settings, context=compiler_context
        )
        model_program = compiler.compile(
            program,
            target=targets.jax,
            options=compiler_options,
            context=compiler_context,
        )
        model = execution.bind(model_program)
        result["cold_compile_s"] = perf_counter() - started
        if args.case == "gtm":
            result.update(
                measure_jax_rollout(model, cfg, int(args.iterations), int(args.steps))
            )
            result["precision"] = str(args.precision)
            output.write_text(json.dumps(result, indent=2) + "\n")
            print(json.dumps(result, indent=2), flush=True)
            return
        e = jnp.zeros(0)
        parameters = model.p.default()

        def evaluate(q: rt.JaxArray) -> rt.JaxArray:
            named = model.y.read(
                model.continuous_fn(0.0, e, e, q, parameters).y, by="path"
            )
            return named["Root::gain"]

        rng = np.random.default_rng(7)
        host_points = (
            rng.uniform(0.0, 1.0, (int(args.batch), query.size))
            if args.distribution == "uniform"
            else query[None, :]
            + rng.uniform(-0.05, 0.05, (int(args.batch), query.size))
        )
        order = np.arange(int(args.batch))
        ordering_started = perf_counter()
        if args.batch_order == "cell":
            grids = [
                np.linspace(0.0, 1.0, n) ** 1.15
                for n in (32, 27, 4, 6)[: int(args.dimension)]
            ]
            cells = [
                np.searchsorted(g, host_points[:, d], side="right")
                for d, g in enumerate(grids)
            ]
            order = np.lexsort(tuple(reversed(cells)))
        ordering_host_s = perf_counter() - ordering_started
        points = jnp.asarray(host_points[order])
        direction = jnp.ones(query.size)
        evaluate_batch = jax.jit(
            jax.vmap(lambda q: jax.jvp(evaluate, (q,), (direction,)))
        )
        wait_batch = cast(
            Callable[
                [tuple[rt.JaxArray, rt.JaxArray]],
                tuple[rt.JaxArray, rt.JaxArray],
            ],
            jax.block_until_ready,
        )
        started = perf_counter()
        wait_batch(evaluate_batch(points))
        result["jax_first_call_s"] = perf_counter() - started
        for _ in range(10):
            wait_batch(evaluate_batch(points))
        if args.batch_order == "cell":
            original = wait_batch(evaluate_batch(jnp.asarray(host_points)))
            ordered = wait_batch(evaluate_batch(points))
            tolerance = 1e-9 if args.precision == "float64" else 5e-5
            for a, b in zip(original, ordered, strict=True):
                np.testing.assert_allclose(
                    np.asarray(a)[order], np.asarray(b), rtol=tolerance, atol=tolerance
                )
        times = []
        for _ in range(5):
            started = perf_counter()
            for _ in range(int(args.iterations)):
                wait_batch(evaluate_batch(points))
            times.append((perf_counter() - started) / int(args.iterations))
        result.update(
            hot_batch_s=median(times),
            hot_batch_samples_s=times,
            hot_per_row_s=median(times) / int(args.batch),
            batch=int(args.batch),
            precision=str(args.precision),
            jax_version=jax.__version__,
            device=str(points.device),
            distribution=str(args.distribution),
            batch_order=str(args.batch_order),
            ordering_outside_timing=True,
            ordering_host_s=ordering_host_s,
        )
        if args.batch_order == "cell":
            original_points = jnp.asarray(host_points)
            samples_by_order: list[list[float]] = [[], []]
            for query_batch in (original_points, points):
                for _ in range(10):
                    wait_batch(evaluate_batch(query_batch))
            for group in range(5):
                for index in (0, 1) if group % 2 == 0 else (1, 0):
                    query_batch = original_points if index == 0 else points
                    started = perf_counter()
                    for _ in range(int(args.iterations)):
                        wait_batch(evaluate_batch(query_batch))
                    samples_by_order[index].append(
                        (perf_counter() - started) / int(args.iterations)
                    )
            inverse = jnp.asarray(np.argsort(order))

            def restore_order(
                batch: tuple[rt.JaxArray, rt.JaxArray],
            ) -> tuple[rt.JaxArray, rt.JaxArray]:
                return batch[0][inverse], batch[1][inverse]

            scatter = jax.jit(restore_order)
            sorted_result = wait_batch(evaluate_batch(points))
            wait_batch(scatter(sorted_result))
            scatter_samples = []
            for _ in range(5):
                started = perf_counter()
                for _ in range(int(args.iterations)):
                    wait_batch(scatter(sorted_result))
                scatter_samples.append(
                    (perf_counter() - started) / int(args.iterations)
                )
            result["ordering_comparison"] = {
                "input_s": median(samples_by_order[0]),
                "cell_s": median(samples_by_order[1]),
                "input_samples_s": samples_by_order[0],
                "cell_samples_s": samples_by_order[1],
                "restore_order_s": median(scatter_samples),
                "restore_order_samples_s": scatter_samples,
                "host_sort_s": ordering_host_s,
                "outputs_verified": True,
            }
        result["gain"] = np.asarray(
            jax.device_get(evaluate(jnp.asarray(query)))
        ).tolist()
        result["gain_jvp"] = np.asarray(
            jax.device_get(jax.jvp(evaluate, (jnp.asarray(query),), (direction,))[1])
        ).tolist()

        def value(q: rt.JaxArray) -> rt.JaxArray:
            return model.y.read(
                model.continuous_fn(0.0, e, e, q, parameters).y, by="path"
            )["Root::value"]

        # 独立于热调用计时，记录完整二阶导数用于 FP32/FP64 对照。
        probes = [query]
        if args.case == "table":
            grids = [
                np.linspace(0.0, 1.0, n) ** 1.15
                for n in (32, 27, 4, 6)[: int(args.dimension)]
            ]
            probes.extend(
                [
                    np.asarray([grid[2] for grid in grids]),
                    np.asarray([-0.1, 1.1, -0.1, 1.1][: int(args.dimension)]),
                ]
            )
        accuracy = jax.jit(
            jax.vmap(lambda q: (value(q), evaluate(q), jax.jacfwd(evaluate)(q)))
        )(jnp.asarray(np.stack(probes)))
        result["accuracy_points"] = np.stack(probes).tolist()
        for name, array in zip(
            ("values", "gradients", "hessians"), accuracy, strict=True
        ):
            result[name] = np.asarray(jax.device_get(array)).tolist()
        memory_stats = jax.devices(str(args.platform))[0].memory_stats()
        if memory_stats is not None:
            result["device_memory_stats"] = memory_stats
    else:
        program = compiler.prepare(
            builder, settings=compiler_settings, context=compiler_context
        )
        symbolic_program = compiler.compile(
            program,
            target=targets.casadi,
            options=compiler_options,
            context=compiler_context,
        )
        symbolic = execution.bind(symbolic_program)
        runtime = (
            execution.bind(
                compiler.compile(
                    symbolic.program,
                    target=targets.NativeTarget(),
                    options=compiler_options,
                    context=compiler_context,
                )
            )
            if args.target == "native"
            else symbolic
        )
        result["cold_compile_s"] = perf_counter() - started
        if isinstance(runtime, rt.NativeModel):
            result.update(
                measure(
                    runtime,
                    cfg,
                    str(args.case),
                    int(args.iterations),
                    int(args.steps),
                    query,
                )
            )
        else:
            result.update(
                measure(
                    runtime,
                    cfg,
                    str(args.case),
                    int(args.iterations),
                    int(args.steps),
                    query,
                )
            )
        if args.case != "gtm":
            q = ca.SX.sym("query", query.size)
            empty = ca.SX.zeros(0, 1)
            named = symbolic.sx.y.read(
                symbolic.sx.continuous_fn(
                    0.0, empty, empty, q, ca.SX(symbolic.p.default())
                ).y,
                by="path",
            )
            gain = named["Root::gain"]
            derivative = ca.jtimes(gain, q, ca.DM.ones(query.size))
            outputs = [gain, derivative]
            started = perf_counter()
            if args.target == "native":
                evaluator = ca.Function(
                    "gain_jvp_native",
                    [q],
                    outputs,
                    {
                        "jit": True,
                        "jit_options": {
                            "directory": str(output.parent) + "/",
                            "flags": ["-O3"],
                        },
                    },
                )
            else:
                evaluator = ca.Function("gain_jvp", [q], outputs)
            result["gain_jvp_compile_s"] = perf_counter() - started
            point = ca.DM(query)
            for _ in range(10):
                evaluator(point)
            times = []
            for _ in range(5):
                started = perf_counter()
                for _ in range(int(args.iterations)):
                    evaluator(point)
                times.append((perf_counter() - started) / int(args.iterations))
            gain_value, jvp_value = evaluator(point)
            if not np.all(np.isfinite(np.asarray(jvp_value))):
                raise ValueError("nonfinite outer derivative")
            result.update(
                gain_jvp_hot_s=median(times),
                gain_jvp_hot_samples_s=times,
                gain=np.asarray(gain_value).tolist(),
                gain_jvp=np.asarray(jvp_value).tolist(),
            )
            # 值单独计时，避免把公开系统同时导出的 gain 成本算作纯查表。
            started = perf_counter()
            value_evaluator = ca.Function(
                "value_only",
                [q],
                [named["Root::value"]],
                {
                    "jit": True,
                    "jit_options": {
                        "directory": str(output.parent) + "/",
                        "flags": ["-O3"],
                    },
                }
                if args.target == "native"
                else {},
            )
            result["value_compile_s"] = perf_counter() - started
            for _ in range(10):
                value_evaluator(point)
            times = []
            for _ in range(5):
                started = perf_counter()
                for _ in range(int(args.iterations)):
                    value_evaluator(point)
                times.append((perf_counter() - started) / int(args.iterations))
            result["value_only_hot_s"] = median(times)
            result["value_only_hot_samples_s"] = times
        started = perf_counter()
        cached = execution.bind(
            compiler.compile(
                compiler.prepare(
                    builder,
                    settings=ModelSettings(integrator="rk4", dt=0.01),
                    context=OperationContext(store=compiler_context.store),
                ),
                target=targets.NativeTarget()
                if args.target == "native"
                else targets.casadi,
                options=CompileOptions(),
                context=OperationContext(store=compiler_context.store),
            )
        )
        assert isinstance(cached, rt.CasadiModel | rt.NativeModel)
        result["cache_load_s"] = perf_counter() - started
        result["cache_hit"] = cached.artifact is not None and cached.artifact.cache_hit
        if runtime.artifact is not None:
            result["artifact_bytes"] = sum(
                p.stat().st_size
                for p in runtime.artifact.path.rglob("*")
                if p.is_file()
            )
    result["process_peak_rss_bytes"] = (
        resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
    )
    result["compiler_child_peak_rss_bytes"] = (
        resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss * 1024
    )
    output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2), flush=True)


if __name__ == "__main__":
    main()
