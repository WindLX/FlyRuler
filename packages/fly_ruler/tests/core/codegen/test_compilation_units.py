"""C AST 符号绑定、单份数据、独立运算单元和 artifact 恢复。"""

from __future__ import annotations

import json
import subprocess
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import casadi as ca
import fly_ruler_core as fr
import numpy as np
import pytest
from fly_ruler_core.codegen.casadi.units import emit_c_units, restore_c_units

from ..test_sparse_matvec import _TABLE, _reference, _system
from .test_native_codegen import _make_model, _vectors


@pytest.mark.parametrize("symbol", ["SX", "MX"])
def test_shared_table_and_all_ad_in_separate_c_units(symbol, tmp_path):
    model = fr.Compiler(fr.CompilerSpec(cache_policy="off")).compile(
        _system(table=True)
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
    plan = emit_c_units(functions, tmp_path)
    assert len(plan.sources) >= 4
    metadata = json.loads((tmp_path / "units" / "plan.json").read_text())
    definitions = [d for unit in metadata["units"] for d in unit["definitions"]]
    assert len({d["symbol"] for d in definitions}) == len(definitions)
    assert not metadata["link_time_optimization"]
    # 所有只读系数只有一个数据单元，不随五个公开入口复制。
    assert all(
        unit["source"] == "units/data.c"
        for unit in metadata["units"]
        if any(d["kind"] == "data" for d in unit["definitions"])
    )
    data = (tmp_path / "units" / "data.c").read_text()
    assert data.count(f"[{_TABLE.size}]") == 1
    assert all(
        "static const" not in (tmp_path / path).read_text() for path in plan.sources
    )
    include = str(ca.__file__).rsplit("/", 1)[0] + "/include"
    for filename, sources in (("split", plan.sources), ("single", ("combined.c",))):
        subprocess.run(
            [
                "cc",
                "-O3",
                "-shared",
                "-fPIC",
                "-I",
                include,
                *(str(tmp_path / path) for path in sources),
                "-o",
                str(tmp_path / f"{filename}.so"),
                "-lm",
            ],
            check=True,
        )
        native = [
            ca.external(f.name(), str(tmp_path / f"{filename}.so")) for f in functions
        ]
        for point in [[0.6, 0.8, 0.3, -0.2, 0.7], [-1.3, 1.8, 0.4, 0.2, -0.5]]:
            reference = ca.Function(
                "reference", [z], derivatives(_reference(z, True, point))
            )
            for actual, expected in zip(native, reference(point), strict=True):
                np.testing.assert_allclose(actual(point), expected, atol=2e-11)

    # 原来的 casadi/mem.h 描述表入口也必须可用（dense sparsity 要保持 canonical）。
    smoke = tmp_path / "memory.cpp"
    smoke.write_text("""
#include "combined.h"
int main(void) {
  casadi_mem* memory = casadi_alloc(evaluate_0_functions());
  if (!memory || memory->in[0].numel != 5 || memory->out[0].numel != 4) return 1;
  casadi_real input[5] = {.6, .8, .3, -.2, .7}, output[4] = {0};
  memory->arg[0] = input;
  memory->res[0] = output;
  int status = casadi_eval(memory);
  casadi_free(memory);
  return status;
}
""")
    subprocess.run(
        [
            "c++",
            "-O3",
            "-I",
            include,
            str(smoke),
            str(tmp_path / "split.so"),
            "-o",
            str(tmp_path / "memory"),
            "-lm",
        ],
        check=True,
    )
    subprocess.run([str(tmp_path / "memory")], check=True)


def test_native_unit_inventory_build_flags_and_thread_workspaces(tmp_path):
    compiler = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path / "cache"))
    model = _make_model(artifact_dir=tmp_path / "cache")
    native = compiler.convert(model, target=fr.targets.NativeTarget())
    artifact = native.artifact
    source_dir = artifact.file(fr.ArtifactFile.GENERATED_C_SOURCE).parent
    plan = json.loads((source_dir / "units" / "plan.json").read_text())
    grouped = {
        name: unit["source"] for unit in plan["units"] for name in unit["functions"]
    }
    assert grouped["dynamics_fn"] != grouped["flow_integrated"]
    assert len(plan["sources"]) > 4
    cmake = artifact.file(fr.ArtifactFile.CMAKE_PROJECT).read_text()
    assert "NO_EXTRAS" in cmake
    assert "INTERPROCEDURAL_OPTIMIZATION FALSE" in cmake
    assert "combined.c" not in cmake
    for source in plan["sources"]:
        assert source in cmake
        assert (source_dir / source).is_file()
    # 检查生成后真实构建参数，而不只看模板中的 IPO 开关。
    flags = "\n".join(p.read_text() for p in artifact.path.rglob("flags.make"))
    assert "-O3" in flags and "-flto" not in flags and "-ffast-math" not in flags
    assert zipfile.is_zipfile(artifact.file(fr.ArtifactFile.GENERATED_C_UNITS))
    saved = compiler.save(native, output_dir=tmp_path / "saved")
    restored = compiler.load(saved.path, target=fr.targets.NativeTarget())
    x, xd, u, p = _vectors(model)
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
    plan = emit_c_units([ca.Function("evaluate", [x], [x * x])], tmp_path / "generated")
    destination = tmp_path / "restored"
    restore_c_units(plan.archive, destination)
    assert all((destination / source).is_file() for source in plan.sources)
    invalid = tmp_path / "invalid.zip"
    with zipfile.ZipFile(invalid, "w") as archive:
        archive.writestr("units/../../outside.c", "int bad;")
    with pytest.raises(ValueError, match="archive path"):
        restore_c_units(invalid, destination)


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
    plan = emit_c_units(functions, tmp_path)
    contents = "\n".join((tmp_path / path).read_text() for path in plan.sources)
    assert contents.count("fr_shared_coefficients_0[3] =") == 1
    assert contents.count("static const casadi_real private_values[]") == 2
    assert "static const casadi_real coefficients[]" not in contents
    assert (tmp_path / "units" / "model_internal.h").read_text().count(
        "extern const casadi_real fr_shared_coefficients_0[3];"
    ) == 1
    subprocess.run(
        [
            "cc",
            "-O3",
            "-shared",
            "-fPIC",
            "-I",
            str(Path(ca.__file__).parent / "include"),
            *(str(tmp_path / path) for path in plan.sources),
            "-o",
            str(tmp_path / "shared.so"),
            "-lm",
        ],
        check=True,
    )
    for function in functions:
        native = ca.external(function.name(), str(tmp_path / "shared.so"))
        for i in range(3):
            assert float(native(i)) == i + 2


