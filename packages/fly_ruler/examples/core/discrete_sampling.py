"""在同一模型里比较步初和步末历史采样，并核对提交前输出。

运行：在工作区根执行 ``python packages/fly_ruler/examples/core/discrete_sampling.py
[--backend numpy|casadi|jax|all] [--output 目录]``，默认 CasADi。
预期：RK4、步长 1 s，start 轨迹 [1, 1, 2, 3]，end 轨迹 [1, 1, 2, 4]。
状态为无量纲数值反例，不代表物理飞机；省略 --output 时自动清理产物。
"""

from __future__ import annotations

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import fly_ruler_core as fr
import numpy as np
from fly_ruler_core.runtime.jax_config import JaxRuntimePolicy, configure_jax_runtime


# #region sampling-rules
@fr.block
def TwoHistories() -> None:
    """两个相同初态的连续系统，仅历史候选的采样阶段不同。"""
    start_x = fr.state("start_x", (1,), default=[1.0])
    end_x = fr.state("end_x", (1,), default=[1.0])
    start_h = fr.dstate("start_h", (1,), default=[0.0])
    end_h = fr.dstate("end_h", (1,), default=[0.0])
    # 整个 RK 区间始终使用旧历史；每步的导数是常数。
    fr.dynamics({start_x: start_h, end_x: end_h})
    fr.next_step({start_h: start_x}, sample_at="start")
    fr.next_step({end_h: end_x})  # 省略阶段等价于 sample_at="end"。
    fr.output("start_position", start_x)
    fr.output("end_position", end_x)
    fr.output("start_history", start_h)
    fr.output("end_history", end_h)


# #endregion sampling-rules


@fr.system
def SamplingSystem() -> None:
    """导出连续端点与本步仍在使用的旧历史。"""
    plant = TwoHistories("plant")
    fr.export(
        start_position=plant.start_position,
        end_position=plant.end_position,
        start_history=plant.start_history,
        end_history=plant.end_history,
    )


def verify[ArrayT](name: str, model: fr.runtime.RuntimeInstance[ArrayT]) -> None:
    """逐步核对连续轨迹、提交候选与端点提交前观测。"""
    x, xd = model.x.build(), model.xd.build()
    expected_start = [1.0, 1.0, 2.0, 3.0]
    expected_end = [1.0, 1.0, 2.0, 4.0]
    for step in range(3):
        # 保存旧离散状态，确认返回 y 没有提前使用新候选。
        old = model.xd.read(xd, by="path")
        result = model.discrete_fn(step, x, xd, model.u.build(), model.p.build())
        outputs = model.y.read(result.y, by="path")
        updated = model.xd.read(result.xd_next, by="path")
        for phase, expected in (("start", expected_start), ("end", expected_end)):
            np.testing.assert_allclose(
                model.to_numpy(outputs[f"Root::{phase}_position"]), expected[step + 1]
            )
            np.testing.assert_allclose(
                model.to_numpy(outputs[f"Root::{phase}_history"]),
                model.to_numpy(old[f"Root.plant::{phase}_h"]),
            )
            # start 存步初 x，end 存步末 x，但都在本步完成后才提交。
            sample_index = step if phase == "start" else step + 1
            np.testing.assert_allclose(
                model.to_numpy(updated[f"Root.plant::{phase}_h"]),
                expected[sample_index],
            )
        x, xd = result.x_next, result.xd_next
    print(f"{name}：start={expected_start}；end={expected_end}；输出读取旧历史")


def main() -> None:
    """选择后端并在调用者指定目录或临时目录内生成产物。"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--backend", choices=("numpy", "casadi", "jax", "all"), default="casadi"
    )
    parser.add_argument("--output", type=Path, help="保留产物目录；省略时自动清理")
    args = parser.parse_args()
    if args.backend in ("jax", "all"):
        configure_jax_runtime(JaxRuntimePolicy(platforms=("cpu",), enable_x64=True))
    with TemporaryDirectory(prefix="flyruler-discrete-sampling-") as temporary:
        output = args.output or Path(temporary)
        source = SamplingSystem.build("Root")
        settings = fr.ModelSettings(dt=1.0, integrator="rk4")
        options = fr.CompileOptions()
        context = fr.OperationContext(store=output / "cache")
        if args.backend in ("numpy", "all"):
            program = fr.compiler.prepare(source, settings=settings, context=context)
            verify(
                "numpy",
                fr.runtime.bind(
                    fr.compiler.compile(
                        program,
                        target=fr.targets.numpy,
                        options=options,
                        context=context,
                    )
                ),
            )
        if args.backend in ("casadi", "all"):
            program = fr.compiler.prepare(source, settings=settings, context=context)
            verify(
                "casadi",
                fr.runtime.bind(
                    fr.compiler.compile(
                        program,
                        target=fr.targets.casadi,
                        options=options,
                        context=context,
                    )
                ),
            )
        if args.backend in ("jax", "all"):
            program = fr.compiler.prepare(source, settings=settings, context=context)
            verify(
                "jax",
                fr.runtime.bind(
                    fr.compiler.compile(
                        program, target=fr.targets.jax, options=options, context=context
                    )
                ),
            )


if __name__ == "__main__":
    main()
