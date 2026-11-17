"""一维矩阵表向量消费避免整矩阵物化，值与高阶 AD 保持。"""

import casadi as ca
import fly_ruler_core as core
import numpy as np
import pytest
from fly_ruler_core import api as fr
from fly_ruler_core import runtime, targets
from fly_ruler_core.codegen.casadi.native_lowering import _lower_native_program
from fly_ruler_core.codegen.casadi.native_resources import (
    _add_interpolation,
    _build_linear_matrix_product,
    _NativeResourcePlan,
)
from fly_ruler_core.codegen.casadi.units import _emit_c_units
from fly_ruler_core.codegen.options import CompileOptions

from .codegen.compiler_support import compile_c


@pytest.mark.parametrize("strategy", ["node_products", "row_interpolation"])
@pytest.mark.parametrize("sparse", [False, True])
def test_fused_kernel_value_and_third_ad_in_generated_c(strategy, sparse, tmp_path):
    grid = np.array([-1.0, 0.3, 2.0])
    a = np.array([[0.0, 0.0, 3.0], [0.0, 4.0, 0.0]])
    b = np.array([[1.0, 0.0, 0.0], [0.0, 0.0, 0.0]])
    table = a[None] + grid[:, None, None] * b
    plan = _NativeResourcePlan()
    pointers = None
    columns = None
    if sparse:
        values = table[:, [0, 0, 1], [0, 2, 1]]
        pointers = np.array([0, 2, 3], dtype=np.int64)
        offsets = plan.add("A", "ptr", pointers[:-1])
        columns = plan.add("A", "cols", np.array([0, 2, 1]))
    else:
        values = table
        offsets = plan.add("A", "rows", np.arange(2) * 3)
    layout = _add_interpolation(plan, "A", [grid], values)
    plan.seal()
    kernel = _build_linear_matrix_product(
        "fused",
        plan,
        layout,
        (2, 3),
        offsets,
        pointers=pointers,
        columns=columns,
        strategy=strategy,
    )
    x = ca.MX.sym("x", 3)
    y = kernel(x[0] ** 2, x, plan.symbol)
    ref = ca.vertcat(x[0] ** 3 + 3 * x[2], 4 * x[1])
    outputs = []
    expected = []
    for _ in range(4):
        outputs.append(y)
        expected.append(ref)
        y = ca.jacobian(ca.vec(y), x)
        ref = ca.jacobian(ca.vec(ref), x)
    f = ca.Function("jet", [x, plan.symbol], outputs, {"is_diff_in": [True, False]})
    oracle = ca.Function("oracle", [x], expected)
    units = _emit_c_units([f], tmp_path, resource_abi_version=1, symbol_prefix="probe_")
    built = compile_c(tmp_path, [tmp_path / p for p in units.sources], name="fused")
    native = ca.external("probe_jet", str(built.library))
    for value in [-2.0, 0.0, np.sqrt(0.3), 1.0, 2.0]:
        point = [value, 0.7, -0.3]
        for actual, reference in zip(
            native(point, plan.array()), oracle(point), strict=True
        ):
            np.testing.assert_allclose(actual, reference, atol=1e-10)
    assert units.workspaces["jet"][3] < 5000


def system(*, sparse=False, observe_matrix=False, double=False, scale=1.0):
    nodes = np.array([-1.0, 0.3, 2.0])
    values = np.zeros((3, 2, 3))
    values[:, 0, 0] = nodes
    values[:, 0, 2] = 3
    values[:, 1, 1] = 4
    values *= scale

    @fr.block
    def B():
        z = fr.input("z", 3)
        p = fr.param("p", default=2.0)
        table = fr.resource.matrix_table("A", [nodes], values, sparse=sparse)
        matrix = table(z[0] ** 2 + 0.1 * p)
        y = matrix @ (z * p)
        if double:
            y = y + matrix @ (z + 1)
        fr.output("y", y)
        if observe_matrix:
            fr.output("A", matrix)

    @fr.system
    def S():
        z = fr.input("z", 3)
        b = B("b")
        z >> b.z
        fr.export(y=b.y, **({"A": b.A} if observe_matrix else {}))

    return S.build("Root")


