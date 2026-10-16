"""用同一张系数表驱动静态稀疏乘积，并核对查询方向导数。

运行 ``uv run python packages/fly_ruler/examples/core/sparse.py``。
使用 ``--output DIR`` 指定产物目录。
预期 value=[0.5, 6.0]，查询方向导数=[1.0, 2.0]，保存/加载后结果相同。
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import casadi as ca
import fly_ruler_core as fr
import numpy as np


# #region sparse-declaration
@fr.block
def ScheduledMatrix() -> None:
    query = fr.input("query", 1)
    x = fr.input("x", 3)
    # CSR 按行保存：(0,0)、(0,2)、(1,1)、(1,2)。系数不是结构的一部分。
    pattern = fr.resource.sparse_pattern(
        "pattern", shape=(2, 3), row_ptr=[0, 2, 4], columns=[0, 2, 1, 2]
    )
    coefficients = fr.resource.interpolator(
        "coefficients", [[0.0, 1.0]], [[1.0, 2.0, 3.0, 4.0], [2.0, 3.0, 4.0, 5.0]]
    )
    # values 和 x 都是动态输入；query 的导数穿过插值与稀疏乘积。
    values = coefficients(query)
    fr.output("value", fr.math.sparse_matvec(values, x, pattern=pattern))


@fr.system
def SparseSystem() -> None:
    query = fr.input("query", 1)
    x = fr.input("x", 3)
    matrix = ScheduledMatrix("matrix")
    query >> matrix.query
    x >> matrix.x
    fr.export(value=matrix.value)


# #endregion sparse-declaration


def run(output: Path) -> dict[str, list[float]]:
    """比较 NumPy/CasADi 的值，检查可组合 AD 与持久化恢复。"""
    compiler = fr.Compiler(fr.CompilerSpec(artifact_dir=output / "cache"))
    source = SparseSystem.build("Root")
    numpy_model = compiler.compile(source, target=fr.targets.numpy)
    model = compiler.compile(source, target=fr.targets.casadi)
    u = model.u.build({"Root::query": [0.5], "Root::x": [2.0, 3.0, -1.0]})
    y = model.continuous_fn(
        0.0, model.x.build(), model.xd.build(), u, model.p.default()
    ).y
    numpy_y = numpy_model.continuous_fn(
        0.0,
        numpy_model.x.build(),
        numpy_model.xd.build(),
        model.to_numpy(u).reshape(-1),
        numpy_model.p.default(),
    ).y
    np.testing.assert_allclose(model.to_numpy(y).reshape(-1), numpy_y)
    # #region sparse-ad
    # 使用公开变量布局构造方向，避免依赖 u 中端口的排序。
    z = ca.MX.sym("u", model.n_u)
    symbolic_y = model.mx.continuous_fn(
        0.0, model.mx.x.build(), model.mx.xd.build(), z, model.mx.p.default()
    ).y
    direction = model.u.build({"Root::query": [1.0], "Root::x": [0.0, 0.0, 0.0]})
    jvp = ca.Function("query_jvp", [z], [ca.jtimes(symbolic_y, z, direction)])
    derivative = model.to_numpy(jvp(u)).reshape(-1)
    np.testing.assert_allclose(derivative, [1.0, 2.0])
    # #endregion sparse-ad
    saved = compiler.save(model, output_dir=output / "saved")
    restored = compiler.load(saved.path, target=fr.targets.casadi)
    restored_y = restored.continuous_fn(
        0.0, restored.x.build(), restored.xd.build(), u, restored.p.default()
    ).y
    np.testing.assert_allclose(restored_y, y)
    return {
        "value": model.to_numpy(y).reshape(-1).tolist(),
        "query_jvp": derivative.tolist(),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("build/sparse"))
    print(json.dumps(run(parser.parse_args().output.resolve())))
