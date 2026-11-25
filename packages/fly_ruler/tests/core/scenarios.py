"""跨测试共享的合成模型与独立数值参考；不含测试执行逻辑。"""

import casadi as ca
import fly_ruler_core as core
import numpy as np
from fly_ruler_core import api as fr
from fly_ruler_core import runtime, targets
from numpy.typing import NDArray

MATRIX_GRIDS = [np.array([-1.0, 0.2, 2.0]), np.array([-2.0, 0.7, 1.5])]
_a, _b = np.meshgrid(*MATRIX_GRIDS, indexing="ij")
MATRIX_COEFFICIENTS = np.stack(
    [_a * _a + _b, _a * _b, _b * _b, _a + 2 * _b, _a * _a * _b], axis=-1
)

MATRIX_TABLE = np.zeros((3, 3, 4, 3))
MATRIX_TABLE[..., [0, 0, 2, 3, 3], [0, 2, 1, 0, 2]] = MATRIX_COEFFICIENTS


def make_matrix_product_system(table=False, query=False):
    @fr.block
    def Product():
        z = fr.input("z", 5 if table else 8)
        if table:
            matrices = fr.resource.matrix_table(
                "matrix", MATRIX_GRIDS, MATRIX_TABLE, sparse=True
            )
            matrix, x = matrices(z[0], z[1]), z[2:]
        else:
            # 动态符号项不能按一次值判零，普通矩阵表达保留全部导数。
            matrix = fr.math.matrix(
                [[z[0], 0, z[1]], [0, 0, 0], [0, z[2], 0], [z[3], 0, z[4]]],
                sparse=True,
            )
            x = z[5:]
        fr.output("value", matrix @ x)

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


def matrix_product_formula(values, x, cat):
    return cat(
        values[0] * x[0] + values[1] * x[2],
        0 * x[0],
        values[2] * x[1],
        values[3] * x[0] + values[4] * x[2],
    )


def matrix_product_reference(z, table, point):
    if not table:
        return matrix_product_formula(z[:5], z[5:], ca.vertcat)
    indices = [
        int(np.clip(np.searchsorted(g, q, side="right") - 1, 0, len(g) - 2))
        for g, q in zip(MATRIX_GRIDS, point, strict=False)
    ]
    i, j = indices
    a = (z[0] - MATRIX_GRIDS[0][i]) / np.diff(MATRIX_GRIDS[0])[i]
    b = (z[1] - MATRIX_GRIDS[1][j]) / np.diff(MATRIX_GRIDS[1])[j]
    values = (
        (1 - a) * (1 - b) * ca.DM(MATRIX_COEFFICIENTS[i, j])
        + a * (1 - b) * ca.DM(MATRIX_COEFFICIENTS[i + 1, j])
        + (1 - a) * b * ca.DM(MATRIX_COEFFICIENTS[i, j + 1])
        + a * b * ca.DM(MATRIX_COEFFICIENTS[i + 1, j + 1])
    )
    return matrix_product_formula(values, z[2:], ca.vertcat)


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
    *,
    context: core.OperationContext | None = None,
) -> runtime.CasadiModel:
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
        fr.effect("interpolated", interpolated)
        fr.dynamics({x: gain * x + u + interpolated})

    @fr.system
    def Sys() -> None:
        u = fr.input("u", 1)
        plant = Plant("plant")
        u >> plant.u
        fr.export(y=plant.y)

    program = core.compiler.prepare(
        Sys.build("Sys"),
        settings=core.ModelSettings(integrator="rk4", dt=0.01),
        context=context,
    )
    return runtime.bind(
        core.compiler.compile(program, target=targets.casadi, context=context)
    )


def native_vectors(
    model: runtime.CasadiModel,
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


@fr.block
def _CatalogPlant(include: bool) -> None:
    u = fr.input("u", 1)
    fr.output("y", u)
    if include:
        fr.effect("error", u, group="control", unit="m", description="跟踪误差")
        fr.effect("detail", 2 * u, group="allocation_debug")


@fr.system
def _CatalogBranch(include: bool) -> None:
    u = fr.input("u", 1)
    plant = _CatalogPlant("plant", include)
    u >> plant.u
    fr.export(y=plant.y)
    if include:
        fr.effect("command", plant.y, group="control", description="控制指令")
        fr.effect("residual", plant.y - u, group="allocation_debug")


@fr.system
def EffectCatalogSystem(include: bool = True) -> None:
    u = fr.input("u", 1)
    branch = _CatalogBranch("branch", include)
    u >> branch.u
    fr.export(y=branch.y)
    if include:
        fr.effect("summary", branch.y, group="control")
