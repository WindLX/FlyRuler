"""C AST 符号绑定、单份数据、独立运算单元和 artifact 恢复。"""

from __future__ import annotations

import json
import os
import subprocess
import zipfile
from concurrent.futures import ThreadPoolExecutor

import casadi as ca
import fly_ruler_core as core
import numpy as np
import pytest
from fly_ruler_core import api as fr
from fly_ruler_core import artifacts, runtime, targets
from fly_ruler_core.codegen.casadi.units import (
    _emit_c_units,
    _opaque_parse_view,
    _restore_c_units,
)
from fly_ruler_core.codegen.options import CompileOptions

from ..scenarios import (
    MATRIX_COEFFICIENTS,
    FlowSystem,
    make_matrix_product_system,
    make_native_model,
    matrix_product_reference,
    native_vectors,
)
from .compiler_support import compile_c


@pytest.mark.parametrize("parameter_count", [0, 128])
def test_resource_abi_does_not_emit_arena_sized_default_zeros(
    parameter_count, tmp_path
):
    q = ca.MX.sym("q")
    resources = ca.MX.sym("native_resources", 8192)
    parameters = ca.MX.sym("p", parameter_count)
    value = q**3 * resources[0]
    if parameter_count:
        value += ca.dot(parameters[:2], resources[:2]) + parameters[-1]
    leaf = ca.Function(
        "resource_leaf",
        [q, resources, parameters],
        [value],
        {"never_inline": True, "is_diff_in": [True, False, True]},
    )
    value = leaf(q, resources, parameters)
    evaluate = ca.Function(
        "resource_eval",
        [q, resources, parameters],
        [value, ca.jacobian(value, q), ca.jacobian(ca.jacobian(value, q), q)],
    )
    plan = _emit_c_units(
        [evaluate], tmp_path, resource_abi_version=1, symbol_prefix="probe_"
    )
    data = [d for unit in plan.units for d in unit.definitions if d.kind == "data"]
    zeros = [d for d in data if d.name == "probe_casadi_zeros"]
    assert not zeros or f"[{parameter_count}]".encode() in zeros[0].declaration
    consumer = tmp_path / "consumer.cpp"
    consumer.write_text(
        '#include "combined.h"\n#include <vector>\n'
        "int main() {\n"
        "double q=2., resources[8192]={2., 3.}, y=0., jac=0., hess=0.;\n"
        "const casadi_real* arg[probe_resource_eval_SZ_ARG]={&q, resources, nullptr};\n"
        "casadi_real* res[probe_resource_eval_SZ_RES]={&y, &jac, &hess};\n"
        "std::vector<casadi_int> iw(probe_resource_eval_SZ_IW);\n"
        "std::vector<casadi_real> w(probe_resource_eval_SZ_W);\n"
        "if (probe_resource_eval(arg,res,iw.data(),w.data(),0) || "
        "y!=16. || jac!=24. || hess!=24.) "
        "return 1;\n"
        "arg[1]=nullptr;\n"
        "return probe_resource_eval(arg,res,iw.data(),w.data(),0)==0 ? 2 : 0;\n}\n"
    )
    build = compile_c(
        tmp_path,
        [tmp_path / source for source in plan.sources],
        name="resource_default",
        consumer=consumer,
    )
    subprocess.run([str(build.executable)], check=True)


@pytest.mark.parametrize("symbol", ["SX", "MX"])
def test_shared_table_and_all_ad_in_separate_c_units(symbol, tmp_path):
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(make_matrix_product_system(table=True))
        )
    )
    z = (ca.SX if symbol == "SX" else ca.MX).sym("z", 5)
    value = model.continuous_fn(0, [], [], z, []).y
    v = ca.DM([0.2, -0.1, 0.3, -0.4, 0.5])
    w = ca.DM([0.4, -0.1, 0.3, 0.2])

    def derivatives(y):
        return [
            y,
            ca.jacobian(y, z),
            ca.jtimes(y, z, v),
            ca.jtimes(y, z, w, True),
            ca.jtimes(ca.gradient(ca.sumsqr(y) / 2, z), z, v),
        ]

    functions = [
        ca.Function(f"evaluate_{i}", [z], [out])
        for i, out in enumerate(derivatives(value))
    ]
    plan = _emit_c_units(functions, tmp_path, symbol_prefix="probe_")
    assert len(plan.sources) >= 4
    metadata = json.loads((tmp_path / "units" / "plan.json").read_text())
    definitions = [d for unit in metadata["units"] for d in unit["definitions"]]
    assert len({d["symbol"] for d in definitions}) == len(definitions)
    assert "link_time_optimization" not in metadata
    # 所有只读系数只有一个数据单元，不随五个公开入口复制。
    assert all(
        unit["source"] == "units/data.c"
        for unit in metadata["units"]
        if any(d["kind"] == "data" for d in unit["definitions"])
    )
    data = (tmp_path / "units" / "data.c").read_text()
    assert data.count(f"[{MATRIX_COEFFICIENTS.size}]") == 1
    assert all(
        "static const" not in (tmp_path / path).read_text() for path in plan.sources
    )
    # 原来的 casadi/mem.h 描述表入口也必须可用（dense sparsity 要保持 canonical）。
    smoke = tmp_path / "memory.cpp"
    smoke.write_text("""
#include "combined.h"
int main(void) {
  casadi_mem* memory = casadi_alloc(probe_evaluate_0_functions());
  if (!memory || memory->in[0].numel != 5 || memory->out[0].numel != 4) return 1;
  casadi_real input[5] = {.6, .8, .3, -.2, .7}, output[4] = {0};
  memory->arg[0] = input;
  memory->res[0] = output;
  int status = casadi_eval(memory);
  casadi_free(memory);
  return status;
}
""")
    for filename, sources in (("split", plan.sources), ("single", ("combined.c",))):
        built = compile_c(
            tmp_path,
            [tmp_path / path for path in sources],
            name=filename,
            consumer=smoke if filename == "split" else None,
        )
        if built.executable is not None:
            subprocess.run([str(built.executable)], check=True)
        native = [
            ca.external(plan.symbols[f.name()], str(built.library)) for f in functions
        ]
        for point in [[0.6, 0.8, 0.3, -0.2, 0.7], [-1.3, 1.8, 0.4, 0.2, -0.5]]:
            reference = ca.Function(
                "reference", [z], derivatives(matrix_product_reference(z, True, point))
            )
            for actual, expected in zip(native, reference(point), strict=True):
                np.testing.assert_allclose(actual(point), expected, atol=2e-11)


