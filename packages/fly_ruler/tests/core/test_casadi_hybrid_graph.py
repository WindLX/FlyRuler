"""MX 张量保留、共享 RK 内核及穿过函数边界的一/二阶 AD。"""

from __future__ import annotations

import re

import casadi as ca
import fly_ruler_core as core
import numpy as np
import pytest
from fly_ruler_core import api as fr
from fly_ruler_core import runtime, targets
from fly_ruler_core.codegen import options as casadi_options

from .codegen.compiler_support import compile_c
from .scenarios import FlowSystem


def _functions(function):
    return {f.name(): f for f in [function, *function.find_functions()]}


def test_large_runtime_parameter_matrix_stays_a_matrix(tmp_path):
    rows, cols = 56, 544
    matrix = np.sin(np.arange(rows * cols).reshape(rows, cols) * 0.13) / cols

    @fr.block
    def Product():
        u = fr.input("u", cols)
        a = fr.param("matrix", default=matrix)
        fr.output("y", a @ u)

    @fr.system
    def System():
        u = fr.input("u", cols)
        b = Product("product")
        u >> b.u
        fr.export(y=b.y)

    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(System.build("Root")),
            target=targets.casadi,
        )
    )
    function = model.function_set.continuous
    assert function.is_a("MXFunction")
    assert max(f.n_nodes() for f in _functions(function).values()) < 100
    generator = ca.CodeGenerator("matrix.c")
    generator.add(function)
    generator.generate(str(tmp_path) + "/")
    source = (tmp_path / "matrix.c").read_text()
    assert len(source.splitlines()) < 1500
    assert "for (" in source
    # 检查 C 的真实工作区（native wrapper 消费 *_work），而非解释器 sz_w。
    workspace = re.search(
        r"int continuous_fn_work\([^{}]+\{.*?\*sz_w = (\d+);", source, re.DOTALL
    )
    assert workspace and int(workspace.group(1)) < rows * cols
    library = compile_c(tmp_path, [tmp_path / "matrix.c"], name="matrix").library
    native = ca.external("continuous_fn", str(library))
    u = np.cos(np.arange(cols) * 0.17)
    for delta in (0.0, 0.4):
        changed = matrix + delta
        p = model.p.build({"Root.product::matrix": changed})
        for function in (model.continuous_fn, native):
            result = function(0.0, [], [], u, p)
            y = result.y if function is model.continuous_fn else result[2]
            np.testing.assert_allclose(y, (changed @ u)[:, None], atol=2e-13)


@pytest.mark.parametrize("mode", ["auto", "mx", "sx"])
@pytest.mark.parametrize("symbol", ["SX", "MX"])
def test_rk4_shared_call_graph_and_all_ad(symbol, mode, tmp_path):
    dt = 0.07
    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(dt=dt, integrator="rk4"),
        core.CompileOptions(casadi=casadi_options.CasadiOptions(block_mode=mode)),
        core.OperationContext(),
    )
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                FlowSystem.build("Root"),
                settings=compiler_settings,
                context=compiler_context,
            ),
            target=targets.casadi,
            options=compiler_options,
            context=compiler_context,
        )
    )
    functions = _functions(model.function_set.discrete)
    assert {"dynamics_fn", "flow_integrated", "flow_fn"} <= functions.keys()
    integrated = functions["flow_integrated"]
    rhs_calls = [
        integrated.instruction_MX(i)
        for i in range(integrated.n_instructions())
        if integrated.instruction_id(i) == ca.OP_CALL
        and integrated.instruction_MX(i).which_function().name() == "dynamics_fn"
    ]
    assert len(rhs_calls) == 4
    assert "flow_integrated" in _functions(model.function_set.flow)
    # The same shared functions must survive persistence, not just Python helpers.
    saved = core.artifacts.save(model.target_program, output_dir=tmp_path / "saved")
    restored = runtime.bind(saved)
    assert {"dynamics_fn", "flow_integrated", "flow_fn"} <= _functions(
        restored.function_set.discrete
    ).keys()
    z = ca.SX.sym("z", 6) if symbol == "SX" else ca.MX.sym("z", 6)
    y = model.flow_fn(z[0], z[1], z[2], z[3], z[4], z[5])
    s = ca.SX.sym("s", 6)
    t, x, xd, u, p, h = ca.vertsplit(s)

    def rhs(time, state):
        return ca.sin(state) + p * u + xd + time

    k1 = rhs(t, x)
    k2 = rhs(t + h / 2, x + h * k1 / 2)
    k3 = rhs(t + h / 2, x + h * k2 / 2)
    k4 = rhs(t + h, x + h * k3)
    ref = x + h * (k1 + 2 * k2 + 2 * k3 + k4) / 6
    direction = ca.DM(np.linspace(-0.2, 0.3, 6))
    actual = ca.Function(
        "actual",
        [z],
        [
            y,
            ca.jacobian(y, z),
            ca.jtimes(y, z, direction),
            ca.jtimes(y, z, ca.DM(0.7), True),
            ca.jtimes(ca.gradient(y * y / 2, z), z, direction),
        ],
    )
    reference = ca.Function(
        "reference",
        [s],
        [
            ref,
            ca.jacobian(ref, s),
            ca.jtimes(ref, s, direction),
            ca.jtimes(ref, s, ca.DM(0.7), True),
            ca.jtimes(ca.gradient(ref * ref / 2, s), s, direction),
        ],
    )
    point = [0.3, 0.2, 0.1, -0.4, 0.7, dt]
    for a, b in zip(actual(point), reference(point), strict=True):
        np.testing.assert_allclose(a, b, atol=3e-13)
    discrete = model.discrete_fn(*point[:5])
    np.testing.assert_allclose(discrete.x_next, reference(point)[0], atol=1e-14)
    np.testing.assert_allclose(discrete.xd_next, [[point[1]]])
    np.testing.assert_allclose(discrete.y, float(discrete.x_next) ** 2 + point[2])


