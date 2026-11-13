"""用户自定义算子的注册、JAX 导数及新进程加载。

运行：python operators.py --output /tmp/operator-example [--backend jax] [--native]。
再次运行：python operators.py --load /tmp/operator-example/saved --backend jax。
需要所选后端；默认 NumPy 不要求 JAX/CasADi。每个进程显式注册提供者。
预期：三个输出为 [2.5, 8.5, 18.5]；JAX 的四方向导数使用用户自定义 JVP。
"""

from __future__ import annotations

import argparse
from collections.abc import Mapping
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import cast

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
from fly_ruler_core import operators as operator_providers
from fly_ruler_core.model import operators as ops
from fly_ruler_core.model.operators import StaticValue
from fly_ruler_core.operators import OperatorFunction
from fly_ruler_core.runtime import CasadiArray, JaxArray, NumpyArray
from fly_ruler_core.runtime.jax_config import JaxRuntimePolicy, configure_jax_runtime

# #region operator-definition
DEFINITION = ops.OperatorDefinition(
    id="examples.scaled_square",
    version="1",
    inputs=(ops.TensorSpec((3,)),),
    output=ops.TensorSpec((3,)),
    attributes={
        "scale": ops.AttributeSpec("float", default=2.0),
        "bias": ops.AttributeSpec("float", default=0.5),
    },
    contract="y = scale*x² + bias; JVP = 2*scale*x*dx, elementwise.",
)
# #endregion operator-definition


# #region operator-numpy
def numpy_factory(
    attributes: Mapping[str, StaticValue],
) -> OperatorFunction[NumpyArray]:
    """用 NumPy 实现数学定义，不把函数写入 IR。"""
    scale, bias = float(attributes["scale"]), float(attributes["bias"])

    def evaluate(x: NumpyArray) -> NumpyArray:
        return scale * x**2 + bias

    return evaluate


# #endregion operator-numpy


# #region operator-jax
def jax_factory(attributes: Mapping[str, StaticValue]) -> OperatorFunction[JaxArray]:
    """返回带用户自定义 JVP 的 JAX 函数。"""
    import jax
    import jax.numpy as jnp

    scale, bias = float(attributes["scale"]), float(attributes["bias"])

    @jax.custom_jvp
    def evaluate(x: JaxArray) -> JaxArray:
        # 演示用 stop_gradient 刻意切断普通 AD，以检验 custom JVP 确实被调用。
        # 这不改变原始值，导数规则仍精确等于该平方函数的数学导数。
        return scale * jax.lax.stop_gradient(jnp.square(x)) + bias

    @evaluate.defjvp
    def rule(
        primals: tuple[JaxArray], tangents: tuple[JaxArray]
    ) -> tuple[JaxArray, JaxArray]:
        (x,), (dx,) = primals, tangents
        return evaluate(x), 2.0 * scale * x * dx

    return evaluate


# #endregion operator-jax


# #region operator-casadi
def casadi_factory(
    attributes: Mapping[str, StaticValue],
) -> OperatorFunction[CasadiArray]:
    """CasADi 符号实现可生成自包含的 native C。"""
    scale, bias = float(attributes["scale"]), float(attributes["bias"])

    def evaluate(x: CasadiArray) -> CasadiArray:
        return scale * x**2 + bias

    return evaluate


# #endregion operator-casadi


# #region operator-registration
def register_provider(revision: str = "1") -> None:
    """应用启动时主动注册，artifact 不自动导入这个模块。"""
    operator_providers.register(
        DEFINITION,
        {
            "numpy": operator_providers.BackendImplementation(numpy_factory, revision),
            "jax": operator_providers.BackendImplementation(
                jax_factory,
                revision,
                frozenset({"value", "jvp", "vjp", "jit", "vmap"}),
                max_derivative_order=2,
            ),
            "casadi": operator_providers.BackendImplementation(
                casadi_factory,
                revision,
                frozenset({"value", "symbolic_ad", "codegen"}),
                max_derivative_order=2,
            ),
        },
    )


# #endregion operator-registration


@fr.block
def Square() -> None:
    """一个调用算子的普通 Block；变量布局仍由 Rust 计划决定。"""
    x = fr.input("x", (3,))
    # #region operator-call
    y = fr.math.call(DEFINITION, x, scale=2.0, bias=0.5)
    fr.output("y", y)
    # #endregion operator-call


# #region operator-system
@fr.system
def SquareSystem() -> None:
    """顶层仅连接和导出，不包含后端特例。"""
    x = fr.input("x", (3,))
    square = Square("square")
    x >> square.x
    fr.export(y=square.y)


# #endregion operator-system


# #region operator-jacobian
@fr.system
def SquareJacobianSystem() -> None:
    """查询算子的数学导数；JAX 使用提供者的 custom JVP。"""
    x = fr.input("x", (3,))
    square = Square("square")
    x >> square.x
    fr.export(y=square.y, gain=fr.jacobian(output=square.y, wrt=square.x))