def test_native_unit_inventory_build_flags_and_thread_workspaces(tmp_path):
    compiler_context = core.OperationContext(
        store=tmp_path / "cache", parallel_jobs=2, build_verbose=True
    )
    model = make_native_model(
        context=core.OperationContext(
            store=tmp_path / "cache", parallel_jobs=2, build_verbose=True
        )
    )
    native = runtime.bind(
        core.compiler.compile(
            model.program,
            target=targets.NativeTarget(build=targets.NativeBuildOptions()),
            context=compiler_context,
            options=CompileOptions(
                prune_unused=model.target_program.description.prune_unused
            ),
        )
    )
    artifact = native.artifact
    commands = artifact.file(artifacts.ArtifactFile.BUILD_LOG).read_text()
    assert ("/O2" if os.name == "nt" else "-O3") in commands
    assert not any(
        flag in commands for flag in ("-flto", "/LTCG", "/GL", "-ffast-math")
    )
    assert zipfile.is_zipfile(artifact.file(artifacts.ArtifactFile.GENERATED_C_UNITS))
    saved = core.artifacts.save(native.target_program, output_dir=tmp_path / "saved")
    restored = runtime.bind(saved)
    x, xd, u, p = native_vectors(model)
    points = [(x + i * 0.03, xd, u - i * 0.01, p * (1 + i * 0.02)) for i in range(32)]
    expected = [model.discrete_fn(0, *point) for point in points]

    def evaluate(index):
        # 不同输入/参数交错，才能暴露共享临时工作区导致的串扰。
        candidate = native if index % 2 else restored
        return candidate.discrete_fn(0, *points[index])

    with ThreadPoolExecutor(max_workers=4) as pool:
        for index, result in enumerate(pool.map(evaluate, range(32))):
            for actual, wanted in zip(result, expected[index], strict=True):
                np.testing.assert_allclose(
                    actual, np.asarray(wanted).reshape(-1), atol=1e-12
                )


def test_archive_recovery_and_path_contract(tmp_path):
    x = ca.MX.sym("x")
    plan = _emit_c_units(
        [ca.Function("evaluate", [x], [x * x])],
        tmp_path / "generated",
        symbol_prefix="probe_",
    )
    destination = tmp_path / "restored"
    _restore_c_units(plan.archive, destination)
    assert all((destination / source).is_file() for source in plan.sources)
    invalid = tmp_path / "invalid.zip"
    with zipfile.ZipFile(invalid, "w") as archive:
        archive.writestr("units/../../outside.c", "int bad;")
    with pytest.raises(ValueError, match="archive path"):
        _restore_c_units(invalid, destination)


def test_explicit_shared_readonly_binding_preserves_other_local_objects(tmp_path):
    functions = []
    for index in range(2):
        body = """
/* flyruler:shared-readonly */
static const casadi_real coefficients[] = {1, 2, 3};
static const casadi_real private_values[] = {1, 2, 3};
y[0] = coefficients[(int)x[0]] + private_values[0];
"""
        functions.append(
            ca.Function.jit(
                f"table_{index}",
                body,
                ["x"],
                ["y"],
                {"jit": False, "buffered": False, "enable_fd": False},
            )
        )
    plan = _emit_c_units(functions, tmp_path, symbol_prefix="probe_")
    contents = "\n".join((tmp_path / path).read_text() for path in plan.sources)
    assert contents.count("fr_shared_coefficients_0[3] =") == 1
    assert contents.count("static const casadi_real private_values[]") == 2
    assert "static const casadi_real coefficients[]" not in contents
    assert (tmp_path / "units" / "model_internal.h").read_text().count(
        "extern const casadi_real probe_fr_shared_coefficients_0[3];"
    ) == 1
    library = compile_c(
        tmp_path, [tmp_path / path for path in plan.sources], name="shared"
    ).library
    for function in functions:
        native = ca.external(plan.symbols[function.name()], str(library))
        for i in range(3):
            assert float(native(i)) == i + 2


