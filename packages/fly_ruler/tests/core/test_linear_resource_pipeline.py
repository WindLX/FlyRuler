"""一维直接查表与静态通道预排的计算流、共享消费者和高阶 AD。"""

import casadi as ca
import fly_ruler_core as core
import jax
import jax.numpy as jnp
import numpy as np
import pytest
from fly_ruler_core import api as fr
from fly_ruler_core import runtime, targets
from fly_ruler_core.codegen.casadi.resources import _build_linear_interpolant
from fly_ruler_core.model.assets import _PAYLOADS

from .codegen.compiler_support import compile_c

GRID = np.array([-1.0, 0.5, 2.0])
VALUES = np.array(
    [
        [[1, 0, 2, 0], [3, 4, 0, 5], [0, 6, 7, 8]],
        [[2, 0, -1, 0], [4, -2, 0, 1], [0, 8, 3, 9]],
        [[5, 0, 0, 0], [-1, 6, 0, 4], [0, 1, -2, 3]],
    ],
    dtype=float,
)


def shared_system(*, observe=True):
    @fr.block
    def Lookup():
        z = fr.input("z", 5)
        gain = fr.param("gain", 3, default=np.zeros(3))
        q = z[0] ** 2 + 0.1 * z[1]
        a = fr.resource.matrix_table("A", [GRID], VALUES, sparse=True)(q)
        product = a @ z[1:] + gain
        fr.output("product", product)
        if observe:
            # 普通通道表和第二种矩阵结构共享源数据，但不共享输出排列。
            channels = fr.resource.interpolator("channels", [GRID], VALUES)
            other = VALUES.copy()
            other[:, 1, 0] = 0
            b = fr.resource.matrix_table("B", [GRID], other, sparse=True)(q)
            fr.output("raw", channels(q))
            fr.output("matrix", a)
            fr.output("other", b @ z[1:])
            fr.output("reverse", a.T @ product)

    @fr.system
    def System():
        z = fr.input("z", 5)
        block = Lookup("lookup")
        z >> block.z
        fr.export(product=block.product)
        if observe:
            fr.export(
                raw=block.raw,
                matrix=block.matrix,
                other=block.other,
                reverse=block.reverse,
            )

    return System.build("Root")


def reference_outputs(model, variables, point):
    q = variables[0] ** 2 + 0.1 * variables[1]
    coordinate = point[0] ** 2 + 0.1 * point[1]
    cell = np.clip(np.searchsorted(GRID, coordinate, side="right") - 1, 0, 1)
    slope = (VALUES[cell + 1] - VALUES[cell]) / (GRID[cell + 1] - GRID[cell])
    a = ca.DM(VALUES[cell]) + (q - GRID[cell]) * ca.DM(slope)
    other = ca.MX(a) if isinstance(variables, ca.MX) else ca.SX(a)
    other[1, 0] = 0
    right = variables[1:5]
    product = a @ right + variables[5:]
    result = (
        ca.MX.zeros(model.n_y)
        if isinstance(variables, ca.MX)
        else ca.SX.zeros(model.n_y)
    )
    for name, expression in {
        "product": product,
        "matrix": ca.vec(a.T),
        "raw": ca.vec(a.T),
        "other": other @ right,
        "reverse": a.T @ product,
    }.items():
        result[model.y.slice_for("Root::" + name)] = expression
    return result


@pytest.mark.parametrize("nodes", [2, 5])
@pytest.mark.parametrize("channels", [1, 17, 4096])
def test_one_axis_has_one_data_interpolant_and_no_gather_map(nodes, channels):
    grid = np.linspace(0, 1, nodes) ** 2
    values = np.sin(np.arange(nodes * channels).reshape(nodes, channels) * 0.1)
    table = _build_linear_interpolant("direct", [grid], values.T.tolist())
    dependencies = table.find_functions(-1)
    assert [(f.class_name(), f.name()) for f in dependencies] == [
        ("LinearInterpolant", "direct_nodes")
    ]
    assert table.n_nodes() < 10


def test_static_csc_layout_is_prepared_before_query_not_on_dynamic_values():
    model = runtime.bind(
        core.compiler.compile(core.compiler.prepare(shared_system(observe=False)))
    )
    function = model.function_set.continuous
    tables = [f for f in function.find_functions(-1) if f.name().endswith("_A_nodes")]
    assert len(tables) == 1
    # 独立按列、再按行列举逻辑坐标，不能用被测布局的 channel_order 自证。
    entries = [
        (r, c) for c in range(4) for r in range(3) if np.any(VALUES[:, r, c] != 0)
    ]
    for node, point in enumerate(GRID):
        actual = np.asarray(tables[0](point)).reshape(-1)
        expected = np.array([VALUES[node, r, c] for r, c in entries])
        np.testing.assert_allclose(actual, expected)
    nnz = len(entries)
    permutations = []
    for f in function.find_functions(-1):
        if f.class_name() != "MXFunction":
            continue
        for i in range(f.n_instructions()):
            instruction = f.instruction_MX(i)
            if (
                instruction.op() == ca.OP_GETNONZEROS
                and instruction.nnz() == nnz
                and instruction.dep(0).nnz() == nnz
            ):
                permutations.append(str(instruction))
    assert not permutations, permutations


