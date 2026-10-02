"""张量创建、形状变换与索引更新的可执行示例。

输入域是静态 NumPy 数组和整数索引；运行：``python math_shapes.py [--output 目录]``。
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import fly_ruler_core as fr


@fr.block
def ShapeOperations() -> None:
    vector = fr.math.vector([1.0, 2.0, 3.0])
    matrix = fr.math.matrix([[1.0, 2.0], [3.0, 4.0]])
    fr.output("scalar", fr.math.scalar(2.5))
    fr.output("vector", vector)
    fr.output("matrix", matrix)
    fr.output("zeros", fr.math.zeros((2, 2)))
    fr.output("ones", fr.math.ones(2))
    fr.output("eye", fr.math.eye(2))
    fr.output("zeros_like", fr.math.zeros_like(vector))
    fr.output("ones_like", fr.math.ones_like(vector))
    fr.output("reshape", fr.math.reshape(vector, (3, 1)))
    fr.output(
        "concatenate",
        fr.math.concatenate([fr.math.vector([1.0, 2.0]), fr.math.vector([3.0])]),
    )
    fr.output(
        "stack",
        fr.math.stack([fr.math.vector([1.0, 2.0]), fr.math.vector([3.0, 4.0])]),
    )
    fr.output("flatten", fr.math.flatten(matrix))
    left, right = fr.math.split(vector, [1])
    fr.output("split_left", left)
    fr.output("split_right", right)
    fr.output("squeeze", fr.math.squeeze(fr.math.reshape(vector, (3, 1)), axis=1))
    fr.output("unsqueeze", fr.math.unsqueeze(vector, axis=1))
    fr.output("expand_dims", fr.math.expand_dims(vector, axis=0))
    fr.output("get_at", fr.math.get_at(vector, [1]))
    fr.output("update_at", fr.math.update_at(vector, [1], [9.0]))
    fr.output("add_at", fr.math.add_at(vector, [1], [5.0]))


@fr.system
def ShapeSystem() -> None:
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
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="产物目录；默认临时目录自动清理")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="flyruler-math-shapes-") as temporary:
        artifact_dir = args.output or Path(temporary)
        artifact_dir.mkdir(parents=True, exist_ok=True)
        model = fr.Compiler(
            fr.CompilerSpec(artifact_dir=artifact_dir, cache_policy="rebuild")
        ).compile(ShapeSystem.build("Root"), target=fr.targets.numpy)
        result = model.continuous_fn(
            0.0, model.x.build(), model.xd.build(), model.u.build(), model.p.build()
        )
        outputs = model.y.read(result.y, by="path")
        print(
            json.dumps(
                {
                    name: model.to_numpy(value).tolist()
                    for name, value in outputs.items()
                }
            )
        )


if __name__ == "__main__":
    main()
