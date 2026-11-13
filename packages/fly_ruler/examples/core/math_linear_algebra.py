"""向量/矩阵代数与归约算子的数值示例，矩阵按 NumPy 的行列形状解释。

输入是常量向量与矩阵，运行：``python math_linear_algebra.py [--output 目录]``。
预期：打印一行 JSON，含 17 路输出。例如 dot=32.0、det=8.0、
solve=[3.0, 2.0]、norm=3.741657、argmax=2。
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


# 常量向量与矩阵，用于逐项核对代数算子的定义。
@fr.block
def LinearAlgebraOperations() -> None:
    # 形状约定与 NumPy 一致：vector 是一维 (3,)，matrix 是 (2, 2)。
    vector = fr.math.vector([1.0, 2.0, 3.0])
    other = fr.math.vector([4.0, 5.0, 6.0])
    # 对角阵 det = 2*4 = 8，inv 与 solve 都存在确定解。
    matrix = fr.math.matrix([[2.0, 0.0], [0.0, 4.0]])
    rhs = fr.math.vector([6.0, 8.0])
    # matmul(diag(2,4), [1,2]) = [2, 8]；transpose 对矩阵转置。
    fr.output("matmul", fr.math.matmul(matrix, [1.0, 2.0]))
    fr.output("transpose", fr.math.transpose(matrix))
    # dot 是内积，得到标量 1*4 + 2*5 + 3*6 = 32。
    fr.output("dot", fr.math.dot(vector, other))
    # cross 是三维叉积；hadamard 是逐元素相乘。
    fr.output("cross", fr.math.cross(vector, other))
    fr.output("hadamard", fr.math.hadamard(vector, other))
    # norm 默认算 L2 范数；det/inv/solve 处理方阵线性系统。
    fr.output("norm", fr.math.norm(vector))
    fr.output("det", fr.math.det(matrix))
    fr.output("inv", fr.math.inv(matrix))
    fr.output("solve", fr.math.solve(matrix, rhs))
    # 不带 axis 的归约得到标量；带 axis=0 时沿第 0 轴（行方向）求和，保留每列。
    fr.output("sum", fr.math.sum(matrix))
    fr.output("sum_axis", fr.math.sum(matrix, axis=0))
    fr.output("mean", fr.math.mean(vector))
    fr.output("prod", fr.math.prod(vector))
    fr.output("max_reduce", fr.math.max_reduce(vector))
    fr.output("min_reduce", fr.math.min_reduce(vector))
    # argmax/argmin 返回下标而不是数值，注意与 max_reduce/min_reduce 区分。
    fr.output("argmax", fr.math.argmax(vector))
    fr.output("argmin", fr.math.argmin(vector))


@fr.system
def LinearAlgebraSystem() -> None:
    # 无输入端口的纯常量系统，export 后每个算子对应一路输出。
    ops = LinearAlgebraOperations("ops")
    fr.export(
        matmul=ops.matmul,
        transpose=ops.transpose,
        dot=ops.dot,
        cross=ops.cross,
        hadamard=ops.hadamard,
        norm=ops.norm,
        det=ops.det,
        inv=ops.inv,
        solve=ops.solve,
        sum=ops.sum,
        sum_axis=ops.sum_axis,
        mean=ops.mean,
        prod=ops.prod,
        max_reduce=ops.max_reduce,
        min_reduce=ops.min_reduce,
        argmax=ops.argmax,
        argmin=ops.argmin,
    )


def main() -> None:
    """编译到 NumPy 后端，包含 CasADi 暂不支持的 argmax/argmin。"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="产物目录；默认临时目录自动清理")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="flyruler-math-linear-algebra-") as temporary:
        artifact_dir = args.output or Path(temporary)
        artifact_dir.mkdir(parents=True, exist_ok=True)
        program = compiler.prepare(
            LinearAlgebraSystem.build("Root"),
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
        # 无状态、无输入，空赋值即可求值。
        result = model.continuous_fn(
            0.0, model.x.build(), model.xd.build(), model.u.build(), model.p.build()
        )
        values = model.y.read(result.y, by="path")
        # 标量输出经 tolist 变成 Python 数字，矩阵输出保留嵌套列表。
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
