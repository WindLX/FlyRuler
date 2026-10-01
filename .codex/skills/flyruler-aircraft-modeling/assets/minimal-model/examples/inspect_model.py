"""Compile and inspect the baseline model layout."""

from __future__ import annotations

from typing import cast

import fly_ruler_core as fr

from __MODEL_PACKAGE__ import AircraftConfig, AircraftSystem


def main() -> None:
    builder = cast(fr.PyIrBuilder, AircraftSystem(AircraftConfig(), name="Root"))
    model = fr.Compiler(
        fr.CompilerSpec(backend=fr.backends.numpy, integrator="rk4", dt=0.01)
    ).compile(builder)
    print(f"n_x: {model.n_x}")
    if model.artifact is not None:
        print(f"artifact: {model.artifact.path}")
        print(f"topology: {model.artifact.file(fr.ArtifactFile.SYSTEM_IR)}")
        print(f"layout: {model.artifact.file(fr.ArtifactFile.LAYOUT)}")
    print("states:")
    for path in model.x.keys:
        print(f"  {path}")
    print("inputs:")
    for path in model.u.keys:
        print(f"  {path}")
    print("outputs:")
    for path in model.y.keys:
        print(f"  {path}")


if __name__ == "__main__":
    main()