def test_large_numeric_payload_is_opaque_and_shared_without_changing_values(tmp_path):
    from fly_ruler_core.codegen.casadi.units import _opaque_parse_view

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
    plan = emit_c_units(functions, tmp_path)
    data = list((tmp_path / "units").glob("data_fr_shared_*.c"))
    assert len(data) == 1
    assert literal in data[0].read_text()
    assert f"coefficients_0[{count}]" in data[0].read_text()
    subprocess.run(
        [
            "cc",
            "-O3",
            "-shared",
            "-fPIC",
            "-I",
            str(Path(ca.__file__).parent / "include"),
            *(str(tmp_path / path) for path in plan.sources),
            "-o",
            str(tmp_path / "large.so"),
            "-lm",
        ],
        check=True,
    )
    for function in functions:
        evaluate = ca.external(function.name(), str(tmp_path / "large.so"))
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

    native = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path)).compile(
        System.build("Root"),
        target=fr.targets.NativeTarget(),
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
    from ..test_casadi_hybrid_graph import _System

    compiler = fr.Compiler(
        fr.CompilerSpec(artifact_dir=tmp_path / "cache", integrator="rk4")
    )
    fresh = compiler.compile(_System.build("Root"))
    cached = compiler.compile(_System.build("Root"))
    bundle = compiler.save(fresh, output_dir=tmp_path / "bundle")
    loaded = compiler.load(bundle.path, target=fr.targets.casadi)
    assert cached.artifact.cache_hit
    for index, model in enumerate((fresh, cached, loaded)):
        plan = emit_c_units(
            [
                model.function_set.continuous,
                model.function_set.constrain,
                model.function_set.discrete,
                model.function_set.flow,
            ],
            tmp_path / f"c-{index}",
        )
        names = [name for unit in plan.units for name in unit["functions"]]
        assert names.count("dynamics_fn") == 1
        assert names.count("flow_integrated") == 1
        # 分别暴露的 .casadi 入口文件仍保留原签名，可由原生 CasADi 直接加载。
        source = model.artifact.file(fr.ArtifactFile.CONTINUOUS_FUNCTION)
        assert ca.Function.load(str(source)).n_in() == 5
