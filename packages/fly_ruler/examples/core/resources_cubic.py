"""非等距二维 cubic 表值、一阶 Jacobian 与外层二阶 AD。

运行：python packages/fly_ruler/examples/core/resources_cubic.py。
预期：在 (0.3, 0.4) 处输出值 0.111、梯度 [0.67, 0.33] 和
Hessian [[2.6, 1.4], [1.4, 0.6]]；另验证显式线性延拓在 x=2 时为6.272，
梯度为[5.88, 0]，与继续外推 x³ 得到8不同。
"""

import json

import casadi as ca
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


# #region cubic-declaration
@fr.block
def CubicTable() -> None:
    coords = fr.input("coords", 2)
    x = np.array([-1.0, -0.2, 0.5, 1.4])
    y = np.array([-0.8, 0.1, 0.7, 1.6])
    xx, yy = np.meshgrid(x, y, indexing="ij")
    table = fr.resource.interpolator(
        "loads", [x, y], xx**3 + xx**2 * yy + xx * yy**2, method="cubic"
    )
    fr.output("value", table(coords[0], coords[1]))
    # #region cubic-linear-extrapolation
    # 表内仍精确插值 x³；表外沿边界切线延拓，保留非零一阶梯度。
    tail = fr.resource.interpolator(
        "tail", [x], x**3, method="cubic", extrapolation="linear"
    )
    fr.output("tail", tail(coords[0]))
    # #endregion cubic-linear-extrapolation


@fr.system
def CubicSystem() -> None:
    coords = fr.input("coords", 2)
    table = CubicTable("table")
    coords >> table.coords
    fr.export(
        value=table.value,
        gain=fr.jacobian(output=table.value, wrt=table.coords),
        tail=table.tail,
    )


# #endregion cubic-declaration


def main() -> None:
    """编译公开 System，再对输出的 gain 求外层 Jacobian。"""
    program = compiler.prepare(
        CubicSystem.build("Root"), settings=ModelSettings(), context=OperationContext()
    )
    target_program = compiler.compile(
        program,
        target=targets.casadi,
        options=CompileOptions(),
        context=OperationContext(),
    )
    model = runtime.bind(target_program)
    # #region cubic-nested-ad
    coords = ca.SX.sym("coords", 2)
    empty = ca.SX.zeros(0, 1)
    named = model.sx.y.read(
        model.sx.continuous_fn(0.0, empty, empty, coords, empty).y, by="path"
    )
    gain = named["Root::gain"]
    evaluate = ca.Function(
        "evaluate",
        [coords],
        [named["Root::value"], gain, ca.jacobian(ca.vec(gain), coords)],
    )
    # #endregion cubic-nested-ad
    value, gradient, hessian = evaluate([0.3, 0.4])
    np.testing.assert_allclose(value, 0.111, atol=1e-12)
    np.testing.assert_allclose(gradient, [[0.67, 0.33]], atol=1e-12)
    np.testing.assert_allclose(hessian, [[2.6, 1.4], [1.4, 0.6]], atol=1e-12)
    # x=2 超出右端点1.4；边界切线为1.4³ + 3×1.4²×(2−1.4)。
    tail_fn = ca.Function(
        "tail",
        [coords],
        [named["Root::tail"], ca.jacobian(named["Root::tail"], coords)],
    )
    tail, tail_gradient = tail_fn([2.0, 0.4])
    np.testing.assert_allclose(tail, 6.272, atol=1e-12)
    np.testing.assert_allclose(tail_gradient, [[5.88, 0.0]], atol=1e-12)
    print(
        json.dumps(
            {
                "value": np.asarray(value).tolist(),
                "gradient": np.asarray(gradient).tolist(),
                "hessian": np.asarray(hessian).tolist(),
                "linear_tail": float(tail),
                "tail_gradient": np.asarray(tail_gradient).tolist(),
            }
        )
    )


if __name__ == "__main__":
    main()