@pytest.mark.parametrize("symbol", ["SX", "MX"])
def test_one_axis_shared_layouts_and_internal_schedule_high_order_ad(symbol, tmp_path):
    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(),
        core.CompileOptions(),
        core.OperationContext(),
    )
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                shared_system(), settings=compiler_settings, context=compiler_context
            ),
            target=targets.casadi,
            options=compiler_options,
            context=compiler_context,
        )
    )
    variable = (ca.SX if symbol == "SX" else ca.MX).sym("v", 8)
    y = model.mx.continuous_fn(0.0, [], [], variable[:5], variable[5:]).y
    direction = ca.DM(np.linspace(-0.4, 0.6, 8))
    weights = ca.DM(np.linspace(0.2, 0.8, model.n_y))
    expressions = [
        y,
        ca.jacobian(y, variable),
        ca.jtimes(y, variable, direction),
        ca.jtimes(y, variable, weights, True),
        ca.jtimes(ca.gradient(ca.dot(y, y), variable), variable, direction),
    ]
    evaluate = ca.Function("scheduled", [variable], expressions)
    evaluate.save(str(tmp_path / "scheduled.casadi"))
    loaded = ca.Function.load(str(tmp_path / "scheduled.casadi"))
    generator = ca.CodeGenerator("scheduled.c")
    generator.add(evaluate)
    generator.generate(str(tmp_path) + "/")
    library = compile_c(tmp_path, [tmp_path / "scheduled.c"], name="scheduled").library
    native = ca.external("scheduled", str(library))
    for point in [
        [0.3, 1.2, -0.7, 0.4, 2.0, 1.0, -2.0, 0.3],
        [0.8, 1.2, -0.7, 0.4, 2.0, 1.0, -2.0, 0.3],
        [1.8, 1.2, -0.7, 0.4, 2.0, 1.0, -2.0, 0.3],
        [0.1, -5.0, -0.7, 0.4, 2.0, 1.0, -2.0, 0.3],
        [0.0, 5.0, -0.7, 0.4, 2.0, 1.0, -2.0, 0.3],
    ]:
        expected = reference_outputs(model, variable, point)
        oracle = ca.Function(
            "oracle",
            [variable],
            [
                expected,
                ca.jacobian(expected, variable),
                ca.jtimes(expected, variable, direction),
                ca.jtimes(expected, variable, weights, True),
                ca.jtimes(
                    ca.gradient(ca.dot(expected, expected), variable),
                    variable,
                    direction,
                ),
            ],
        )
        for candidate in [evaluate, loaded, native]:
            for actual, target in zip(candidate(point), oracle(point), strict=True):
                np.testing.assert_allclose(actual, target, rtol=2e-11, atol=2e-11)
    # 原始资源仍保留逐行通道顺序；后端排列不回写共享源数据。
    data = model.program.plan.resources["Root.lookup::A"]["data"]
    rows, columns = np.nonzero(np.any(VALUES != 0, axis=0))
    np.testing.assert_array_equal(
        _PAYLOADS.resolve(data["values"]), VALUES[:, rows, columns]
    )


@pytest.mark.parametrize(
    "target",
    [targets.numpy, targets.casadi, targets.jax, targets.NativeTarget()],
)
def test_shared_source_tables_keep_logical_order_after_save_load(target, tmp_path):
    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(),
        core.CompileOptions(),
        core.OperationContext(store=tmp_path / "cache"),
    )
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                shared_system(), settings=compiler_settings, context=compiler_context
            ),
            target=target,
            options=compiler_options,
            context=compiler_context,
        )
    )
    saved = core.artifacts.save(model.target_program, output_dir=tmp_path / "saved")
    loaded = runtime.bind(saved)
    point = np.array([0.8, 1.2, -0.7, 0.4, 2.0, 1.0, -2.0, 0.3])
    variable = ca.MX.sym("v", 8)
    oracle = ca.Function(
        "oracle", [variable], [reference_outputs(model, variable, point)]
    )
    for candidate in [model, loaded]:
        actual = candidate.continuous_fn(
            0.0, candidate.x.build(), candidate.xd.build(), point[:5], point[5:]
        ).y
        np.testing.assert_allclose(
            candidate.to_numpy(actual).reshape(-1),
            np.asarray(oracle(point)).reshape(-1),
            rtol=2e-11,
            atol=2e-11,
        )


def test_jax_shared_tables_internal_schedule_jvp_vjp_and_hvp():
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(shared_system()),
            target=targets.jax,
        )
    )
    point = np.array([0.8, 1.2, -0.7, 0.4, 2.0, 1.0, -2.0, 0.3])
    variable = ca.MX.sym("v", 8)
    expected = reference_outputs(model, variable, point)
    direction = np.linspace(-0.4, 0.6, 8)
    oracle = ca.Function(
        "oracle",
        [variable],
        [
            ca.jacobian(expected, variable),
            ca.jtimes(
                ca.gradient(ca.dot(expected, expected), variable),
                variable,
                ca.DM(direction),
            ),
        ],
    )

    def value(v):
        return model.continuous_fn(0.0, jnp.zeros(0), jnp.zeros(0), v[:5], v[5:]).y

    v = jnp.asarray(point)
    jacobian, hvp = [np.asarray(x) for x in oracle(point)]
    np.testing.assert_allclose(jax.jacfwd(value)(v), jacobian, rtol=2e-11, atol=2e-11)
    np.testing.assert_allclose(jax.jacrev(value)(v), jacobian, rtol=2e-11, atol=2e-11)
    _, tangent = jax.jvp(value, (v,), (jnp.asarray(direction),))
    np.testing.assert_allclose(tangent, jacobian @ direction, rtol=2e-11, atol=2e-11)
    weights = np.linspace(0.2, 0.8, model.n_y)
    _, pullback = jax.vjp(value, v)
    np.testing.assert_allclose(
        pullback(jnp.asarray(weights))[0], jacobian.T @ weights, rtol=2e-11, atol=2e-11
    )
    actual_hvp = jax.jvp(
        jax.grad(lambda v: jnp.sum(value(v) ** 2)), (v,), (jnp.asarray(direction),)
    )[1]
    np.testing.assert_allclose(actual_hvp, hvp.reshape(-1), rtol=2e-11, atol=2e-11)
