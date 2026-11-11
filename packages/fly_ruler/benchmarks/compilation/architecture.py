"""比较同一 GTM cubic 模型的冷编译、缓存命中与直接加载。

用待测 Python 环境分别运行，每次进程写一份原始观测：
uv run --no-sync python packages/fly_ruler/benchmarks/compilation/architecture.py
--backend casadi --output /tmp/architecture-casadi.json。
固定 RK4、10 ms；不包含 System.build 或 Python 导入，不启动运行时 JIT。
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from fly_ruler_core import (
    CompileOptions,
    ModelSettings,
    OperationContext,
    compiler,
    targets,
)
from fly_ruler_core import api as fr
from fly_ruler_core import runtime as execution
from fr_gtm import GTMConfig, GTMSystem


def main() -> None:
    """独立临时缓存防止不同观测互相命中，三种入口消费相同声明和产物。"""
    parser = argparse.ArgumentParser()
    parser.add_argument("--backend", choices=("numpy", "casadi"), required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    config = GTMConfig.fullscale()
    config.aero.interpolation_method = "cubic"
    builder = GTMSystem.build("Root", config)
    target = targets.numpy if args.backend == "numpy" else targets.casadi
    with TemporaryDirectory(prefix="flyruler-architecture-") as temporary:
        compiler_settings = ModelSettings(integrator="rk4", dt=0.01)
        compiler_options = CompileOptions()
        compiler_context = OperationContext(store=Path(temporary))
        started = perf_counter()
        program = compiler.prepare(
            builder, settings=compiler_settings, context=compiler_context
        )
        model_program = compiler.compile(
            program, target=target, options=compiler_options, context=compiler_context
        )
        model = execution.bind(model_program)
        cold = perf_counter() - started
        started = perf_counter()
        program = compiler.prepare(
            builder, settings=compiler_settings, context=compiler_context
        )
        cached_program = compiler.compile(
            program, target=target, options=compiler_options, context=compiler_context
        )
        cached = execution.bind(cached_program)
        hit = perf_counter() - started
        assert cached.artifact is not None and cached.artifact.cache_hit
        assert model.artifact is not None
        started = perf_counter()
        loaded = execution.bind(model.artifact.path)
        load = perf_counter() - started
        assert loaded.description.name == model.description.name
    result = {
        "source": fr.__file__,
        "backend": args.backend,
        "seconds": {"cold": cold, "hit": hit, "load": load},
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
