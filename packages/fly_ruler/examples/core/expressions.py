"""核心表达式专题：Signal math、向量 shape 与插值资源。

运行：``python packages/fly_ruler/examples/core/expressions.py [--output 目录]``。
预期：对输入 [0.5, 1.5] 输出插值后的标量与二维范数。
"""

from __future__ import annotations

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import fly_ruler_core as fr
import numpy as np


@fr.block
def TableLookup() -> None:
    command = fr.input("command", (2,))
    table = fr.resource.interpolator(
        name="response_table",
        grid_points=[np.array([0.0, 1.0]), np.array([0.0, 2.0])],
        values=np.array([[0.0, 2.0], [2.0, 4.0]]),
    )
    response = table(command[0], command[1])
    fr.output("response", response, dim=(1,))
    fr.output("command_norm", fr.math.norm(command), dim=(1,))


@fr.system
def LookupSystem() -> None:
    command = fr.input("command", (2,))
    lookup = TableLookup("lookup")
    command >> lookup.command
    fr.export(response=lookup.response, command_norm=lookup.command_norm)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, help="产物目录；省略时使用自动清理的临时目录"
    )
    args = parser.parse_args()
    with TemporaryDirectory(prefix="flyruler-expressions-") as temporary:
        artifact_dir = args.output or Path(temporary)
        artifact_dir.mkdir(parents=True, exist_ok=True)
        model = fr.Compiler(
            fr.CompilerSpec(artifact_dir=artifact_dir, cache_policy="rebuild")
        ).compile(LookupSystem.build("Root"), target=fr.targets.numpy)
        values = model.y.read(
            model.continuous_fn(
                0.0,
                model.x.build(),
                model.xd.build(),
                model.u.build({"Root::command": [0.5, 1.5]}),
                model.p.build(),
            )[2],
            by="path",
        )
        print(f"response={model.to_numpy(values['Root::response']).tolist()}")
        print(f"command_norm={model.to_numpy(values['Root::command_norm']).item():.6f}")


if __name__ == "__main__":
    main()
