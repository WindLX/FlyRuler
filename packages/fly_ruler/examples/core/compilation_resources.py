"""限制声明展开规模，并查看编译阶段的规模观测。

运行：在仓库根执行
``python packages/fly_ruler/examples/core/compilation_resources.py``，
或加 ``--output results/compile_resources`` 保留产物。
预期：过大的递归声明提前报错，小模型编译、求值与持久化成功。
"""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import fly_ruler_core as fr
import numpy as np


@fr.block
def Recurrence(iterations: int) -> None:
    """重复使用中间表达式，展示预计展开预算与实际共享存储的区别。"""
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
    with fr.build_limits(fr.BuildLimits(max_expression_nodes=1000)):
        try:
            Root.build("Root", 1000)
        except fr.BuildBudgetError as error:
            print(error)
        else:
            raise AssertionError("large recursive declaration must be rejected")


# #endregion build-limits


def run(output: Path) -> None:
    """编译正常模型，核对数值并把artifact保存到指定目录。"""
    demonstrate_budget()
    # 预算不改变积分器、数值行为或缓存身份。
    source = Root.build("Root", 4)
    model = fr.Compiler(fr.CompilerSpec(artifact_dir=output / "cache")).compile(
        source, target=fr.targets.numpy
    )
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
    artifact = fr.Compiler().save(model, output_dir=output / "saved")
    # 预计展开量和实际存储节点分别观测；artifact 保持紧凑 DAG。
    print(f"budget-stats={source.build_stats}")
    for program in model.inspect.raw_plan.block_programs.values():
        for node in program.input_outputs.values():
            assert node.to_dict()["kind"] == "dag"
    print(f"artifact={artifact.path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    arguments = parser.parse_args()
    if arguments.output is None:
        with TemporaryDirectory(prefix="flyruler-compilation-") as directory:
            run(Path(directory))
    else:
        run(arguments.output.resolve())
