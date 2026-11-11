"""在同进程中交替测量优化前后的固定 native 产物。

先用 benchmark_cubic.py 保存两版产物，再传入各自已保存的 native 目标目录。
使用 --jvp 时，--before/--after 改为对应的已保存 CasADi 目标目录；
不从缓存布局猜测另一目标的位置，也不在计时前重新生成目标。
运行：在包目录使用 uv run --no-sync python scripts/benchmark_cubic_pair.py
指定 --case aero、--before <旧native产物>、--after <新native产物>，
再用 --output <JSON文件> 保存结果；外层用 taskset -c 8 固定核。
只恢复冻结函数，不覆盖源码；计时不包含产物加载、编译和记录文件写入。
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from statistics import median
from time import perf_counter

import casadi as ca
import numpy as np
from fly_ruler_core import runtime as execution
from fly_ruler_core.runtime import CasadiModel, NativeModel, NumpyArray
from fr_gtm import GTMConfig


def main() -> None:
    """检查数值一致后，交替计时两版相同模型的热调用。"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", choices=("table", "aero", "gtm"), required=True)
    parser.add_argument("--before", type=Path, required=True)
    parser.add_argument("--after", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--iterations", type=int, default=1000)
    parser.add_argument(
        "--jvp",
        action="store_true",
        help="对比CasADi目标的gain/JVP；before/after需指向已保存CasADi目标",
    )
    args = parser.parse_args()
    if args.iterations < 1:
        parser.error("iterations must be positive")
    if args.jvp and args.case == "gtm":
        parser.error("--jvp supports table and aero query systems")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    if args.jvp:
        evaluators: list[ca.Function] = []
        for index, path in enumerate((args.before, args.after)):
            symbolic = execution.bind(path)
            if not isinstance(symbolic, CasadiModel):
                raise TypeError(f"--jvp requires a saved CasADi target: {path}")
            q = ca.SX.sym("q", symbolic.n_u)
            empty = ca.SX.zeros(0, 1)
            named = symbolic.sx.y.read(
                symbolic.sx.continuous_fn(
                    0.0, empty, empty, q, ca.SX(symbolic.p.default())
                ).y,
                by="path",
            )
            gain = named["Root::gain"]
            evaluators.append(
                ca.Function(
                    f"gain_jvp_pair_{index}",
                    [q],
                    [gain, ca.jtimes(gain, q, ca.DM.ones(symbolic.n_u))],
                    {
                        "jit": True,
                        "jit_options": {
                            "directory": str(args.output.parent) + "/",
                            "flags": ["-O3"],
                        },
                    },
                )
            )
        query = ca.DM(
            [99.0, 3.0, 8.0, 2.31, 0.4, 0.3]
            if args.case == "aero"
            else [0.31, 0.41, 0.51, 0.61]
        )
        old_values, new_values = [evaluator(query) for evaluator in evaluators]
        for old, new in zip(old_values, new_values, strict=True):
            np.testing.assert_allclose(old, new, rtol=1e-9, atol=1e-7)
        samples: list[list[float]] = [[], []]
        for evaluator in evaluators:
            for _ in range(10):
                evaluator(query)
        for group in range(5):
            for index in (0, 1) if group % 2 == 0 else (1, 0):
                started = perf_counter()
                for _ in range(args.iterations):
                    evaluators[index](query)
                samples[index].append((perf_counter() - started) / args.iterations)
        result = {
            "case": args.case,
            "load": "gain_jvp",
            "before_s": median(samples[0]),
            "after_s": median(samples[1]),
            "before_samples_s": samples[0],
            "after_samples_s": samples[1],
            "outputs_verified": True,
        }
        args.output.write_text(json.dumps(result, indent=2) + "\n")
        print(json.dumps(result), flush=True)
        return
    models: list[NativeModel] = []
    for path in (args.before, args.after):
        loaded = execution.bind(path)
        if not isinstance(loaded, NativeModel):
            raise TypeError(f"Native timing requires a saved native target: {path}")
        models.append(loaded)
    cfg = GTMConfig.fullscale()
    vectors: list[tuple[NumpyArray, NumpyArray, NumpyArray, NumpyArray]] = []
    for model in models:
        x = (
            model.x.build(
                {
                    "Root.eom::pos_ned": [0.0, 0.0, -1000.0],
                    "Root.eom::vel_body": [100.0, 0.0, 0.0],
                    "Root.eom::quat": [1.0, 0.0, 0.0, 0.0],
                    "Root.engine::lag_state": cfg.engine.lag.trim_state(40.0),
                }
            )
            if args.case == "gtm"
            else model.x.build()
        )
        query_values = (
            [99.0, 3.0, 8.0, 2.31, 0.4, 0.3]
            if args.case == "aero"
            else [0.31, 0.41, 0.51, 0.61]
        )
        u = model.u.build(
            {"Root::u": [0.0, 0.0, 0.0, 40.0]}
            if args.case == "gtm"
            else {"Root::query": query_values}
        )
        vectors.append((x, model.xd.build(), u, model.p.default()))
    outputs = []
    for model, (x, xd, u, p) in zip(models, vectors, strict=True):
        function = model.discrete_fn if args.case == "gtm" else model.continuous_fn
        outputs.append(function(0.0, x, xd, u, p))
    for old_array, new_array in zip(outputs[0], outputs[1], strict=True):
        np.testing.assert_allclose(old_array, new_array, rtol=1e-10, atol=1e-9)
    samples = [[], []]
    for model, (x, xd, u, p) in zip(models, vectors, strict=True):
        function = model.discrete_fn if args.case == "gtm" else model.continuous_fn
        for _ in range(10):
            function(0.0, x, xd, u, p)
    for group in range(5):
        # 调换先后顺序，避免所有旧版样本都落在较冷的阶段。
        for index in (0, 1) if group % 2 == 0 else (1, 0):
            model = models[index]
            x, xd, u, p = vectors[index]
            function = model.discrete_fn if args.case == "gtm" else model.continuous_fn
            started = perf_counter()
            for _ in range(args.iterations):
                function(0.0, x, xd, u, p)
            samples[index].append((perf_counter() - started) / args.iterations)
    result = {
        "case": args.case,
        "before_s": median(samples[0]),
        "after_s": median(samples[1]),
        "before_samples_s": samples[0],
        "after_samples_s": samples[1],
        "outputs_verified": True,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
