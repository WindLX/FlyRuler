"""核心建模专题：声明 Block/System、连接层级、约束、effects 与 Jacobian。

运行：``python packages/fly_ruler/examples/core/dsl.py [--output 目录]``。
预期：输出 response=[2, 4]、effect=3；CasADi/JAX 给出对角控制效能矩阵。
"""

from __future__ import annotations

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal

import fly_ruler_core as fr


@fr.block
def GainBlock() -> None:
    command = fr.input("command", (2,))
    position = fr.state("position", (2,))
    response = position + 2.0 * command
    fr.dynamics({position: command})
    fr.constrain({position: fr.math.clip(position, -1.0, 1.0)})
    fr.effects(command_norm=fr.math.norm(command))
    fr.output("response", response)


@fr.system
def InnerSystem() -> None:
    command = fr.input("command", (2,))
    gain = GainBlock("gain")
    command >> gain.command
    fr.export(response=gain.response)


@fr.system
def RootSystem() -> None:
    command = fr.input("command", (2,))
    inner = InnerSystem("inner")
    command >> inner.command
    effectiveness = fr.jacobian(
        output=inner.response, wrt=command, name="effectiveness"
    )
    fr.effects(command_sum=fr.math.sum(command))
    fr.export(response=inner.response, effectiveness=effectiveness)


def show_model[ArrayT](model: fr.CompiledModel[ArrayT]) -> None:
    u = model.u.build({"Root::command": [1.0, 2.0]})
    result = model.continuous_fn(
        0.0, model.x.build(), model.xd.build(), u, model.p.build()
    )
    y = model.y.read(result.y, by="path")
    response = model.to_numpy(y["Root::response"]).reshape(-1).tolist()
    print(f"{model.backend.name}: response={response}")
    if model.backend.name != "numpy":
        effectiveness = model.to_numpy(y["Root::effectiveness"])
        print(f"{model.backend.name}: effectiveness={effectiveness}")
    effects = model.effects.read(result.effects, by="path")
    print(f"command_sum={model.to_numpy(effects['Root::command_sum']).item():g}")


def run(backend: Literal["casadi", "jax"], artifact_dir: Path) -> None:
    compiler = fr.Compiler(
        fr.CompilerSpec(dt=0.1, artifact_dir=artifact_dir, cache_policy="rebuild")
    )
    builder = RootSystem.build("Root")
    if backend == "casadi":
        show_model(compiler.compile(builder, target=fr.targets.casadi))
    else:
        fr.configure_jax_runtime(
            fr.JaxRuntimePolicy(platforms=("cpu",), enable_x64=True, preallocate=False)
        )
        show_model(compiler.compile(builder, target=fr.targets.jax))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, help="保存编译产物的目录；省略时自动清理"
    )
    args = parser.parse_args()
    if args.output is None:
        with TemporaryDirectory(prefix="flyruler-core-dsl-") as directory:
            run("casadi", Path(directory))
            run("jax", Path(directory) / "jax")
    else:
        args.output.mkdir(parents=True, exist_ok=True)
        run("casadi", args.output / "casadi")
        run("jax", args.output / "jax")


if __name__ == "__main__":
    main()
