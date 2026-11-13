"""用统一矩阵表驱动稀疏乘积，核对查询 JVP 和内部调度的二阶导数。

运行 ``uv run python packages/fly_ruler/examples/core/sparse.py``。
使用 ``--output DIR`` 指定产物目录。
预期 value=[0.5, 6.0]、query_jvp=[1.0, 2.0]、scheduled_hessian=[2.0, 4.0]。
保存/加载后结果相同，无须手工准备 CSR/CSC 或选择查表优化开关。
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import casadi as ca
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


# #region matrix-table
@fr.block
def MatrixTableBlock() -> None:
    query = fr.input("query", 1)
    x = fr.input("x", 3)
    # 普通节点矩阵即可声明：所有节点均为零的位置才从内部存储删除。
    # 一维 linear 直接读取原节点；CasADi 所需通道排列由编译器在查询前准备。
    table = fr.resource.matrix_table(
        "A",
        [[0.0, 1.0]],
        [[[1.0, 0.0, 2.0], [0.0, 3.0, 4.0]], [[2.0, 0.0, 3.0], [0.0, 4.0, 5.0]]],
        sparse=True,
    )
    A = table(query)  # 逻辑形状始终是 (2, 3)，不是 nnz 向量。
    fr.output("value", A @ x)


@fr.system
def MatrixTableSystem() -> None:
    query = fr.input("query", 1)
    x = fr.input("x", 3)
    matrix = MatrixTableBlock("matrix")
    query >> matrix.query
    x >> matrix.x
    fr.export(value=matrix.value)


# #endregion matrix-table


def run(output: Path) -> dict[str, list[float]]:
    """比较 NumPy/CasADi 的值，检查可组合 AD 与持久化恢复。"""
    settings = ModelSettings()
    options = CompileOptions()
    context = OperationContext(store=output / "cache")
    source = MatrixTableSystem.build("Root")
    program = compiler.prepare(source, settings=settings, context=context)
    numpy_target_program = compiler.compile(
        program, target=targets.numpy, options=options, context=context
    )
    numpy_model = runtime.bind(numpy_target_program)
    program = compiler.prepare(source, settings=settings, context=context)
    target_program = compiler.compile(
        program, target=targets.casadi, options=options, context=context
    )
    model = runtime.bind(target_program)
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
    # #region sparse-internal-query
    # 即使 A 对 query 分段线性，query=s**2 仍会产生非零二阶链式项。
    s = ca.MX.sym("s")
    scheduled_inputs = model.mx.u.build(
        {"Root::query": s**2, "Root::x": [2.0, 3.0, -1.0]}
    )
    scheduled_y = model.mx.continuous_fn(
        0.0,
        model.mx.x.build(),
        model.mx.xd.build(),
        scheduled_inputs,
        model.mx.p.default(),
    ).y
    second = ca.Function(
        "scheduled_hessian", [s], [ca.jacobian(ca.jacobian(scheduled_y, s), s)]
    )
    hessian = model.to_numpy(second(0.5)).reshape(-1)
    np.testing.assert_allclose(hessian, [2.0, 4.0])
    # #endregion sparse-internal-query
    saved = artifacts.save(model.target_program, output_dir=output / "saved")
    restored = runtime.bind(saved)
    assert isinstance(restored, CasadiModel)
    restored_y = restored.continuous_fn(
        0.0, restored.x.build(), restored.xd.build(), u, restored.p.default()
    ).y
    np.testing.assert_allclose(restored_y, y)
    return {
        "value": model.to_numpy(y).reshape(-1).tolist(),
        "query_jvp": derivative.tolist(),
        "scheduled_hessian": hessian.tolist(),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("build/sparse"))
    print(json.dumps(run(parser.parse_args().output.resolve())))
