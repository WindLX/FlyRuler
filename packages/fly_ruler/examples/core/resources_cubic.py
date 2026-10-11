"""非等距二维 cubic 表值、一阶 Jacobian 与外层二阶 AD。

运行：python packages/fly_ruler/examples/core/resources_cubic.py。
预期：在 (0.3, 0.4) 处输出值 0.111、梯度 [0.67, 0.33] 和
Hessian [[2.6, 1.4], [1.4, 0.6]]；首末片外推使用同一表达式。
"""

import json

import casadi as ca
import fly_ruler_core as fr
import numpy as np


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


@fr.system
def CubicSystem() -> None:
    coords = fr.input("coords", 2)
    table = CubicTable("table")
    coords >> table.coords
    fr.export(value=table.value, gain=fr.jacobian(output=table.value, wrt=table.coords))


# #endregion cubic-declaration


def main() -> None:
    """编译公开 System，再对输出的 gain 求外层 Jacobian。"""
    model = fr.Compiler(fr.CompilerSpec(cache_policy="off")).compile(
        CubicSystem.build("Root")
    )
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
    print(
        json.dumps(
            {
                "value": np.asarray(value).tolist(),
                "gradient": np.asarray(gradient).tolist(),
                "hessian": np.asarray(hessian).tolist(),
            }
        )
    )


if __name__ == "__main__":
    main()