# #endregion operator-jacobian


def run(
    output: Path,
    backend: str = "numpy",
    *,
    native: bool = False,
    load: Path | None = None,
) -> None:
    """注册后编译或加载模型，验证相同输出；可选实际 native 构建。"""
    register_provider()
    if backend == "jax":
        configure_jax_runtime(JaxRuntimePolicy(platforms=("cpu",), enable_x64=True))
    settings = ModelSettings()
    options = CompileOptions()
    context = OperationContext(store=output / "cache")
    # 路径恢复只绑定已经保存的目标，不借 --backend 隐式转换或重新编译。
    if load is not None:
        model = runtime.bind(load)
        if model.backend.name != backend:
            raise ValueError(
                f"保存目标为 {model.backend.name}，与 --backend {backend} 不同"
            )
    else:
        program = compiler.prepare(
            SquareSystem.build("Root"), settings=settings, context=context
        )
        if backend == "numpy":
            numpy_program = compiler.compile(
                program, target=targets.numpy, options=options, context=context
            )
            model = runtime.bind(numpy_program)
        elif backend == "jax":
            jax_program = compiler.compile(
                program, target=targets.jax, options=options, context=context
            )
            model = runtime.bind(jax_program)
        elif backend == "casadi":
            casadi_program = compiler.compile(
                program, target=targets.casadi, options=options, context=context
            )
            model = runtime.bind(casadi_program)
        else:
            raise ValueError("Example backend must be numpy, jax or casadi")
    host = (0.0, np.zeros(0), np.zeros(0), np.array([1.0, 2.0, 3.0]), np.zeros(0))
    np.testing.assert_allclose(
        np.asarray(model.to_numpy(model.continuous_fn(*host).y)).reshape(-1),
        np.array([2.5, 8.5, 18.5]),
    )
    if backend == "jax":
        import jax
        import jax.numpy as jnp

        jax_model = cast(runtime.RuntimeInstance[JaxArray], model)

        def evaluate(u: JaxArray) -> JaxArray:
            return jax_model.continuous_fn(
                0.0, jax_model.x.build(), jax_model.xd.build(), u, jax_model.p.default()
            ).y

        # #region operator-directions
        seeds = jnp.array(
            [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0], [1.0, -2.0, 3.0]]
        )
        value, push = jax.linearize(evaluate, jnp.array([1.0, 2.0, 3.0]))
        directions = jax.jit(jax.vmap(push))(seeds)
        np.testing.assert_allclose(directions, np.asarray(seeds) * [4.0, 8.0, 12.0])
        directions.block_until_ready()
        value.block_until_ready()
        # #endregion operator-directions
        print(f"custom JVP directions: {np.asarray(directions).tolist()}")
    if load is None:
        if backend == "numpy":
            artifacts.save(
                cast(runtime.RuntimeInstance[NumpyArray], model).target_program,
                output_dir=output / "saved",
            )
        elif backend == "jax":
            artifacts.save(
                cast(runtime.RuntimeInstance[JaxArray], model).target_program,
                output_dir=output / "saved",
            )
        else:
            artifacts.save(
                cast(runtime.CasadiModel, model).target_program,
                output_dir=output / "saved",
            )
    print(f"{backend} call: [2.5, 8.5, 18.5]")
    if native:
        program = compiler.prepare(
            SquareSystem.build("Root"), settings=settings, context=context
        )
        symbolic_program = compiler.compile(
            program, target=targets.casadi, options=options, context=context
        )
        symbolic = runtime.bind(symbolic_program)
        compiled_program = compiler.compile(
            symbolic.program,
            target=targets.NativeTarget(build=targets.NativeBuildOptions()),
            options=options,
            context=context,
        )
        compiled = runtime.bind(compiled_program)
        host = (0.0, np.zeros(0), np.zeros(0), np.array([1.0, 2.0, 3.0]), np.zeros(0))
        np.testing.assert_allclose(compiled.continuous_fn(*host).y, [2.5, 8.5, 18.5])
        artifacts.save(compiled.target_program, output_dir=output / "native")
        print("native call: [2.5, 8.5, 18.5]")


def main() -> None:
    """选择后端和保存/加载模式，默认用临时目录执行 NumPy。"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument(
        "--backend", default="numpy", choices=("numpy", "jax", "casadi")
    )
    parser.add_argument("--native", action="store_true")
    parser.add_argument("--load", type=Path)
    args = parser.parse_args()
    if args.output is not None:
        run(args.output, args.backend, native=args.native, load=args.load)
    else:
        with TemporaryDirectory(prefix="flyruler-operator-") as directory:
            run(Path(directory), args.backend, native=args.native, load=args.load)


if __name__ == "__main__":
    main()
