"""测量 cubic 四个阶段及公开大表/真实 Aero 融合 C 对照。

在包目录运行 uv run --no-sync python scripts/benchmark_cubic_fusion.py
--case table|aero --output build/cubic-complete/fusion.json；外层 taskset -c 8。
标准 CasADi 数学图保持可持久化；融合图只用于 C/native 冷构建。
"""

from __future__ import annotations

import argparse
import json
import resource
from pathlib import Path
from statistics import median
from time import perf_counter
from typing import cast

import casadi as ca
import numpy as np
from benchmark_cubic import aero_system, table_system
from fly_ruler_core import (
    CompileOptions,
    ModelSettings,
    OperationContext,
    compiler,
    targets,
)
from fly_ruler_core import runtime as execution
from fly_ruler_core.codegen.casadi.cubic_kernel import (
    _cubic_kernel_body,
    _KernelLoad,
    _lower_cubic_program,
)
from fly_ruler_core.compiler._prepare._interpolation import _prepare_cubic
from fly_ruler_core.runtime.backend import CasadiDMArray
from fr_gtm import GTMConfig


def phase_probe(output: Path, iterations: int) -> dict[str, object]:
    """单独测阶段与完整负载，说明独立阶段的数组 I/O 不可相加。"""
    sizes = (32, 27, 4, 6)
    grids = [np.linspace(0, 1, n) ** 1.15 for n in sizes]
    mesh = np.stack(np.meshgrid(*grids, indexing="ij"), axis=-1)
    values = np.stack(
        [
            np.sin(mesh[..., 0] + 2 * mesh[..., 1]) + np.prod(mesh, axis=-1),
            np.sum(mesh**3, axis=-1) + np.prod(mesh, axis=-1),
            1 + np.prod(mesh, axis=-1),
        ],
        axis=-1,
    )
    data = _prepare_cubic(grids, values)
    q = ca.DM([0.31, 0.41, 0.51, 0.61])
    direction = ca.DM([1.0, 2.0, 3.0, 4.0])
    records: dict[str, object] = {}
    evaluators: dict[str, ca.Function] = {}
    for load, names, shapes, out_shapes in (
        ("locate", ["q"], [(4, 1)], [(4, 1)]),
        ("basis", ["q", "starts"], [(4, 1), (4, 1)], [(48, 1)]),
        ("gather", ["starts"], [(4, 1)], [(768, 1)]),
        ("contract", ["patch", "weights", "v"], [(768, 1), (48, 1), (4, 1)], [(3, 4)]),
        ("value", ["q"], [(4, 1)], [(3, 1)]),
        ("jet", ["q"], [(4, 1)], [(3, 1), (3, 4)]),
        ("hvp", ["q", "v"], [(4, 1), (4, 1)], [(3, 4)]),
    ):
        started = perf_counter()
        evaluator = ca.Function.jit(
            "phase_" + load,
            _cubic_kernel_body(
                [a.tolist() for a in data.breaks],
                data.basis,
                data.coefficients,
                sizes,
                3,
                cast(_KernelLoad, load),
            ),
            names,
            ["value", "gain"] if load == "jet" else ["out"],
            [ca.Sparsity.dense(*s) for s in shapes],
            [ca.Sparsity.dense(*s) for s in out_shapes],
            {
                "enable_fd": False,
                "jit_options": {
                    "directory": str(output.parent) + "/",
                    "flags": ["-O3"],
                },
            },
        )
        evaluators[load] = evaluator
        records[load] = {"compile_s": perf_counter() - started}
    starts = evaluators["locate"](q)
    weights = evaluators["basis"](q, starts)
    patch = evaluators["gather"](starts)
    np.testing.assert_allclose(
        evaluators["contract"](patch, weights, direction),
        evaluators["hvp"](q, direction),
        rtol=1e-10,
        atol=1e-9,
    )
    for order in (0, 1):
        for load in ("basis", "contract"):
            key = f"{load}_{order}"
            names = ["q", "starts"] if load == "basis" else ["patch", "weights", "v"]
            shapes = (
                [(4, 1), (4, 1)] if load == "basis" else [(768, 1), (48, 1), (4, 1)]
            )
            out_shape = (16 * (order + 1), 1) if load == "basis" else (3, order * 4 + 1)
            started = perf_counter()
            evaluators[key] = ca.Function.jit(
                "phase_" + key,
                _cubic_kernel_body(
                    [a.tolist() for a in data.breaks],
                    data.basis,
                    data.coefficients,
                    sizes,
                    3,
                    cast(_KernelLoad, load),
                    derivative_order=order,
                ),
                names,
                ["out"],
                [ca.Sparsity.dense(*s) for s in shapes],
                [ca.Sparsity.dense(*out_shape)],
                {
                    "enable_fd": False,
                    "jit_options": {
                        "directory": str(output.parent) + "/",
                        "flags": ["-O3"],
                    },
                },
            )
            records[key] = {"compile_s": perf_counter() - started}
    jet_value, jet_gain = evaluators["jet"](q)
    np.testing.assert_allclose(
        evaluators["contract_0"](patch, weights, direction),
        jet_value,
        rtol=1e-10,
        atol=1e-9,
    )
    np.testing.assert_allclose(
        evaluators["contract_1"](patch, weights, direction),
        ca.horzcat(jet_value, jet_gain),
        rtol=1e-10,
        atol=1e-9,
    )
    parameters = {
        "locate": (q,),
        "basis": (q, starts),
        "gather": (starts,),
        "contract": (patch, weights, direction),
        "value": (q,),
        "jet": (q,),
        "hvp": (q, direction),
        "basis_0": (q, starts),
        "basis_1": (q, starts),
        "contract_0": (patch, weights, direction),
        "contract_1": (patch, weights, direction),
    }
    for load, evaluator in evaluators.items():
        for _ in range(10):
            evaluator(*parameters[load])
        samples = []
        for _ in range(5):
            started = perf_counter()
            for _ in range(iterations):
                evaluator(*parameters[load])
            samples.append((perf_counter() - started) / iterations)
        record = cast(dict[str, object], records[load])
        record["hot_s"] = median(samples)
        record["samples_s"] = samples
    return {
        "grid_shape": sizes,
        "outputs": 3,
        "phases": records,
        "phase_io_included": True,
        "contract_and_hvp_verified": True,
    }