@pytest.mark.parametrize("sparse", [False, True])
@pytest.mark.parametrize("mode", ["external_npz", "embedded"])
def test_public_native_fuses_vector_and_keeps_parameter_ad(sparse, mode, tmp_path):
    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(),
        core.CompileOptions(),
        core.OperationContext(store=tmp_path / "cache"),
    )
    base = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                system(sparse=sparse),
                settings=compiler_settings,
                context=compiler_context,
            ),
            target=targets.casadi,
            options=compiler_options,
            context=compiler_context,
        )
    )
    lowered, plan = _lower_native_program(
        base.program.plan,
        base.layout,
        base.settings,
        base.function_set.graph,
        options=CompileOptions(
            prune_unused=base.target_program.description.prune_unused
        ),
    )
    assert plan is not None
    assert lowered.observe is not None
    assert any(
        "native_product_" in f.name() for f in lowered.observe.find_functions(-1)
    )
    z = ca.MX.sym("z", 4)
    actual = lowered.observe(0.0, [], [], z[:3], z[3], plan.symbol)
    ref = z[3] * ca.vertcat((z[0] ** 2 + 0.1 * z[3]) * z[0] + 3 * z[2], 4 * z[1])
    for _ in range(4):
        jet = ca.Function(
            "mixed_jet", [z, plan.symbol], [actual, ref], {"is_diff_in": [True, False]}
        )
        a, b = jet([0.5, 0.7, -0.3, 2.0], plan.array())
        np.testing.assert_allclose(a, b, atol=1e-10)
        actual = ca.jacobian(ca.vec(actual), z)
        ref = ca.jacobian(ca.vec(ref), z)
    native = runtime.bind(
        core.compiler.compile(
            base.program,
            target=targets.NativeTarget(resource_mode=mode),
            context=compiler_context,
            options=CompileOptions(
                prune_unused=base.target_program.description.prune_unused
            ),
        )
    )
    for p in [2.0, 3.0]:
        u = np.array([0.5, 0.7, -0.3])
        pv = np.array([p])
        expected = p * np.array([u[0] ** 3 + 0.1 * p * u[0] + 3 * u[2], 4 * u[1]])
        np.testing.assert_allclose(
            native.observe_fn(0.0, np.empty(0), np.empty(0), u, pv), expected
        )
    saved = core.artifacts.save(native.target_program, output_dir=tmp_path / "saved")
    restored = runtime.bind(saved)
    np.testing.assert_allclose(
        restored.observe_fn(0.0, np.empty(0), np.empty(0), u, pv), expected
    )


@pytest.mark.parametrize("observe_matrix,double", [(True, False), (False, True)])
def test_shared_matrix_consumers_are_not_blindly_fused(observe_matrix, double):
    base = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(system(observe_matrix=observe_matrix, double=double)),
            target=targets.casadi,
        )
    )
    lowered, plan = _lower_native_program(
        base.program.plan,
        base.layout,
        base.settings,
        base.function_set.graph,
        options=CompileOptions(
            prune_unused=base.target_program.description.prune_unused
        ),
    )
    assert plan is not None
    assert lowered.observe is not None
    assert not any(
        "native_product_" in f.name() for f in lowered.observe.find_functions(-1)
    )


@pytest.mark.parametrize("nodes", [4, 26])
def test_fused_workspace_is_independent_of_full_table_size(nodes, tmp_path):
    plan = _NativeResourcePlan()
    rows, columns = 32, 64
    offsets = plan.add("A", "rows", np.arange(rows) * columns)
    layout = _add_interpolation(
        plan, "A", [np.linspace(0, 1, nodes)], np.ones((nodes, rows, columns))
    )
    plan.seal()
    function = _build_linear_matrix_product(
        "product", plan, layout, (rows, columns), offsets
    )
    units = _emit_c_units(
        [function], tmp_path, resource_abi_version=1, symbol_prefix="probe_"
    )
    assert units.workspaces["product"][3] < 128 * (rows + columns)
    sources = "\n".join((tmp_path / p).read_text() for p in units.sources)
    assert f"casadi_zeros[{plan.symbol.numel()}]" not in sources
    assert f"casadi_copy(arg[2], {plan.symbol.numel()}" not in sources


@pytest.mark.parametrize("mode", ["external_npz", "embedded"])
def test_fused_batch_interleaves_models_and_separate_workspaces(mode, tmp_path):
    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(),
        core.CompileOptions(),
        core.OperationContext(store=tmp_path / "cache"),
    )
    target = targets.NativeBatchTarget(batch_size=2, num_threads=2, resource_mode=mode)
    models = [
        runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(
                    system(sparse=True, scale=scale),
                    settings=compiler_settings,
                    context=compiler_context,
                ),
                target=target,
                options=compiler_options,
                context=compiler_context,
            )
        )
        for scale in [1.0, 3.0]
    ]
    u = np.array([[0.5, 0.7, -0.3], [1.5, 0.2, 0.4]])
    p = np.array([[2.0], [3.0]])
    empty = np.empty((2, 0))
    expected = p * np.column_stack(
        [(u[:, 0] ** 2 + 0.1 * p[:, 0]) * u[:, 0] + 3 * u[:, 2], 4 * u[:, 1]]
    )
    for _ in range(3):
        for model, scale in zip(models, [1.0, 3.0], strict=True):
            np.testing.assert_allclose(
                model.observe_fn(np.array([[0.0], [1.0]]), empty, empty, u, p),
                scale * expected,
            )


