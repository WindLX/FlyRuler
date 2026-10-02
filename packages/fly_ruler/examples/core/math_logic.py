"""布尔比较、逐元素条件选择和梯度控制示例。"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import fly_ruler_core as fr


@fr.block
def LogicOperations() -> None:
    a = fr.math.vector([-1.0, 2.0, 3.0])
    b = fr.math.vector([0.0, 2.0, 4.0])
    positive = fr.math.greater_than(a, 0.0)
    below = fr.math.less_than(a, b)
    fr.output("greater_than", positive)
    fr.output("less_than", below)
    fr.output("greater_equal", fr.math.greater_equal(a, b))
    fr.output("less_equal", fr.math.less_equal(a, b))
    fr.output("logic_and", fr.math.logic_and(positive, below))
    fr.output("logic_or", fr.math.logic_or(positive, below))
    fr.output("logic_not", fr.math.logic_not(positive))
    fr.output("where", fr.math.where(positive, a, b))
    fr.output("if_else", fr.math.if_else(below, a, b))


@fr.system
def LogicSystem() -> None:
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
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="产物目录；默认临时目录自动清理")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="flyruler-math-logic-") as temporary:
        artifact_dir = args.output or Path(temporary)
        artifact_dir.mkdir(parents=True, exist_ok=True)
        model = fr.Compiler(
            fr.CompilerSpec(artifact_dir=artifact_dir, cache_policy="rebuild")
        ).compile(LogicSystem.build("Root"), target=fr.targets.numpy)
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