@pytest.mark.parametrize("operation", ["solve", "inv"])
def test_mx_qr_leaf_supports_sx_hvp_and_generated_c(operation, tmp_path):
    size = 6 if operation == "solve" else 4

    @fr.block
    def Linear():
        z = fr.input("z", size)
        matrix = fr.math.reshape(z[:4], (2, 2))
        value = (
            fr.math.solve(matrix, z[4:])
            if operation == "solve"
            else fr.math.inv(matrix)
        )
        fr.output("y", value)

    @fr.system
    def System():
        z = fr.input("z", size)
        b = Linear("linear")
        z >> b.z
        fr.export(y=b.y)

    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(System.build("Root")),
            target=targets.casadi,
        )
    )
    z = ca.SX.sym("z", size)
    actual = model.continuous_fn(0.0, [], [], z, []).y
    matrix = ca.reshape(z[:4], 2, 2).T
    expected = (
        ca.solve(matrix, z[4:]) if operation == "solve" else ca.vec(ca.inv(matrix).T)
    )
    direction = ca.DM(np.linspace(-0.2, 0.4, size))

    def derivatives(y):
        return [
            y,
            ca.jacobian(y, z),
            ca.jtimes(ca.gradient(ca.dot(y, y) / 2, z), z, direction),
        ]

    evaluate = ca.Function("evaluate", [z], derivatives(actual))
    reference = ca.Function("reference", [z], derivatives(expected))
    generator = ca.CodeGenerator("linalg.c")
    generator.add(evaluate)
    generator.generate(str(tmp_path) + "/")
    library = compile_c(tmp_path, [tmp_path / "linalg.c"], name="linalg").library
    native = ca.external("evaluate", str(library))
    evaluate.save(str(tmp_path / "linalg.casadi"))
    restored = ca.Function.load(str(tmp_path / "linalg.casadi"))
    point = np.array([2.0, 0.2, -0.1, 1.5, 0.3, -0.4])[:size]
    for fn in (evaluate, restored, native):
        for a, b in zip(fn(point), reference(point), strict=True):
            np.testing.assert_allclose(a, b, atol=1e-12)


def test_generated_linear_solver_initialization_preserves_values_and_ad():
    """执行真实生成初始化，保留MX求解边界及SX调用方的导数。"""
    from fly_ruler_core.codegen.python.casadi_lowering import _CasADiExpressionLowerer

    lowerer = _CasADiExpressionLowerer()
    lowerer.linear_solvers.add((2, 1))
    namespace: dict[str, object] = {}
    exec(lowerer.imports + "\n" + lowerer.initialization_source(), namespace)
    solver = namespace["_SOLVE_2_1"]
    assert isinstance(solver, ca.Function)
    matrix = ca.SX.sym("matrix", 2, 2)
    rhs = ca.SX.sym("rhs", 2)
    solution = solver(matrix, rhs)
    evaluate = ca.Function(
        "evaluate_solve", [matrix, rhs], [solution, ca.jacobian(solution, rhs)]
    )
    values = np.array([[3.0, 1.0], [1.0, 2.0]])
    actual, jacobian = evaluate(values, [9.0, 8.0])
    np.testing.assert_allclose(np.asarray(actual).ravel(), [2.0, 3.0])
    np.testing.assert_allclose(jacobian, np.linalg.inv(values))
