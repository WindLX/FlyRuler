"""逐元素、三角、指数、角度与正则化算子的数值示例。

输入是常量向量，运行：``python math_elementwise.py [--output 目录]``。
预期：打印一行 JSON，含 37 路输出。例如 sin=[-0.4794, 0.4794]、
radians=[0.0, 3.14159]、degrees=[0.0, 180.0]、polyval=[0.25, 2.25]。
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from fly_ruler_core import (
    CompileOptions,
    ModelSettings,
    OperationContext,
    compiler,
    runtime,
    targets,
)
from fly_ruler_core import api as fr


# 所有算子都在常量向量上求值，用于逐项核对数值与定义域。
@fr.block
def ElementwiseOperations() -> None:
    # x 取值落在 [-0.5, 0.5]，同时满足 asin/acos/atanh 的定义域 |x| < 1。
    x = fr.math.vector([-0.5, 0.5])
    # positive 全为正数，供 log 族与 sqrt/power 使用。
    positive = fr.math.vector([0.5, 1.5])
    # 三角函数按弧度计算，输出与输入同形状。
    fr.output("sin", fr.math.sin(x))
    fr.output("cos", fr.math.cos(x))
    fr.output("tan", fr.math.tan(x))
    # 反三角函数返回弧度；atan2(y, x) 用两参数确定象限。
    fr.output("asin", fr.math.asin(x))
    fr.output("acos", fr.math.acos(x))
    fr.output("atan", fr.math.atan(x))
    fr.output("atan2", fr.math.atan2(x, positive))
    # 双曲函数；acosh 的自变量必须不小于 1，所以单独取 [1.5, 2.0]。
    fr.output("sinh", fr.math.sinh(x))
    fr.output("cosh", fr.math.cosh(x))
    fr.output("tanh", fr.math.tanh(x))
    fr.output("asinh", fr.math.asinh(x))
    fr.output("acosh", fr.math.acosh(fr.math.vector([1.5, 2.0])))
    fr.output("atanh", fr.math.atanh(x))
    # 指数与对数：log 族只接受正数，log10 是常用对数。
    fr.output("exp", fr.math.exp(x))
    fr.output("log", fr.math.log(positive))
    fr.output("log10", fr.math.log10(positive))
    fr.output("sqrt", fr.math.sqrt(positive))
    fr.output("power", fr.math.power(positive, 2.0))
    # abs/sign 处理符号，ceil/floor/round 做取整，maximum/minimum 与标量逐元素比较。
    fr.output("abs", fr.math.abs(x))
    fr.output("sign", fr.math.sign(x))
    fr.output("ceil", fr.math.ceil(x))
    fr.output("floor", fr.math.floor(x))
    fr.output("round", fr.math.round(x))
    fr.output("maximum", fr.math.max(x, 0.0))
    fr.output("minimum", fr.math.min(x, 0.0))
    fr.output("clip", fr.math.clip(x, -0.25, 0.25))
    # 下面这批是正则化版本：epsilon 越小越接近原算子，同时保留可微性。
    fr.output("smooth_abs", fr.math.smooth_abs(x, epsilon=0.1))
    fr.output("smooth_norm", fr.math.smooth_norm(x, epsilon=0.1))
    fr.output("smooth_positive", fr.math.smooth_positive(x, epsilon=0.1))
    fr.output("smooth_clip", fr.math.smooth_clip(x, -0.25, 0.25, epsilon=0.1))
    fr.output(
        "regularized_divide",
        fr.math.regularized_divide(x, [0.0, 2.0], epsilon=0.1),
    )
    fr.output("smooth_sqrt", fr.math.smooth_sqrt(x, epsilon=0.1))
    # 角度换算：radians 把角度化弧度，degrees 把弧度化角度。
    fr.output("radians", fr.math.radians([0.0, 180.0]))
    fr.output("degrees", fr.math.degrees([0.0, 3.141592653589793]))
    # polyval 的系数按最高次到常数项排列，[1, 2, 1] 即 x² + 2x + 1。
    fr.output("polyval", fr.math.polyval([1.0, 2.0, 1.0], x))
    # stop_gradient 只影响反向传播，前向数值不变。
    fr.output("stop_gradient", fr.math.stop_gradient(x))
    # ste 前向取第一个实参，反向用第二个实参的梯度。
    fr.output("ste", fr.math.ste(x, positive))


@fr.system
def ElementwiseSystem() -> None:
    # 无输入端口的纯常量系统，export 后每个算子对应一路输出。
    operations = ElementwiseOperations("operations")
    fr.export(
        sin=operations.sin,
        cos=operations.cos,
        tan=operations.tan,
        asin=operations.asin,
        acos=operations.acos,
        atan=operations.atan,
        atan2=operations.atan2,
        sinh=operations.sinh,
        cosh=operations.cosh,
        tanh=operations.tanh,
        asinh=operations.asinh,
        acosh=operations.acosh,
        atanh=operations.atanh,
        exp=operations.exp,
        log=operations.log,
        log10=operations.log10,
        sqrt=operations.sqrt,
        power=operations.power,
        abs=operations.abs,
        sign=operations.sign,
        ceil=operations.ceil,
        floor=operations.floor,
        round=operations.round,
        maximum=operations.maximum,
        minimum=operations.minimum,
        clip=operations.clip,
        smooth_abs=operations.smooth_abs,
        smooth_norm=operations.smooth_norm,
        smooth_positive=operations.smooth_positive,
        smooth_clip=operations.smooth_clip,
        regularized_divide=operations.regularized_divide,
        smooth_sqrt=operations.smooth_sqrt,
        radians=operations.radians,
        degrees=operations.degrees,
        polyval=operations.polyval,
        stop_gradient=operations.stop_gradient,
        ste=operations.ste,
    )


def main() -> None:
    """编译到 NumPy 后端，展示 CasADi 暂不支持的 stop-gradient 算子。"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="产物目录；默认临时目录自动清理")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="flyruler-math-elementwise-") as temporary:
        artifact_dir = args.output or Path(temporary)
        artifact_dir.mkdir(parents=True, exist_ok=True)
        program = compiler.prepare(
            ElementwiseSystem.build("Root"),
            settings=ModelSettings(),
            context=OperationContext(store=artifact_dir, cache="refresh"),
        )
        target_program = compiler.compile(
            program,
            target=targets.numpy,
            options=CompileOptions(),
            context=OperationContext(store=artifact_dir, cache="refresh"),
        )
        model = runtime.bind(target_program)
        # 无状态、无输入，空赋值即可求值。
        result = model.continuous_fn(
            0.0, model.x.build(), model.xd.build(), model.u.build(), model.p.build()
        )
        values = model.y.read(result.y, by="path")
        # 输出名即算子名，便于把 JSON 的键与上面的调用逐一对上。
        print(
            json.dumps(
                {
                    name: model.to_numpy(value).reshape(model.y.info(name).dim).tolist()
                    for name, value in values.items()
                }
            )
        )


if __name__ == "__main__":
    main()
