"""逐元素、三角、指数、角度和正则化运算的数值示例。"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import fly_ruler_core as fr


@fr.block
def ElementwiseOperations() -> None:
    x = fr.math.vector([-0.5, 0.5])
    positive = fr.math.vector([0.5, 1.5])
    fr.output("sin", fr.math.sin(x))
    fr.output("cos", fr.math.cos(x))
    fr.output("tan", fr.math.tan(x))
    fr.output("asin", fr.math.asin(x))
    fr.output("acos", fr.math.acos(x))
    fr.output("atan", fr.math.atan(x))
    fr.output("atan2", fr.math.atan2(x, positive))
    fr.output("sinh", fr.math.sinh(x))
    fr.output("cosh", fr.math.cosh(x))
    fr.output("tanh", fr.math.tanh(x))
    fr.output("asinh", fr.math.asinh(x))
    fr.output("acosh", fr.math.acosh(fr.math.vector([1.5, 2.0])))
    fr.output("atanh", fr.math.atanh(x))
    fr.output("exp", fr.math.exp(x))
    fr.output("log", fr.math.log(positive))
    fr.output("log10", fr.math.log10(positive))
    fr.output("sqrt", fr.math.sqrt(positive))
    fr.output("power", fr.math.power(positive, 2.0))
    fr.output("abs", fr.math.abs(x))
    fr.output("sign", fr.math.sign(x))
    fr.output("ceil", fr.math.ceil(x))
    fr.output("floor", fr.math.floor(x))
    fr.output("round", fr.math.round(x))
    fr.output("maximum", fr.math.max(x, 0.0))
    fr.output("minimum", fr.math.min(x, 0.0))
    fr.output("clip", fr.math.clip(x, -0.25, 0.25))
    fr.output("smooth_abs", fr.math.smooth_abs(x, epsilon=0.1))
    fr.output("smooth_norm", fr.math.smooth_norm(x, epsilon=0.1))
    fr.output("smooth_positive", fr.math.smooth_positive(x, epsilon=0.1))
    fr.output("smooth_clip", fr.math.smooth_clip(x, -0.25, 0.25, epsilon=0.1))
    fr.output(
        "regularized_divide",
        fr.math.regularized_divide(x, [0.0, 2.0], epsilon=0.1),
    )
    fr.output("smooth_sqrt", fr.math.smooth_sqrt(x, epsilon=0.1))
    fr.output("radians", fr.math.radians([0.0, 180.0]))
    fr.output("degrees", fr.math.degrees([0.0, 3.141592653589793]))
    fr.output("polyval", fr.math.polyval([1.0, 2.0, 1.0], x))
    fr.output("stop_gradient", fr.math.stop_gradient(x))
    fr.output("ste", fr.math.ste(x, positive))


@fr.system
def ElementwiseSystem() -> None:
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
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="产物目录；默认临时目录自动清理")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="flyruler-math-elementwise-") as temporary:
        artifact_dir = args.output or Path(temporary)
        artifact_dir.mkdir(parents=True, exist_ok=True)
        model = fr.Compiler(
            fr.CompilerSpec(artifact_dir=artifact_dir, cache_policy="rebuild")
        ).compile(ElementwiseSystem.build("Root"), target=fr.targets.numpy)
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
