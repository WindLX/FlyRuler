"""向量/矩阵代数与归约示例，矩阵按 NumPy 行列形状解释。"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import fly_ruler_core as fr


@fr.block
def LinearAlgebraOperations() -> None:
    vector = fr.math.vector([1.0, 2.0, 3.0])
    other = fr.math.vector([4.0, 5.0, 6.0])
    matrix = fr.math.matrix([[2.0, 0.0], [0.0, 4.0]])
    rhs = fr.math.vector([6.0, 8.0])
    fr.output("matmul", fr.math.matmul(matrix, [1.0, 2.0]))
    fr.output("transpose", fr.math.transpose(matrix))
    fr.output("dot", fr.math.dot(vector, other))
    fr.output("cross", fr.math.cross(vector, other))
    fr.output("hadamard", fr.math.hadamard(vector, other))
    fr.output("norm", fr.math.norm(vector))
    fr.output("det", fr.math.det(matrix))
    fr.output("inv", fr.math.inv(matrix))
    fr.output("solve", fr.math.solve(matrix, rhs))
    fr.output("sum", fr.math.sum(matrix))
    fr.output("sum_axis", fr.math.sum(matrix, axis=0))
    fr.output("mean", fr.math.mean(vector))
    fr.output("prod", fr.math.prod(vector))
    fr.output("max_reduce", fr.math.max_reduce(vector))
    fr.output("min_reduce", fr.math.min_reduce(vector))
    fr.output("argmax", fr.math.argmax(vector))
    fr.output("argmin", fr.math.argmin(vector))


@fr.system
def LinearAlgebraSystem() -> None:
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
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="产物目录；默认临时目录自动清理")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="flyruler-math-linear-algebra-") as temporary:
        artifact_dir = args.output or Path(temporary)
        artifact_dir.mkdir(parents=True, exist_ok=True)
        model = fr.Compiler(
            fr.CompilerSpec(artifact_dir=artifact_dir, cache_policy="rebuild")
        ).compile(LinearAlgebraSystem.build("Root"), target=fr.targets.numpy)
        result = model.continuous_fn(
            0.0, model.x.build(), model.xd.build(), model.u.build(), model.p.build()
        )
        values = model.y.read(result.y, by="path")
        print(
            json.dumps(
                {name: model.to_numpy(value).tolist() for name, value in values.items()}
            )
        )


if __name__ == "__main__":
    main()
