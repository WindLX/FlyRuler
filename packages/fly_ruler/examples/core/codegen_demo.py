"""Compile a small core model into scalar and batched native modules."""

from __future__ import annotations

import fly_ruler_core as fr
import numpy as np


@fr.block
def Plant():
    u = fr.input("u", 1)
    x = fr.state("x", 1)
    fr.output("y", x)
    fr.dynamics({x: -2.0 * x + u})


@fr.system
def System():
    u = fr.input("u", 1)
    plant = Plant("plant")
    u >> plant.u
    fr.export(y=plant.y)


def main() -> None:
    model = fr.Compiler(fr.CompilerSpec(integrator="rk4", dt=0.01)).compile(
        System.build("System"), target=fr.targets.casadi
    )
    x = np.asarray(model.x.build({"Root.plant::x": [1.0]}), dtype=float).reshape(-1)
    xd = np.asarray(model.xd.build(), dtype=float).reshape(-1)
    u = np.asarray(model.u.build({"Root::u": [0.5]}), dtype=float).reshape(-1)
    p = np.asarray(model.p.build(), dtype=float).reshape(-1)

    compiler = fr.Compiler(fr.CompilerSpec(integrator="rk4", dt=0.01))
    native = compiler.convert(model, target=fr.targets.NativeTarget())
    x_next, _, y, _ = native.discrete_fn(0.0, x, xd, u, p)
    print(f"native artifact: {native.artifact.path if native.artifact else 'memory'}")
    print(f"x_next={x_next}, y={y}")

    batched = compiler.convert(
        model, target=fr.targets.NativeBatchTarget(batch_size=8, num_threads=4)
    )
    result = batched.discrete_fn(
        0.0,
        np.tile(x, (8, 1)),
        np.zeros((8, 0)),
        np.tile(u, (8, 1)),
        np.zeros((8, 0)),
    )
    print(f"batched x shape={result[0].shape}, y shape={result[2].shape}")


if __name__ == "__main__":
    main()
