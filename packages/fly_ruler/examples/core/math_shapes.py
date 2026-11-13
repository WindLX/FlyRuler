"""张量创建、形状变换与索引更新的可执行示例。

输入域是静态 NumPy 数组和整数索引；运行：``python math_shapes.py [--output 目录]``。
预期：打印一行 JSON，含 20 路输出。例如 scalar=2.5、reshape=[[1.0],[2.0],[3.0]]、
update_at=[1.0, 9.0, 3.0]、add_at=[1.0, 7.0, 3.0]。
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


# 块内不声明输入端口，所有张量都是编译期常量，用来穷举形状算子。
@fr.block
def ShapeOperations() -> None:
    # 标量、向量、矩阵是三种基础容器，维度信息会一并写进 IR。
    vector = fr.math.vector([1.0, 2.0, 3.0])
    matrix = fr.math.matrix([[1.0, 2.0], [3.0, 4.0]])
    fr.output("scalar", fr.math.scalar(2.5))
    fr.output("vector", vector)
    fr.output("matrix", matrix)
    # 常量构造：zeros/ones 按给定形状生成，eye 生成单位阵。
    fr.output("zeros", fr.math.zeros((2, 2)))
    fr.output("ones", fr.math.ones(2))
    fr.output("eye", fr.math.eye(2))
    # like 系列沿用已有张量的形状与 dtype。
    fr.output("zeros_like", fr.math.zeros_like(vector))
    fr.output("ones_like", fr.math.ones_like(vector))
    # reshape 改变视图形状，concatenate 沿已有轴拼接，stack 则新增一个轴。
    fr.output("reshape", fr.math.reshape(vector, (3, 1)))
    fr.output(
        "concatenate",
        fr.math.concatenate([fr.math.vector([1.0, 2.0]), fr.math.vector([3.0])]),
    )
    fr.output(
        "stack",
        fr.math.stack([fr.math.vector([1.0, 2.0]), fr.math.vector([3.0, 4.0])]),
    )
    # flatten 按行优先把矩阵展平，结果与本例的 vector 相同。
    fr.output("flatten", fr.math.flatten(matrix))
    # split 在给定下标处切开，这里左段长度 1、右段长度 2。
    left, right = fr.math.split(vector, [1])
    fr.output("split_left", left)
    fr.output("split_right", right)
    # squeeze 去掉长度为 1 的轴，unsqueeze/expand_dims 插入长度为 1 的轴。
    fr.output("squeeze", fr.math.squeeze(fr.math.reshape(vector, (3, 1)), axis=1))
    fr.output("unsqueeze", fr.math.unsqueeze(vector, axis=1))
    fr.output("expand_dims", fr.math.expand_dims(vector, axis=0))
    # 索引算子：get_at 取值，update_at 覆盖副本，add_at 在副本上累加。
    fr.output("get_at", fr.math.get_at(vector, [1]))
    fr.output("update_at", fr.math.update_at(vector, [1], [9.0]))
    fr.output("add_at", fr.math.add_at(vector, [1], [5.0]))


@fr.system
def ShapeSystem() -> None:
    # 系统没有输入端口，export 之后连续函数不需要任何赋值。
    shape = ShapeOperations("shape")
    fr.export(
        scalar=shape.scalar,
        vector=shape.vector,
        matrix=shape.matrix,
        zeros=shape.zeros,
        ones=shape.ones,
        eye=shape.eye,
        zeros_like=shape.zeros_like,
        ones_like=shape.ones_like,
        reshape=shape.reshape,
        concatenate=shape.concatenate,
        stack=shape.stack,
        flatten=shape.flatten,
        split_left=shape.split_left,
        split_right=shape.split_right,
        squeeze=shape.squeeze,
        unsqueeze=shape.unsqueeze,
        expand_dims=shape.expand_dims,
        get_at=shape.get_at,
        update_at=shape.update_at,
        add_at=shape.add_at,
    )


def main() -> None:
    """编译到 NumPy 后端，展示 CasADi 暂不支持的 scatter-add 算子。"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="产物目录；默认临时目录自动清理")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="flyruler-math-shapes-") as temporary:
        artifact_dir = args.output or Path(temporary)
        artifact_dir.mkdir(parents=True, exist_ok=True)
        program = compiler.prepare(
            ShapeSystem.build("Root"),
            settings=ModelSettings(),
            context=OperationContext(store=artifact_dir, cache="refresh"),
        )
        target_program = compiler.compile(
            program,
            target=targets.numpy,
            options=CompileOptions(),
            context=OperationContext(store=artifact_dir, cache="refresh"),
        )
        model = runtime.bind(target_program)
        # 无状态、无输入，直接求值即可拿到全部输出。
        result = model.continuous_fn(
            0.0, model.x.build(), model.xd.build(), model.u.build(), model.p.build()
        )
        outputs = model.y.read(result.y, by="path")
        # 嵌套列表可以完整保留多维形状，便于逐项比对。
        print(
            json.dumps(
                {
                    name: model.to_numpy(value).reshape(model.y.info(name).dim).tolist()
                    for name, value in outputs.items()
                }
            )
        )


if __name__ == "__main__":
    main()
