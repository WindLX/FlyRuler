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

import fly_ruler_core as fr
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
    target = fr.targets.numpy if args.backend == "numpy" else fr.targets.casadi
    with TemporaryDirectory(prefix="flyruler-architecture-") as temporary:
        compiler = fr.Compiler(
            fr.CompilerSpec(artifact_dir=Path(temporary), integrator="rk4", dt=0.01)
        )
        started = perf_counter()
        model = compiler.compile(builder, target=target)
        cold = perf_counter() - started
        started = perf_counter()
        cached = compiler.compile(builder, target=target)
        hit = perf_counter() - started
        assert cached.artifact is not None and cached.artifact.cache_hit
        assert model.artifact is not None
        started = perf_counter()
        loaded = compiler.load(model.artifact.path, target=target)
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