@pytest.mark.parametrize("strategy", ["node_products", "row_interpolation"])
def test_piecewise_slopes_right_cell_extrapolation_and_zero_crossing(
    strategy, tmp_path
):
    grid = np.array([-1.0, 0.3, 2.0])
    coefficients = np.array([2.0, -1.0, 3.0])
    table = np.zeros((3, 2, 3))
    table[:, 0, 0] = coefficients
    table[:, 0, 2] = 3.0
    table[:, 1, 1] = 4.0
    plan = _NativeResourcePlan()
    offsets = plan.add("A", "rows", np.array([0, 3]))
    layout = _add_interpolation(plan, "A", [grid], table)
    plan.seal()
    kernel = _build_linear_matrix_product(
        "piecewise", plan, layout, (2, 3), offsets, strategy=strategy
    )
    z = ca.MX.sym("z", 4)
    y = kernel(z[0], z[1:], plan.symbol)
    f = ca.Function(
        "jet",
        [z, plan.symbol],
        [y, ca.jacobian(y, z), ca.hessian(ca.dot(y, y), z)[0]],
        {"is_diff_in": [True, False]},
    )
    units = _emit_c_units([f], tmp_path, resource_abi_version=1, symbol_prefix="probe_")
    lib = compile_c(
        tmp_path, [tmp_path / p for p in units.sources], name="piecewise"
    ).library
    compiled = ca.external("probe_jet", str(lib))
    zero = grid[0] + (grid[1] - grid[0]) * 2 / 3
    for q in [-2.0, grid[0], zero, grid[1], 1.0, grid[-1], 3.0]:
        cell = int(np.clip(np.searchsorted(grid, q, side="right") - 1, 0, 1))
        slope = (coefficients[cell + 1] - coefficients[cell]) / (
            grid[cell + 1] - grid[cell]
        )
        coefficient = coefficients[cell] + slope * (z[0] - grid[cell])
        ref = ca.vertcat(coefficient * z[1] + 3 * z[3], 4 * z[2])
        oracle = ca.Function(
            "oracle",
            [z],
            [ref, ca.jacobian(ref, z), ca.hessian(ca.dot(ref, ref), z)[0]],
        )
        for actual, expected in zip(
            compiled([q, 2.0, 0.7, -0.3], plan.array()),
            oracle([q, 2.0, 0.7, -0.3]),
            strict=True,
        ):
            np.testing.assert_allclose(actual, expected, atol=1e-10)


def test_readonly_subviews_require_binding_but_dynamic_inputs_remain_nullable(tmp_path):
    readonly = ca.MX.sym("native_resources_left", 8192)
    dynamic = ca.MX.sym("native_resources_query", 16)
    f = ca.Function(
        "view_eval",
        [dynamic, readonly],
        [ca.dot(dynamic, readonly[:16])],
        {"is_diff_in": [True, False]},
    )
    units = _emit_c_units([f], tmp_path, resource_abi_version=1, symbol_prefix="probe_")
    sources = "\n".join((tmp_path / p).read_text() for p in units.sources)
    assert "casadi_zeros[8192]" not in sources
    assert "casadi_zeros[16]" in sources
    consumer = tmp_path / "consumer.cpp"
    consumer.write_text(f'''#include "{(tmp_path / "combined.h").as_posix()}"
#include <vector>
int main() {{
    casadi_int na,nr,ni,nw;
    probe_view_eval_work(&na,&nr,&ni,&nw);
    std::vector<const double*> arg(na,nullptr);
    std::vector<double*> res(nr,nullptr);
    std::vector<casadi_int> iw(ni);
    std::vector<double> work(nw);
    std::vector<double> data(8192,1.);
    double output=123.; res[0]=&output;
    arg[1]=data.data();
    if(probe_view_eval(arg.data(),res.data(),iw.data(),work.data(),0)
       || output!=0.) return 1;
    arg[1]=nullptr;
    if(probe_view_eval(arg.data(),res.data(),iw.data(),work.data(),0)==0) return 2;
    return 0;
}}
''')
    built = compile_c(
        tmp_path, [tmp_path / p for p in units.sources], name="views", consumer=consumer
    )
    import subprocess

    assert built.executable is not None
    subprocess.run([str(built.executable)], check=True, capture_output=True, text=True)
