"""同进程交替对照旧版与当前 JAX cubic 的批量 gain 和外层 JVP。

用 git show 保存旧版 codegen/jax/resources.py，作为 --reference 参数。
运行：在包目录使用 uv run python scripts/benchmark_cubic_jax_pair.py
--reference <旧版Python文件> --output <JSON文件>。
CPU 外层固定 0-15 核，GPU 外层固定核 0；两版均同步全部输出。
"""

from __future__ import annotations

import argparse
import importlib.util
import json
from collections.abc import Callable, Sequence
from pathlib import Path
from statistics import median
from time import perf_counter
from typing import TYPE_CHECKING, Protocol, cast

import numpy as np
from fly_ruler_core.compiler._prepare._interpolation import _prepare_cubic
from fly_ruler_core.runtime.jax_config import JaxRuntimePolicy, configure_jax_runtime

if TYPE_CHECKING:
    import jax
    from jax.typing import ArrayLike


class ResourceModule(Protocol):
    """限定被对照模块的样条构图接口。"""

    build_cubic_interpolant: Callable[
        [Sequence[ArrayLike], Sequence[ArrayLike], ArrayLike],
        Callable[[jax.Array], jax.Array],
    ]


def make_batch(
    function: Callable[[jax.Array], jax.Array], direction: jax.Array
) -> Callable[[jax.Array], tuple[jax.Array, jax.Array]]:
    """为每个版本单独捕获梯度函数，避免循环闭包共享最后一版。"""
    import jax

    gain = jax.jacfwd(function)

    @jax.jit
    def evaluate(points: jax.Array) -> tuple[jax.Array, jax.Array]:
        return jax.vmap(lambda q: jax.jvp(gain, (q,), (direction,)))(points)

    return evaluate


def main() -> None:
    """固定查询、方向和精度，验证一致后交替执行五组热调用。"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--dimension", type=int, choices=(3, 4), default=4)
    parser.add_argument("--platform", choices=("cpu", "gpu"), default="cpu")
    parser.add_argument(
        "--precision", choices=("float32", "float64"), default="float64"
    )
    parser.add_argument("--batch", type=int, default=256)
    parser.add_argument("--iterations", type=int, default=1000)
    args = parser.parse_args()
    if args.batch < 1 or args.iterations < 1:
        parser.error("batch and iterations must be positive")
    configure_jax_runtime(
        JaxRuntimePolicy(
            platforms=("cpu",) if args.platform == "cpu" else None,
            enable_x64=args.precision == "float64",
            preallocate=False,
        )
    )
    import jax
    import jax.numpy as jnp
    from fly_ruler_core.codegen.jax.resources import _build_cubic_interpolant

    if args.platform == "gpu":
        cast(Callable[[str, object], None], jax.config.update)(
            "jax_default_device", jax.devices("gpu")[0]
        )
    spec = importlib.util.spec_from_file_location("reference_cubic", args.reference)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    reference_builder = cast(ResourceModule, module).build_cubic_interpolant
    grids = [np.linspace(0.0, 1.0, n) ** 1.15 for n in (32, 27, 4, 6)[: args.dimension]]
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
    query = np.arange(args.dimension) * 0.1 + 0.31
    points = jnp.asarray(
        query
        + np.random.default_rng(7).uniform(-0.05, 0.05, (args.batch, args.dimension))
    )
    direction = jnp.ones(args.dimension)
    evaluators = [
        make_batch(builder(data.breaks, data.basis, data.coefficients), direction)
        for builder in (reference_builder, _build_cubic_interpolant)
    ]
    wait = cast(
        Callable[[tuple[jax.Array, jax.Array]], tuple[jax.Array, jax.Array]],
        jax.block_until_ready,
    )
    results = [wait(evaluate(points)) for evaluate in evaluators]
    tolerance = 1e-9 if args.precision == "float64" else 5e-5
    errors: list[float] = []
    for old, new in zip(results[0], results[1], strict=True):
        np.testing.assert_allclose(old, new, rtol=tolerance, atol=tolerance)
        errors.append(float(np.max(np.abs(np.asarray(old) - np.asarray(new)))))
    samples: list[list[float]] = [[], []]
    for evaluate in evaluators:
        for _ in range(10):
            wait(evaluate(points))
    for group in range(5):
        for index in (0, 1) if group % 2 == 0 else (1, 0):
            started = perf_counter()
            for _ in range(args.iterations):
                wait(evaluators[index](points))
            samples[index].append((perf_counter() - started) / args.iterations)
    result = {
        "dimension": args.dimension,
        "batch": args.batch,
        "platform": args.platform,
        "precision": args.precision,
        "before_s": median(samples[0]),
        "after_s": median(samples[1]),
        "before_samples_s": samples[0],
        "after_samples_s": samples[1],
        "gain_and_jvp_max_abs_difference": errors,
        "outputs_verified": True,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
