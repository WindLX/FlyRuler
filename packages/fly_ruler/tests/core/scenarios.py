"""跨测试共享的合成模型与独立数值参考；不含测试执行逻辑。"""

from pathlib import Path

import casadi as ca
import fly_ruler_core as fr
import numpy as np
from numpy.typing import NDArray

SPARSE_ROWS = [0, 2, 2, 3, 5]
SPARSE_COLUMNS = [0, 2, 1, 0, 2]
SPARSE_GRIDS = [np.array([-1.0, 0.2, 2.0]), np.array([-2.0, 0.7, 1.5])]
_a, _b = np.meshgrid(*SPARSE_GRIDS, indexing="ij")
SPARSE_TABLE = np.stack(
    [_a * _a + _b, _a * _b, _b * _b, _a + 2 * _b, _a * _a * _b], axis=-1
)


def make_sparse_system(table=False, query=False):
    @fr.block
    def Product():
        z = fr.input("z", 5 if table else 8)
        pattern = fr.resource.sparse_pattern(
            "structure", shape=(4, 3), row_ptr=SPARSE_ROWS, columns=SPARSE_COLUMNS
        )
        if table:
            coefficients = fr.resource.interpolator(
                "coefficients", SPARSE_GRIDS, SPARSE_TABLE
            )
            values, x = coefficients(z[0], z[1]), z[2:]
        else:
            values, x = z[:5], z[5:]
        fr.output("value", fr.math.sparse_matvec(values, x, pattern=pattern))

    @fr.system
    def System():
        z = fr.input("z", 5 if table else 8)
        product = Product("product")
        z >> product.z
        if query:
            gain = fr.jacobian(output=product.value, wrt=product.z)
            fr.export(value=product.value, gain=gain)
        else:
            fr.export(value=product.value)

    return System.build("Root")


def sparse_formula(values, x, cat):
    return cat(
        values[0] * x[0] + values[1] * x[2],
        0 * x[0],
        values[2] * x[1],
        values[3] * x[0] + values[4] * x[2],
    )


def sparse_reference(z, table, point):
    if not table:
        return sparse_formula(z[:5], z[5:], ca.vertcat)
    indices = [
        int(np.clip(np.searchsorted(g, q, side="right") - 1, 0, len(g) - 2))
        for g, q in zip(SPARSE_GRIDS, point, strict=False)
    ]
    i, j = indices
    a = (z[0] - SPARSE_GRIDS[0][i]) / np.diff(SPARSE_GRIDS[0])[i]
    b = (z[1] - SPARSE_GRIDS[1][j]) / np.diff(SPARSE_GRIDS[1])[j]
    values = (
        (1 - a) * (1 - b) * ca.DM(SPARSE_TABLE[i, j])
        + a * (1 - b) * ca.DM(SPARSE_TABLE[i + 1, j])
        + (1 - a) * b * ca.DM(SPARSE_TABLE[i, j + 1])
        + a * b * ca.DM(SPARSE_TABLE[i + 1, j + 1])
    )
    return sparse_formula(values, z[2:], ca.vertcat)


@fr.block
def FlowPlant():
    x = fr.state("x", 1, default=[0.2])
    memory = fr.dstate("memory", 1, default=[0.1])
    u = fr.input("u", 1)
    gain = fr.param("gain", default=[0.7])
    fr.dynamics({x: fr.math.sin(x) + gain * u + memory + fr.time()})
    fr.next_step({memory: x}, sample_at="start")
    fr.output("y", x * x + memory)


@fr.system
def FlowSystem():
    u = fr.input("u", 1)
    plant = FlowPlant("plant")
    u >> plant.u
    fr.export(y=plant.y)


def make_native_model(
    *, cache_policy: fr.ArtifactCachePolicy = "reuse", artifact_dir: Path | None = None
) -> fr.CasadiModel:
    @fr.block
    def Plant() -> None:
        u = fr.input("u", 1)
        x = fr.state("x", 1)
        gain = fr.param("gain", default=[-2.0])
        table = fr.resource.interpolator(
            name="table",
            grid_points=[np.array([0.0, 1.0, 2.0])],
            values=np.array([0.0, 1.0, 4.0]),
        )
        interpolated = table(u)
        fr.output("y", 3.0 * x + 4.0 * u + interpolated)
        fr.effects(interpolated=interpolated)
        fr.dynamics({x: gain * x + u + interpolated})

    @fr.system
    def Sys() -> None:
        u = fr.input("u", 1)
        plant = Plant("plant")
        u >> plant.u
        fr.export(y=plant.y)

    return fr.Compiler(
        fr.CompilerSpec(
            integrator="rk4",
            dt=0.01,
            cache_policy=cache_policy,
            artifact_dir=artifact_dir or fr.CompilerSpec().artifact_dir,
        )
    ).compile(Sys.build("Sys"), target=fr.targets.casadi)


def native_vectors(
    model: fr.CasadiModel,
) -> tuple[
    NDArray[np.float64],
    NDArray[np.float64],
    NDArray[np.float64],
    NDArray[np.float64],
]:
    x = model.x.build({"Root.plant::x": [1.0]})
    xd = model.xd.build()
    u = model.u.build({"Root::u": [0.5]})
    p = model.p.build({"Root.plant::gain": [-2.0]})
    return (
        np.asarray(x, dtype=np.float64).reshape(-1),
        np.asarray(xd, dtype=np.float64).reshape(-1),
        np.asarray(u, dtype=np.float64).reshape(-1),
        np.asarray(p, dtype=np.float64).reshape(-1),
    )
