"""编译并检查基线模型的状态、输入、输出和生成信息。"""

from __future__ import annotations

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from fly_ruler_core import ModelSettings, OperationContext, compiler, runtime, targets

from __MODEL_PACKAGE__ import AircraftConfig, AircraftSystem


def run(output: Path) -> None:
    builder = AircraftSystem.build("Root", AircraftConfig())
    program = compiler.prepare(
        builder, settings=ModelSettings(integrator="rk4", dt=0.01)
    )
    target = compiler.compile(
        program,
        target=targets.numpy,
        context=OperationContext(store=output / "artifacts", cache="refresh"),
    )
    model = runtime.bind(target)
    print(f"n_x: {model.n_x}")
    if model.artifact is not None:
        print(f"artifact: {model.artifact.path}")
    print(f"IR sections: {tuple(model.program.system_ir)}")
    print(f"target backend: {model.target_program.description.backend}")
    print(f"runtime layout files: {tuple(model.artifact.files)}")
    print("states:")
    for path in model.x.keys:
        print(f"  {path}")
    print("inputs:")
    for path in model.u.keys:
        print(f"  {path}")
    print("outputs:")
    for path in model.y.keys:
        print(f"  {path}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, help="保留编译缓存的目录；省略时使用并清理临时目录。"
    )
    args = parser.parse_args()
    if args.output is not None:
        args.output.mkdir(parents=True, exist_ok=True)
        run(args.output)
        return
    with TemporaryDirectory(prefix="aircraft-inspect-") as directory:
        run(Path(directory))


if __name__ == "__main__":
    main()
