"""编译并检查基线模型的状态、输入、输出和生成信息。"""

from __future__ import annotations

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import fly_ruler_core as fr

from __MODEL_PACKAGE__ import AircraftConfig, AircraftSystem


def run(output: Path) -> None:
    builder = AircraftSystem.build("Root", AircraftConfig())
    model = fr.Compiler(
        fr.CompilerSpec(
            integrator="rk4",
            dt=0.01,
            artifact_dir=output / "artifacts",
            cache_policy="rebuild",
        )
    ).compile(builder, target=fr.targets.numpy)
    print(f"n_x: {model.n_x}")
    if model.artifact is not None:
        print(f"artifact: {model.artifact.path}")
    print(f"IR sections: {tuple(model.inspect.system_ir)}")
    print(f"generated source targets: {tuple(model.inspect.sources)}")
    print(f"runtime layout files: {tuple(model.inspect.runtime_files)}")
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
