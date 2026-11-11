"""选择 Block 内部表示，保留原来的 SX/MX 调用方与变量布局。

从工作区运行：
``uv run python packages/fly_ruler/examples/core/casadi_blocks.py``。
--output 指定产物目录。
预期 auto 为标量正弦选择 SX、为矩阵乘积选择 MX；覆盖配置将矩阵 Block 改为 SX，
两种表示的值和 Jacobian 相同，保存/加载后仍可回读策略报告。示例量均无量纲。
"""

from __future__ import annotations

import argparse
from pathlib import Path

import casadi as ca
import numpy as np
from fly_ruler_core import (
    CompileOptions,
    ModelSettings,
    OperationContext,
    artifacts,
    compiler,
    runtime,
    targets,
)
from fly_ruler_core import api as fr
from fly_ruler_core.compiler.options import CasadiOptions


@fr.block
def Scalar() -> None:
    u = fr.input("u", 3)
    fr.output("y", fr.math.sin(u))


@fr.block
def Matrix() -> None:
    u = fr.input("u", 3)
    a = fr.param("a", default=np.eye(3))
    fr.output("y", a @ u)


@fr.system
def System() -> None:
    u = fr.input("u", 3)
    scalar = Scalar("scalar")
    matrix = Matrix("matrix")
    u >> scalar.u
    scalar.y >> matrix.u
    fr.export(y=matrix.y)


def run(output: Path) -> None:
    """比较自动选择、精确覆盖与保存恢复，不另写一份物理模型。"""
    source = System.build("Root")
    models = []
    # #region block-policy
    # auto 是默认值：保留矩阵/资源结构，只把预算内的纯计算编成 SX。
    default_policy = CasadiOptions()
    overridden = CasadiOptions(overrides={"Root.matrix": "sx"})
    for config in (default_policy, overridden):
        settings = ModelSettings()
        options = CompileOptions(casadi=config)
        context = OperationContext(store=output / "cache")
        program = compiler.prepare(source, settings=settings, context=context)
        model_program = compiler.compile(
            program, target=targets.casadi, options=options, context=context
        )
        model = runtime.bind(model_program)
        assert model.compilation_report is not None
        for event in model.compilation_report.events:
            if event.stage == "casadi_block":
                print(event.details)
        models.append(model)
    # #endregion block-policy

    # SX 调用方仍使用原 VariableView；MX 调用方同理，不受内部 Block 策略控制。
    for model in models:
        view = model.sx
        u = model.u.build({"Root::u": [0.1, 0.2, 0.3]})
        z = ca.SX.sym("u", 3)
        y = view.continuous_fn(
            0, view.x.build(), view.xd.build(), z, view.p.default()
        ).y
        evaluate = ca.Function("value_and_jac", [z], [y, ca.jacobian(y, z)])
        value, jac = evaluate(u)
        np.testing.assert_allclose(value, np.sin([0.1, 0.2, 0.3])[:, None])
        np.testing.assert_allclose(jac, np.diag(np.cos([0.1, 0.2, 0.3])))
    saved = artifacts.save(
        models[-1].target_program, output_dir=output / "saved", overwrite=True
    )
    restored = runtime.bind(saved)
    assert restored.target_program.options.casadi == overridden
    assert restored.compilation_report is not None
    assert any(e.stage == "casadi_block" for e in restored.compilation_report.events)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("build/casadi-blocks"))
    run(parser.parse_args().output.resolve())
