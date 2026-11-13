"""核心表达式专题：Signal math、向量 shape 与插值资源。

运行：``python packages/fly_ruler/examples/core/expressions.py [--output 目录]``。
预期：对输入 [0.5, 1.5] 输出插值后的标量与二维范数。
表在 V0 方向取 [0, 1]、V1 方向取 [0, 2]，多线性插值得到 response=2.5；
command_norm 是 sqrt(0.5² + 1.5²)，约等于 1.581139。
"""

from __future__ import annotations

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from fly_ruler_core import (
    CompileOptions,
    ModelSettings,
    OperationContext,
    compiler,
    runtime,
    targets,
)
from fly_ruler_core import api as fr


# #region 02-expressions-1
# 块内声明输入端口与插值资源，再用表达式把两者组合成输出。
@fr.block
def TableLookup() -> None:
    command = fr.input("command", (2,))
    # 二维表按顺序接收两个自变量：V0 采样 [0, 1]，V1 采样 [0, 2]。
    # values 的形状 (2, 2) 与网格长度一一对应，缺省按多线性插值求值。
    table = fr.resource.interpolator(
        name="response_table",
        grid_points=[np.array([0.0, 1.0]), np.array([0.0, 2.0])],
        values=np.array([[0.0, 2.0], [2.0, 4.0]]),
    )
    # table(x, y) 的调用顺序必须与 grid_points 一致，即先 V0 后 V1。
    response = table(command[0], command[1])
    # 标量端口显式声明 dim=(1,)，避免下游按未知形状推断。
    fr.output("response", response, dim=(1,))
    # 二维范数是 sqrt(u0² + u1²)，对命令向量给出整体幅值。
    fr.output("command_norm", fr.math.norm(command), dim=(1,))


@fr.system
def LookupSystem() -> None:
    command = fr.input("command", (2,))
    lookup = TableLookup("lookup")
    command >> lookup.command
    fr.export(response=lookup.response, command_norm=lookup.command_norm)


# #endregion 02-expressions-1


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, help="产物目录；省略时使用自动清理的临时目录"
    )
    args = parser.parse_args()
    # 临时目录承载编译缓存，进程退出后自动清理。
    with TemporaryDirectory(prefix="flyruler-expressions-") as temporary:
        artifact_dir = args.output or Path(temporary)
        artifact_dir.mkdir(parents=True, exist_ok=True)
        program = compiler.prepare(
            LookupSystem.build("Root"),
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
        # continuous_fn 返回 NamedTuple，字段顺序是 (xdot, xd_next, y, effects)，
        # 下标 2 即输出向量 y。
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
