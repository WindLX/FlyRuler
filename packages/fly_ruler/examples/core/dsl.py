"""核心建模专题：声明 Block/System、连接层级、约束、effects 与 Jacobian。

运行：``python packages/fly_ruler/examples/core/dsl.py [--output 目录]``。
预期：输出 response=[2.0, 4.0]、command_sum=3；CasADi/JAX 给出对角控制效能矩阵。
脚本会依次用 CasADi 和 JAX 编译同一个系统，所以每个后端打印一组结果。
"""

from __future__ import annotations

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal

from fly_ruler_core import (
    CompileOptions,
    ModelSettings,
    OperationContext,
    compiler,
    runtime,
    targets,
)
from fly_ruler_core import api as fr
from fly_ruler_core.runtime.jax_config import JaxRuntimePolicy, configure_jax_runtime


# #region 01-declare-1
# 最小可用块：一个命令输入、一个连续状态，外加一路代数输出。
@fr.block
def GainBlock() -> None:
    r"""跟踪命令的**增益块**。

    输出为 $y = x + 2u$，连续状态满足 $\dot{x} = u$。
    描述随编译产物保存，Graph 使用 Markdown 和 KaTeX 展示。
    """
    command = fr.input("command", (2,))
    position = fr.state("position", (2,))
    # 输出由状态与命令线性组合而成，不会引入新的状态量。
    response = position + 2.0 * command
    # 连续时间导数：状态直接跟踪命令，即 position' = command。
    fr.dynamics({position: command})
    # 约束在积分之后把 position 夹到 [-1, 1]，这里用于演示限幅的表达方式。
    fr.constrain({position: fr.math.clip(position, -1.0, 1.0)})
    # effects 是旁路观测：不参与动力学，只随模型一起编译并单独读取。
    fr.effect("command_norm", fr.math.norm(command))
    fr.output("response", response)


# #endregion 01-declare-1


# #region 01-declare-2
# 子系统只负责连接与导出，把内部块的端口变成自己的端口。
@fr.system
def InnerSystem() -> None:
    """封装增益块，并导出其响应端口。"""
    command = fr.input("command", (2,))
    gain = GainBlock("gain")
    # >> 的方向就是数据流向：左边是源端口，右边是目标端口。
    command >> gain.command
    fr.export(response=gain.response)


# #endregion 01-declare-2


# #region 01-declare-3
# 顶层系统再补一条 jacobian，得到输出对输入的灵敏度。
@fr.system
def RootSystem() -> None:
    """组合增益子系统，并计算响应对命令的 Jacobian。"""
    command = fr.input("command", (2,))
    inner = InnerSystem("inner")
    command >> inner.command
    # jacobian 在编译期求 ∂response/∂command，本例应得到对角阵 diag(2, 2)。
    effectiveness = fr.jacobian(
        output=inner.response, wrt=command, name="effectiveness"
    )
    # 系统级 effects 与块级 effects 汇总进同一份输出集合。
    fr.effect("command_sum", fr.math.sum(command))
    fr.export(response=inner.response, effectiveness=effectiveness)


# #endregion 01-declare-3


def show_model[ArrayT](model: runtime.RuntimeInstance[ArrayT]) -> None:
    """用固定输入执行一次，打印输出与 effects。"""
    # 状态初值为零，命令取 [1, 2]，因此 response = 0 + 2*[1, 2] = [2, 4]。
    u = model.u.build({"Root::command": [1.0, 2.0]})
    result = model.continuous_fn(
        0.0, model.x.build(), model.xd.build(), u, model.p.build()
    )
    y = model.y.read(result.y, by="path")
    response = model.to_numpy(y["Root::response"]).reshape(-1).tolist()
    print(f"{model.backend.name}: response={response}")
    # 本例只编译 CasADi/JAX；NumPy 不支持活跃的系统级 jacobian 查询。
    if model.backend.name != "numpy":
        effectiveness = model.to_numpy(y["Root::effectiveness"])
        print(f"{model.backend.name}: effectiveness={effectiveness}")
    # effects 与 y 分开读取，路径同样使用 :: 分隔层级。
    effects = model.effects.read(result.effects, by="path")
    print(f"command_sum={model.to_numpy(effects['Root::command_sum']).item():g}")


def run(backend: Literal["casadi", "jax"], artifact_dir: Path) -> None:
    """在指定后端上编译并执行同一个系统。"""
    # 装饰器将 docstring 去除公共缩进后保存为公开的 description 属性。
    assert GainBlock.description.startswith("跟踪命令的**增益块**。")
    assert RootSystem.description == "组合增益子系统，并计算响应对命令的 Jacobian。"
    # dt 只影响离散函数的时间步；本例不做积分，仅提供一份统一的编译规格。
    settings = ModelSettings(dt=0.1)
    options = CompileOptions()
    context = OperationContext(store=artifact_dir, cache="refresh")
    builder = RootSystem.build("Root")
    if backend == "casadi":
        program = compiler.prepare(builder, settings=settings, context=context)
        show_model(
            runtime.bind(
                compiler.compile(
                    program, target=targets.casadi, options=options, context=context
                )
            )
        )
    else:
        # JAX 运行时策略必须在编译前配置；enable_x64 保证与 NumPy 同为双精度。
        configure_jax_runtime(
            JaxRuntimePolicy(platforms=("cpu",), enable_x64=True, preallocate=False)
        )
        program = compiler.prepare(builder, settings=settings, context=context)
        show_model(
            runtime.bind(
                compiler.compile(
                    program, target=targets.jax, options=options, context=context
                )
            )
        )


def main() -> None:
    """解析参数，并给两个后端准备各自独立的产物目录。"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, help="保存编译产物的目录；省略时自动清理"
    )
    args = parser.parse_args()
    if args.output is None:
        # 两个后端共用临时根目录下的不同子目录，避免缓存互相覆盖。
        with TemporaryDirectory(prefix="flyruler-core-dsl-") as directory:
            run("casadi", Path(directory))
            run("jax", Path(directory) / "jax")
    else:
        args.output.mkdir(parents=True, exist_ok=True)
        run("casadi", args.output / "casadi")
        run("jax", args.output / "jax")


if __name__ == "__main__":
    main()
