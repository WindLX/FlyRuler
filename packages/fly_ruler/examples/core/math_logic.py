"""布尔比较、逐元素条件选择与逻辑组合的可执行示例。

运行：``python math_logic.py [--output 目录]``。
预期：打印一行 JSON。以 a=[-1, 2, 3]、b=[0, 2, 4] 为例，
greater_than=[false, true, true]、less_than=[true, false, true]、
logic_and=[false, false, true]、where=[0.0, 2.0, 3.0]、if_else=[-1.0, 2.0, 3.0]。
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from fly_ruler_core import (
    CompileOptions,
    ModelSettings,
    OperationContext,
    compiler,
    runtime,
    targets,
)
from fly_ruler_core import api as fr


# 块内不声明输入端口，两个向量都是编译期常量，便于对着固定数值核对布尔结果。
@fr.block
def LogicOperations() -> None:
    a = fr.math.vector([-1.0, 2.0, 3.0])
    b = fr.math.vector([0.0, 2.0, 4.0])
    # 比较算子返回同形状的布尔张量：positive = a > 0 = [F, T, T]。
    positive = fr.math.greater_than(a, 0.0)
    # below = a < b = [T, F, T]，后面用它演示逻辑与和条件选择。
    below = fr.math.less_than(a, b)
    fr.output("greater_than", positive)
    fr.output("less_than", below)
    fr.output("greater_equal", fr.math.greater_equal(a, b))
    fr.output("less_equal", fr.math.less_equal(a, b))
    # 逻辑算子按元素逐个组合布尔张量，不做短路求值。
    fr.output("logic_and", fr.math.logic_and(positive, below))
    fr.output("logic_or", fr.math.logic_or(positive, below))
    fr.output("logic_not", fr.math.logic_not(positive))
    # where 与 if_else 都在两操作数间逐元素选择，区别只在 IR 算子名。
    fr.output("where", fr.math.where(positive, a, b))
    fr.output("if_else", fr.math.if_else(below, a, b))


@fr.system
def LogicSystem() -> None:
    # 系统同样没有输入端口，export 后所有输出都是纯常量表达式。
    logic = LogicOperations("logic")
    fr.export(
        greater_than=logic.greater_than,
        less_than=logic.less_than,
        greater_equal=logic.greater_equal,
        less_equal=logic.less_equal,
        logic_and=logic.logic_and,
        logic_or=logic.logic_or,
        logic_not=logic.logic_not,
        where=logic.where,
        if_else=logic.if_else,
    )


def main() -> None:
    """编译到 CasADi 后端，把布尔与数值输出一起序列化成 JSON。"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="产物目录；默认临时目录自动清理")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="flyruler-math-logic-") as temporary:
        artifact_dir = args.output or Path(temporary)
        artifact_dir.mkdir(parents=True, exist_ok=True)
        program = compiler.prepare(
            LogicSystem.build("Root"),
            settings=ModelSettings(),
            context=OperationContext(store=artifact_dir, cache="refresh"),
        )
        target_program = compiler.compile(
            program,
            target=targets.casadi,
            options=CompileOptions(),
            context=OperationContext(store=artifact_dir, cache="refresh"),
        )
        model = runtime.bind(target_program)
        # 无状态、无输入，空赋值即可求值。
        result = model.continuous_fn(
            0.0, model.x.build(), model.xd.build(), model.u.build(), model.p.build()
        )
        values = model.y.read(result.y, by="path")
        # to_numpy 把后端数组转成 NumPy，布尔张量经 tolist 变成 true/false。
        print(
            json.dumps(
                {
                    name: model.to_numpy(value).reshape(model.y.info(name).dim).tolist()
                    for name, value in values.items()
                }
            )
        )


if __name__ == "__main__":
    main()