def test_large_numeric_payload_is_opaque_and_shared_without_changing_values(tmp_path):
    count = 12000
    values = np.sin(np.arange(count) * 0.13)
    literal = ",".join(format(float(value), ".17g") for value in values)
    body = (
        "/* flyruler:shared-readonly */\n"
        f"static const casadi_real coefficients[] = {{{literal}}};\n"
        "y[0] = coefficients[(int)x[0]];"
    )
    view, counts = _opaque_parse_view(body.encode())
    assert list(counts.values()) == [count]
    assert len(view) == len(body.encode())
    functions = [
        ca.Function.jit(
            f"lookup_{index}",
            body,
            ["x"],
            ["y"],
            {"jit": False, "buffered": False, "enable_fd": False},
        )
        for index in range(2)
    ]
    plan = _emit_c_units(functions, tmp_path, symbol_prefix="probe_")
    data = list((tmp_path / "units").glob("data_fr_shared_*.c"))
    assert len(data) == 1
    assert literal in data[0].read_text()
    assert f"coefficients_0[{count}]" in data[0].read_text()
    library = compile_c(
        tmp_path, [tmp_path / path for path in plan.sources], name="large"
    ).library
    for function in functions:
        evaluate = ca.external(plan.symbols[function.name()], str(library))
        for index in [0, 1, count // 2, count - 1]:
            assert float(evaluate(index)) == values[index]
    # 宏/标识符不是纯数字，不能在解析时隐去潜在的符号依赖。
    expression = b"static const casadi_real a[10000] = {" + b"INFINITY," * 10000 + b"};"
    unchanged, counts = _opaque_parse_view(expression)
    assert unchanged == expression and not counts


def test_native_qr_and_inverse_keep_dynamic_matrix_parameters(tmp_path):
    @fr.block
    def Solve():
        matrix = fr.param("matrix", default=np.eye(3))
        rhs = fr.input("rhs", 3)
        fr.output("solution", fr.math.solve(matrix, rhs))
        fr.output("inverse", fr.math.inv(matrix))

    @fr.system
    def System():
        rhs = fr.input("rhs", 3)
        solve = Solve("solve")
        rhs >> solve.rhs
        fr.export(solution=solve.solution, inverse=solve.inverse)

    native = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                System.build("Root"),
                context=core.OperationContext(
                    store=tmp_path, parallel_jobs=2, build_verbose=True
                ),
            ),
            target=targets.NativeTarget(),
            context=core.OperationContext(
                store=tmp_path, parallel_jobs=2, build_verbose=True
            ),
        )
    )
    for gain in (0.7, 1.3):
        matrix = np.array([[2.0, 0.2, -0.1], [0.4, 3.0, 0.3], [-0.2, 0.3, 2.5]]) * gain
        rhs = np.array([0.2, -0.3, 0.5])
        result = native.continuous_fn(
            0,
            native.x.build(),
            native.xd.build(),
            native.u.build({"Root::rhs": rhs}),
            native.p.build({"Root.solve::matrix": matrix}),
        )
        y = native.y.read(result.y, by="path")
        np.testing.assert_allclose(
            y["Root::solution"], np.linalg.solve(matrix, rhs), atol=1e-12
        )
        np.testing.assert_allclose(
            y["Root::inverse"], np.linalg.inv(matrix), atol=1e-12
        )


def test_shared_dynamics_remains_single_after_cache_and_bundle_load(tmp_path):
    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(integrator="rk4"),
        core.CompileOptions(),
        core.OperationContext(
            store=tmp_path / "cache", parallel_jobs=2, build_verbose=True
        ),
    )
    fresh = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                FlowSystem.build("Root"),
                settings=compiler_settings,
                context=compiler_context,
            ),
            options=compiler_options,
            context=compiler_context,
        )
    )
    cached = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                FlowSystem.build("Root"),
                settings=compiler_settings,
                context=compiler_context,
            ),
            options=compiler_options,
            context=compiler_context,
        )
    )
    bundle = core.artifacts.save(fresh.target_program, output_dir=tmp_path / "bundle")
    loaded = runtime.bind(bundle)
    assert cached.artifact.cache_hit
    for index, model in enumerate((fresh, cached, loaded)):
        plan = _emit_c_units(
            [
                model.function_set.continuous,
                model.function_set.constrain,
                model.function_set.discrete,
                model.function_set.flow,
            ],
            tmp_path / f"c-{index}",
            symbol_prefix="probe_",
        )
        names = [name for unit in plan.units for name in unit.functions]
        assert names.count("dynamics_fn") == 1
        assert names.count("flow_integrated") == 1
        from fly_ruler_core.artifacts.casadi import _read_graph

        restored = _read_graph(model.artifact.files)
        assert restored.continuous.n_in() == 5
        assert restored.flow.n_in() == 6
