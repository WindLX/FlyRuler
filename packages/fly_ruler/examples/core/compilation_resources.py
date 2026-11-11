"""设置数值载荷阈值、限制声明 DAG 规模，并查看编译阶段观测。

运行：在仓库根执行
``python packages/fly_ruler/examples/core/compilation_resources.py``，
或加 ``--output results/compile_resources`` 保留产物。
预期：过大的递归声明提前报错，小模型编译、求值与持久化成功。
"""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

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
from fly_ruler_core.api.build_limits import BuildBudgetError, BuildLimits, build_limits
from fly_ruler_core.artifacts import ArtifactFile
from fly_ruler_core.model.payloads import PayloadPolicy, payload_policy


@fr.block
def Recurrence(iterations: int) -> None:
    """构建期循环复用中间表达式，生成共享 DAG。"""
    value = fr.input("u", (1,))
    for _ in range(iterations):
        value = fr.math.sin(value) + fr.math.cos(value)
    fr.output("y", value)


@fr.system
def Root(iterations: int) -> None:
    """将单个递归表达式块连接到系统输入、输出。"""
    u = fr.input("u", (1,))
    recurrence = Recurrence("recurrence", iterations)
    u >> recurrence.u
    fr.export(y=recurrence.y)


# #region build-limits
def demonstrate_budget() -> None:
    """构图超限时立即停止；退出上下文后恢复默认预算。"""
    with build_limits(BuildLimits(max_expression_nodes=50)):
        try:
            Root.build("Root", 10)
        except BuildBudgetError as error:
            print(error)
        else:
            raise AssertionError("large recursive declaration must be rejected")


# #endregion build-limits


@fr.block
def Calibration() -> None:
    """固定向量走资产托管，列矩阵参数保留可变的默认值。"""
    gain = fr.param("gain", default=[[1.0], [2.0]])
    bias = fr.math.vector(np.arange(16.0))
    fr.output("value", fr.math.sum(gain) + fr.math.sum(bias))


@fr.system
def CalibrationSystem() -> None:
    """导出标定结果，让同一存储策略覆盖字面量和默认值。"""
    calibration = Calibration("calibration")
    fr.export(value=calibration.value)


def demonstrate_payload_policy(output: Path) -> None:
    """调整外置阈值，验证参数可变且模型归档包含源资产。"""
    # #region payload-policy
    # 在数值创建和构建时选择策略；退出上下文不会改变已经声明的模型。
    policy = PayloadPolicy(externalize_threshold=8)
    with payload_policy(policy):
        source = CalibrationSystem.build("Calibration")
    settings = ModelSettings()
    options = CompileOptions()
    context = OperationContext(store=output / "payload-cache")
    program = compiler.prepare(source, settings=settings, context=context)
    model_program = compiler.compile(
        program, target=targets.numpy, options=options, context=context
    )
    model = runtime.bind(model_program)
    # #endregion payload-policy
    # 16 元素固定向量外置，2×1 参数默认值内联；两者都有资产身份。
    np.testing.assert_allclose(
        model.continuous_fn(
            0.0, model.x.build(), model.xd.build(), model.u.build(), model.p.default()
        ).y,
        np.array([123.0]),
    )
    assert model.p.info("Root.calibration::gain").dim == (2, 1)
    updated = model.p.build({"Root.calibration::gain": [[10.0], [20.0]]})
    np.testing.assert_allclose(
        model.continuous_fn(
            0.0, model.x.build(), model.xd.build(), model.u.build(), updated
        ).y,
        np.array([150.0]),
    )
    artifact = artifacts.save(model.target_program, output_dir=output / "payload-saved")
    assets = artifacts.open(artifact).file(ArtifactFile.ASSETS)
    assert assets.is_file()
    print(f"payload threshold={policy.externalize_threshold}; assets={assets}")


def run(output: Path) -> None:
    """编译正常模型，核对数值并把artifact保存到指定目录。"""
    demonstrate_budget()
    demonstrate_payload_policy(output)
    # 预算不改变积分器、数值行为或缓存身份。
    source = Root.build("Root", 4)
    program = compiler.prepare(
        source,
        settings=ModelSettings(),
        context=OperationContext(store=output / "cache"),
    )
    model_program = compiler.compile(
        program,
        target=targets.numpy,
        options=CompileOptions(),
        context=OperationContext(store=output / "cache"),
    )
    model = runtime.bind(model_program)
    result = model.continuous_fn(
        0.0,
        model.x.build(),
        model.xd.build(),
        model.u.build({"Root::u": [0.2]}),
        model.p.default(),
    )
    expected = 0.2
    for _ in range(4):
        expected = np.sin(expected) + np.cos(expected)
    np.testing.assert_allclose(result.y, [expected])
    artifact = artifacts.save(model.target_program, output_dir=output / "saved")
    # 创建量包含临时节点，保留量只统计 IR 中的节点；artifact 保持紧凑 DAG。
    print(f"budget-stats={source.build_stats}")
    for block_program in model.program.plan.block_programs.values():
        for node in block_program.input_outputs.values():
            assert node.to_dict()["kind"] == "dag"
    print(f"artifact={artifact}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    arguments = parser.parse_args()
    if arguments.output is None:
        with TemporaryDirectory(prefix="flyruler-compilation-") as directory:
            run(Path(directory))
    else:
        run(arguments.output.resolve())