def main() -> None:
    """按相同公开 System 构图，交替测完整值、梯度与梯度 JVP。"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", choices=("table", "aero"), default="table")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--iterations", type=int, default=1000)
    args = parser.parse_args()
    if args.iterations < 1:
        parser.error("iterations must be positive")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    cfg = GTMConfig.fullscale()
    cfg = cfg.model_copy(
        update={"aero": cfg.aero.model_copy(update={"interpolation_method": "cubic"})}
    )
    builder = aero_system(cfg) if args.case == "aero" else table_system("cubic", 4)
    evaluators: dict[str, list[ca.Function]] = {
        "value": [],
        "value_gain": [],
        "gain_jvp": [],
    }
    compilation: dict[str, object] = {}
    for version in ("symbolic", "fused"):
        started = perf_counter()
        compiler_settings = ModelSettings()
        compiler_options = CompileOptions()
        compiler_context = OperationContext()
        program = compiler.prepare(
            builder, settings=compiler_settings, context=compiler_context
        )
        model_program = compiler.compile(
            program,
            target=targets.casadi,
            options=compiler_options,
            context=compiler_context,
        )
        model = execution.bind(model_program)
        lowered_functions = (
            model.function_set.graph
            if version == "symbolic"
            else _lower_cubic_program(
                model.program.plan,
                model.description,
                model.settings,
                model.function_set.graph,
                options=compiler_options,
            )
        )
        build_s = perf_counter() - started
        q = ca.SX.sym("q", model.n_u)
        empty = cast(CasadiDMArray, ca.SX.zeros(0, 1))
        query = cast(CasadiDMArray, q)
        symbolic_output = ca.SX(
            lowered_functions.continuous(0, empty, empty, query, model.p.default())[2]
        )
        named = model.sx.y.read(symbolic_output, by="path")
        value = named["Root::value"]
        gain = named["Root::gain"]
        outputs: dict[str, list[ca.SX]] = {
            "value": [value],
            "value_gain": [value, gain],
            "gain_jvp": [gain, ca.jtimes(gain, q, ca.DM.ones(model.n_u))],
        }
        records: dict[str, object] = {"build_s": build_s}
        for load, outs in outputs.items():
            started = perf_counter()
            evaluator = ca.Function(
                version + "_" + load,
                [q],
                outs,
                {
                    "jit": True,
                    "cse": True,
                    "jit_options": {
                        "directory": str(args.output.parent) + "/",
                        "flags": ["-O3"],
                    },
                },
            )
            evaluators[load].append(evaluator)
            records[load + "_compile_s"] = perf_counter() - started
            generator = ca.CodeGenerator(f"{version}_{load}.c")
            generator.add(evaluator)
            generator.generate(str(args.output.parent) + "/")
            records[load + "_source_bytes"] = (
                (args.output.parent / f"{version}_{load}.c").stat().st_size
            )
            if load == "gain_jvp":
                restored = ca.Function.deserialize(
                    model.function_set.continuous.serialize()
                )
                records["canonical_serialization_supported"] = True
                records["canonical_restored_outputs"] = restored.n_out()
        compilation[version] = records
    point = ca.DM(
        [99.0, 3.0, 8.0, 2.31, 0.4, 0.3]
        if args.case == "aero"
        else [0.31, 0.41, 0.51, 0.61]
    )
    measurements: dict[str, object] = {}
    for load, functions in evaluators.items():
        old = functions[0](point)
        new = functions[1](point)
        old_outputs = [old] if load == "value" else list(old)
        new_outputs = [new] if load == "value" else list(new)
        errors = []
        for a, b in zip(old_outputs, new_outputs, strict=True):
            np.testing.assert_allclose(a, b, rtol=1e-9, atol=1e-7)
            errors.append(float(np.max(np.abs(np.asarray(a) - np.asarray(b)))))
        samples: list[list[float]] = [[], []]
        for fn in functions:
            for _ in range(10):
                fn(point)
        for group in range(5):
            for index in (0, 1) if group % 2 == 0 else (1, 0):
                started = perf_counter()
                for _ in range(args.iterations):
                    functions[index](point)
                samples[index].append((perf_counter() - started) / args.iterations)
        measurements[load] = {
            "symbolic_s": median(samples[0]),
            "fused_s": median(samples[1]),
            "symbolic_samples_s": samples[0],
            "fused_samples_s": samples[1],
            "max_abs_difference": errors,
            "outputs_verified": True,
        }
    result = {
        "case": args.case,
        "query": np.asarray(point).ravel().tolist(),
        "compilation": compilation,
        "measurements": measurements,
        "ad_registered": True,
        "ad_rule": (
            "enable_fd=False; exact SX rules and polynomial gradient/HVP kernels"
        ),
        "adoption": "C/native fusion with canonical symbolic persistence",
        "process_peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        * 1024,
        "compiler_child_peak_rss_bytes": resource.getrusage(
            resource.RUSAGE_CHILDREN
        ).ru_maxrss
        * 1024,
        "rss_scope": "cumulative whole-process highwater, not per-implementation peaks",
    }
    if args.case == "table":
        result["stage_probe"] = phase_probe(args.output, args.iterations)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(
        json.dumps(
            {
                "case": args.case,
                "measurements": measurements,
                "compilation": compilation,
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
