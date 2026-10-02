"""一维/二维查找表、线性/三次插值及可搬迁编译资源包。"""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

import fly_ruler_core as fr
import numpy as np


@fr.block
def LookupTables() -> None:
    command = fr.input("command", (2,))
    linear = fr.resource.interpolator(
        "linear_scalar",
        [np.array([0.0, 1.0, 2.0])],
        np.array([0.0, 10.0, 20.0]),
    )
    vector_values = np.array([[0.0, 1.0], [10.0, 11.0], [20.0, 21.0]])
    vector = fr.resource.interpolator(
        "linear_vector",
        [np.array([0.0, 1.0, 2.0])],
        vector_values,
        n_out=2,
    )
    surface = fr.resource.interpolator(
        "linear_surface",
        [np.array([0.0, 1.0]), np.array([0.0, 2.0])],
        np.array([[0.0, 2.0], [10.0, 12.0]]),
    )
    cubic = fr.resource.interpolator(
        "cubic_scalar",
        [np.array([0.0, 1.0, 2.0, 3.0, 4.0])],
        np.array([0.0, 1.0, 8.0, 27.0, 64.0]),
        method="cubic",
    )
    fr.output("linear_scalar", linear(command[0]))
    fr.output("linear_vector", vector(command[0]))
    fr.output("linear_surface", surface(command[0], command[1]))
    fr.output("cubic_scalar", cubic(command[0]))


@fr.system
def LookupSystem() -> None:
    command = fr.input("command", (2,))
    lookup = LookupTables("lookup")
    command >> lookup.command
    fr.export(
        linear_scalar=lookup.linear_scalar,
        linear_vector=lookup.linear_vector,
        linear_surface=lookup.linear_surface,
        cubic_scalar=lookup.cubic_scalar,
    )


def evaluate(
    model: fr.CompiledModel[fr.NumpyArray], command: list[float]
) -> dict[str, list[float]]:
    result = model.continuous_fn(
        0.0,
        model.x.build(),
        model.xd.build(),
        model.u.build({"Root::command": command}),
        model.p.build(),
    )
    values = model.y.read(result.y, by="path")
    return {
        name: model.to_numpy(value).reshape(-1).tolist()
        for name, value in values.items()
    }


def run(artifact_dir: Path) -> dict[str, list[float]]:
    cache = artifact_dir / "cache"
    compiler = fr.Compiler(fr.CompilerSpec(artifact_dir=cache, cache_policy="rebuild"))
    model = compiler.compile(LookupSystem.build("Root"), target=fr.targets.numpy)
    saved = compiler.save(model, output_dir=artifact_dir / "saved")
    relocated = artifact_dir / "relocated"
    shutil.move(str(saved.path), relocated)
    shutil.rmtree(cache, ignore_errors=True)
    restored = fr.Compiler.load(relocated, target=fr.targets.numpy)
    return evaluate(restored, [1.5, 1.0])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, help="保留编译包的目录；默认临时目录自动清理"
    )
    args = parser.parse_args()
    with TemporaryDirectory(prefix="flyruler-resources-") as temporary:
        artifact_dir = args.output or Path(temporary)
        artifact_dir.mkdir(parents=True, exist_ok=True)
        print(json.dumps(run(artifact_dir), ensure_ascii=False))


if __name__ == "__main__":
    main()
