"""保存模型、从搬迁路径恢复并实际执行；默认临时目录，--output 保留结果。"""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import fly_ruler_core as fr
import numpy as np

from __MODEL_PACKAGE__ import AircraftConfig, AircraftSystem, init


def run(output: Path) -> None:
    """模型默认值与数值设置随产物传递，不重新构造编译器。"""
    program = fr.compiler.prepare(
        AircraftSystem.build("Root", AircraftConfig()),
        settings=fr.ModelSettings(dt=0.01),
    )
    saved = fr.artifacts.save(program, output_dir=output / "saved")
    moved = output / "moved"
    saved.rename(moved)
    restored = fr.artifacts.read_program(moved)
    model = fr.runtime.bind(fr.compiler.compile(restored, target=fr.targets.numpy))
    x, xd, u, p = init(model)
    result = model.discrete_fn(0.0, x, xd, u, p)
    assert np.isfinite(model.to_numpy(result.x_next)).all()
    print(
        f"restored {restored.name}: dt={restored.settings.dt}, "
        f"next={model.to_numpy(result.x_next)}"
    )


def main() -> None:
    """使用独立输出目录保存演示，不覆盖已有模型。"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.output is not None:
        run(args.output)
    else:
        with TemporaryDirectory(prefix="aircraft-artifacts-") as directory:
            run(Path(directory))


if __name__ == "__main__":
    main()
