"""一维/二维查找表、线性/三次插值及可搬迁编译资源包。

运行：``python packages/fly_ruler/examples/core/resources.py [--output 目录]``。
预期：打印一行 JSON，四个端口给出 command=[1.5, 1.0] 处的查表结果。运行过程还会
把编译包移动到新目录并在删除缓存后重新加载，验证资源包可以整体搬迁。
"""

from __future__ import annotations

import argparse
import json
import shutil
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
from fly_ruler_core.runtime import CasadiModel


# 同一个块里放四张表，分别覆盖一维标量、一维多输出、二维曲面和三次插值。
@fr.block
def LookupTables() -> None:
    command = fr.input("command", (2,))
    # 一维表：网格 [0, 1, 2] 对应取值 [0, 10, 20]，等价于线性函数 10*x。
    linear = fr.resource.interpolator(
        "linear_scalar",
        [np.array([0.0, 1.0, 2.0])],
        np.array([0.0, 10.0, 20.0]),
    )
    # n_out=2 表示每个网格点给出两个输出分量；values 的行数必须等于网格点数。
    vector_values = np.array([[0.0, 1.0], [10.0, 11.0], [20.0, 21.0]])
    vector = fr.resource.interpolator(
        "linear_vector",
        [np.array([0.0, 1.0, 2.0])],
        vector_values,
        n_out=2,
    )
    # 二维表按 (V0, V1) 顺序取网格，values[i][j] 对应 V0=grid0[i]、V1=grid1[j]。
    surface = fr.resource.interpolator(
        "linear_surface",
        [np.array([0.0, 1.0]), np.array([0.0, 2.0])],
        np.array([[0.0, 2.0], [10.0, 12.0]]),
    )
    # method="cubic" 使用三次插值；采样点取自 x³，便于观察曲线重建精度。
    cubic = fr.resource.interpolator(
        "cubic_scalar",
        [np.array([0.0, 1.0, 2.0, 3.0, 4.0])],
        np.array([0.0, 1.0, 8.0, 27.0, 64.0]),
        method="cubic",
    )
    # 前三个端口都以 command[0] 为自变量，linear_surface 额外使用 command[1]。
    fr.output("linear_scalar", linear(command[0]))
    fr.output("linear_vector", vector(command[0]))
    fr.output("linear_surface", surface(command[0], command[1]))
    fr.output("cubic_scalar", cubic(command[0]))


@fr.system
def LookupSystem() -> None:
    command = fr.input("command", (2,))
    lookup = LookupTables("lookup")
    command >> lookup.command
    # 系统层把命令向量接到块的 command 端口，再把四路结果提升为对外输出。
    fr.export(
        linear_scalar=lookup.linear_scalar,
        linear_vector=lookup.linear_vector,
        linear_surface=lookup.linear_surface,
        cubic_scalar=lookup.cubic_scalar,
    )


def evaluate[ArrayT](
    model: runtime.RuntimeInstance[ArrayT], command: list[float]
) -> dict[str, list[float]]:
    """执行一次编译模型，把输出整理成 名称 → 列表 的映射。"""
    # 输入按端口路径赋值，command 是长度 2 的向量。
    result = model.continuous_fn(
        0.0,
        model.x.build(),
        model.xd.build(),
        model.u.build({"Root::command": command}),
        model.p.build(),
    )
    # 输出按 :: 路径读取，再统一转成 Python 列表，便于直接 JSON 序列化。
    values = model.y.read(result.y, by="path")
    return {
        name: model.to_numpy(value).reshape(-1).tolist()
        for name, value in values.items()
    }


def run(artifact_dir: Path) -> dict[str, list[float]]:
    """编译、保存、搬迁并在删除缓存后重新加载，验证资源包自包含。"""
    cache = artifact_dir / "cache"
    # 第一次编译写入 cache/，产物的二进制里已经嵌入四张查找表的全部数据。
    settings = ModelSettings()
    options = CompileOptions()
    context = OperationContext(store=cache, cache="refresh")
    program = compiler.prepare(
        LookupSystem.build("Root"), settings=settings, context=context
    )
    target_program = compiler.compile(
        program, target=targets.casadi, options=options, context=context
    )
    model = runtime.bind(target_program)
    # save 把模型与资源打包到 saved/ 目录，供其它进程或机器直接加载。
    saved = artifacts.save(model.target_program, output_dir=artifact_dir / "saved")
    relocated = artifact_dir / "relocated"
    # 把整个包移动到 relocated/，再删掉编译缓存，排除对构建现场的依赖。
    shutil.move(str(saved), relocated)
    shutil.rmtree(cache, ignore_errors=True)
    # load 只读搬迁后的包，不需要重新编译，也不需要原来的 cache 目录。
    restored = runtime.bind(relocated)
    assert isinstance(restored, CasadiModel)
    # 用搬迁后的模型求值，结果应与原地编译完全一致。
    return evaluate(restored, [1.5, 1.0])


def main() -> None:
    """解析参数并打印四个端口的求值结果。"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, help="保留编译包的目录；默认临时目录自动清理"
    )
    args = parser.parse_args()
    # 省略 --output 时使用临时目录，退出后整棵目录树被删除。
    with TemporaryDirectory(prefix="flyruler-resources-") as temporary:
        artifact_dir = args.output or Path(temporary)
        artifact_dir.mkdir(parents=True, exist_ok=True)
        print(json.dumps(run(artifact_dir), ensure_ascii=False))


if __name__ == "__main__":
    main()
