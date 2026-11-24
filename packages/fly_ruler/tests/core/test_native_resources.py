"""Native 资源输入与 canonical 表的值、查询 AD 和 C 发射对拍。"""

import re
import subprocess

import casadi as ca
import numpy as np
import pytest
from fly_ruler_core import runtime, targets
from fly_ruler_core._numeric.casadi import (
    _build_cubic_interpolant,
    _build_linear_interpolant,
)
from fly_ruler_core.codegen.casadi.native_resources import (
    _add_interpolation,
    _build_interpolation,
    _emit_resource_adapter,
    _NativeResourcePlan,
)
from fly_ruler_core.codegen.options import CompileOptions
from fly_ruler_core.codegen.python.analysis import _analyze_plan
from fly_ruler_core.compiler._prepare._interpolation import _prepare_cubic


@pytest.mark.parametrize("method", ["linear", "cubic"])
@pytest.mark.parametrize("shape", [(5,), (4, 5), (4, 4, 4)])
def test_resource_input_value_and_mixed_ad(method, shape, tmp_path):
    grids = [np.linspace(-1, 2, n) ** 3 for n in shape]
    values = np.random.default_rng(215).normal(size=(*shape, 3))
    plan = _NativeResourcePlan()
    if method == "cubic":
        cubic = _prepare_cubic(grids, values)
        layout = _add_interpolation(
            plan, "Root::table", cubic.breaks, cubic.coefficients, basis=cubic.basis
        )
        reference = _build_cubic_interpolant(
            "reference", cubic.breaks, cubic.basis, cubic.coefficients, shape, 3
        )
    else:
        layout = _add_interpolation(plan, "Root::table", grids, values)
        reference = _build_linear_interpolant(
            "reference", grids, values.reshape((-1, 3), order="F").T
        )
    plan.seal()
    native = _build_interpolation("native_table", plan, layout)
    q = ca.MX.sym("q", len(shape))
    direction = ca.DM(np.arange(1, len(shape) + 1))
    expected = reference(q)
    actual = native(q, plan.symbol)

    def jet(value):
        return [
            value,
            ca.jacobian(value, q),
            ca.jtimes(ca.jacobian(value, q), q, direction),
        ]

    compare = ca.Function("compare", [q, plan.symbol], [*jet(actual), *jet(expected)])
    for point in (
        [0.37] * len(shape),
        [-3.0] * len(shape),
        [9.0] * len(shape),
        [grid[1] for grid in grids],
    ):
        results = compare(point, plan.array())
        for left, right in zip(results[:3], results[3:], strict=True):
            np.testing.assert_allclose(left, right, atol=1e-9, rtol=1e-10)
    emitter = ca.CodeGenerator("resource.c")
    emitter.add(ca.Function("resource_jet", [q, plan.symbol], jet(actual)))
    emitter.generate(str(tmp_path) + "/")
    source = (tmp_path / "resource.c").read_text()
    constants = re.findall(
        r"static const casadi_real \w+\[\d+\]\s*=\s*\{([^}]+)\}", source
    )
    # CasADi nullable inputs use {0.}; its text does not grow with the table.
    assert all(len(body.split(",")) <= len(shape) for body in constants), constants
    if len(shape) == 2:
        from .codegen.compiler_support import compile_c

        compiled = compile_c(tmp_path, [tmp_path / "resource.c"], name="resource_jet")
        evaluate_c = ca.external("resource_jet", str(compiled.library))
        for point in ([0.37] * len(shape), [-3.0] * len(shape), [9.0] * len(shape)):
            results = evaluate_c(point, plan.array())
            expected = compare(point, plan.array())[:3]
            for left, right in zip(results, expected, strict=True):
                np.testing.assert_allclose(left, right, atol=1e-9, rtol=1e-10)


def test_layout_alignment_and_payload(tmp_path):
    plan = _NativeResourcePlan()
    a = plan.add("Root::table", "grid", [1, 2, 3])
    b = plan.add("Root::table", "values", np.arange(12).reshape(3, 4))
    assert a.offset == 0 and b.offset == 8
    plan.seal()
    plan.write(tmp_path, identity="artifact-identity", mode="external_npz")
    with np.load(tmp_path / "native_resources.npz", allow_pickle=False) as data:
        np.testing.assert_array_equal(data["values"], plan.array())
        assert bytes(data["identity"]) == b"artifact-identity"
    plan.write(tmp_path / "embedded", identity="artifact-identity", mode="embedded")
    assert (
        tmp_path / "embedded" / "native_resources.bin"
    ).read_bytes() == plan.array().tobytes()
    assert not (tmp_path / "embedded" / "native_resources.npz").exists()
    assert not (tmp_path / "native_resources.bin").exists()
    with pytest.raises(RuntimeError, match="sealed"):
        plan.add("Root::late", "values", [1])


@pytest.mark.parametrize("mode", ["external_npz", "embedded"])
def test_cpp_adapter_loads_in_new_process_after_move(mode, tmp_path):
    import shutil

    plan = _NativeResourcePlan()
    plan.add("Root::table", "values", [2, 3, 5])
    plan.seal()
    root = tmp_path / "source"
    resources = _emit_resource_adapter(plan, root, identity="model_215", mode=mode)
    (root / "main.cpp").write_text(
        '#include "resources/model_215/native_resources.hpp"\n'
        "int main(int argc, char** argv) {\n"
        " try { flyruler::generated::r_model_215::NativeResources r("
        'argc > 1 ? argv[1] : "");\n'
        " return r.data()[0] == 2 && r.data()[1] == 3 && r.data()[2] == 5 ? 0 : 2;\n"
        " } catch (const std::exception&) { return 3; }\n}\n"
    )
    (root / "CMakeLists.txt").write_text(
        "cmake_minimum_required(VERSION 3.20)\n"
        "project(probe LANGUAGES C CXX)\n"
        "set(CMAKE_CXX_STANDARD 17)\n"
        f"set(FR_RESOURCE_MODE {mode})\n"
        "add_executable(probe main.cpp)\n"
        "include(resources/model_215/resources.cmake)\n"
        "fr_model_215_resources(probe)\n"
    )
    build = tmp_path / "build"
    subprocess.run(
        ["cmake", "-S", str(root), "-B", str(build)], check=True, capture_output=True
    )
    result = subprocess.run(
        ["cmake", "--build", str(build)], check=True, capture_output=True
    )
    if mode == "external_npz":
        assert b"MINIZ_NO_ARCHIVE_WRITING_APIS" not in result.stdout + result.stderr
    moved = tmp_path / "moved"
    moved.mkdir()
    executable = moved / "probe"
    shutil.copyfile(build / "probe", executable)
    executable.chmod(0o755)
    arguments = [str(executable)]
    if mode == "external_npz":
        package = moved / "native_resources.npz"
        shutil.copyfile(resources / package.name, package)
        arguments.append(str(package))
    shutil.rmtree(root)
    shutil.rmtree(build)
    subprocess.run(arguments, check=True, cwd=moved)
    if mode == "external_npz":
        assert subprocess.run([str(executable)], cwd=tmp_path).returncode == 3
        for values in (
            np.array([2, 3, 5], dtype=np.int64),
            np.array([[2.0, 3.0, 5.0]]),
            np.array([2.0, 3.0, 8.0]),
        ):
            np.savez_compressed(
                package,
                values=values,
                identity=np.frombuffer(b"model_215", dtype=np.uint8),
            )
            assert subprocess.run(arguments, cwd=moved).returncode == 3
        package.write_bytes(b"broken")
        assert subprocess.run(arguments, cwd=moved).returncode == 3
    elif shutil.which("nm") is not None:
        symbols = subprocess.check_output(
            ["nm", "--defined-only", str(executable)], text=True
        )
        symbol = next(
            line.split()
            for line in symbols.splitlines()
            if line.endswith("fr_resource_model_215_start")
        )
        assert symbol[-2] in ("R", "r")
        assert int(symbol[0], 16) % 64 == 0
        assert "mz_zip_reader" not in symbols


@pytest.mark.parametrize("mode", ["external_npz", "embedded"])
@pytest.mark.parametrize("method", ["linear", "cubic"])
def test_public_native_matrix_resource_modes(mode, method, tmp_path):
    import fly_ruler_core as core

    from .test_matrix_resources import evaluate, matrix_system, point

    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(),
        core.CompileOptions(),
        core.OperationContext(store=tmp_path / "cache"),
    )
    reference = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                matrix_system(method=method),
                settings=compiler_settings,
                context=compiler_context,
            ),
            target=targets.casadi,
            options=compiler_options,
            context=compiler_context,
        )
    )
    native = runtime.bind(
        core.compiler.compile(
            reference.program,
            target=targets.NativeTarget(resource_mode=mode),
            context=compiler_context,
            options=CompileOptions(
                prune_unused=reference.target_program.description.prune_unused
            ),
        )
    )
    for q in (-2.0, 0.0, 0.5, 1.0, 5.0):
        np.testing.assert_allclose(
            evaluate(native, point(q)),
            np.asarray(evaluate(reference, point(q))).reshape(-1),
            atol=1e-10,
            rtol=1e-10,
        )
    bundle = tmp_path / "bundle"
    core.artifacts.save(native.target_program, output_dir=bundle)
    restored = runtime.bind(bundle)
    np.testing.assert_allclose(evaluate(restored, point()), evaluate(native, point()))


@pytest.mark.parametrize("mode", ["external_npz", "embedded"])
def test_batch_resources_remain_isolated_across_models_and_threads(mode, tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    import fly_ruler_core as core

    from .test_matrix_resources import evaluate, matrix_system, point

    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(),
        core.CompileOptions(),
        core.OperationContext(store=tmp_path / "cache"),
    )
    references = [
        runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(
                    matrix_system(zeros=zeros),
                    settings=compiler_settings,
                    context=compiler_context,
                ),
                target=targets.casadi,
                options=compiler_options,
                context=compiler_context,
            )
        )
        for zeros in (False, True)
    ]
    models = [
        runtime.bind(
            core.compiler.compile(
                reference.program,
                target=targets.NativeBatchTarget(
                    batch_size=4, num_threads=2, resource_mode=mode
                ),
                context=compiler_context,
                options=CompileOptions(
                    prune_unused=reference.target_program.description.prune_unused
                ),
            )
        )
        for reference in references
    ]
    queries = np.stack([point(q) for q in (-2.0, 0.0, 0.5, 5.0)])
    expected = [
        np.stack([np.asarray(evaluate(reference, q)).reshape(-1) for q in queries])
        for reference in references
    ]

    def run(index):
        model = models[index % 2]
        actual = model.continuous_fn(
            0.0, model.x.build(), model.xd.build(), queries, model.p.build()
        ).y
        np.testing.assert_allclose(actual, expected[index % 2], atol=1e-10)

    # Repeated interleaved calls cover both extension contexts and each pool's
    # per-thread workspace, including concurrent invocations of one context.
    with ThreadPoolExecutor(max_workers=4) as executor:
        list(executor.map(run, range(24)))


@pytest.mark.parametrize("mode", ["external_npz", "embedded"])
@pytest.mark.parametrize("batch", [False, True])
def test_resource_binding_reaches_dynamics_constraint_history_and_flow(
    mode, batch, tmp_path
):
    import fly_ruler_core as core
    from fly_ruler_core import api as fr

    @fr.block
    def Plant():
        x = fr.state("x", 1)
        history = fr.dstate("history", 1)
        gain = fr.param("gain", default=[0.7])
        nodes = np.linspace(-1, 2, 8)
        table = fr.resource.interpolator(
            "table", [nodes], np.sin(nodes)[:, None], method="cubic"
        )
        value = table(x * x) * gain
        fr.dynamics({x: value + history})
        fr.constrain({x: x + 0.01 * value})
        fr.next_step({history: value})
        fr.output("y", value)

    @fr.system
    def System():
        plant = Plant("plant")
        fr.export(y=plant.y)

    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(dt=0.1),
        core.CompileOptions(),
        core.OperationContext(store=tmp_path),
    )
    reference = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                System.build("Root"),
                settings=compiler_settings,
                context=compiler_context,
            ),
            target=targets.casadi,
            options=compiler_options,
            context=compiler_context,
        )
    )
    target = (
        targets.NativeBatchTarget(2, num_threads=2, resource_mode=mode)
        if batch
        else targets.NativeTarget(resource_mode=mode)
    )
    model = runtime.bind(
        core.compiler.compile(
            reference.program,
            target=target,
            context=compiler_context,
            options=CompileOptions(
                prune_unused=reference.target_program.description.prune_unused
            ),
        )
    )
    for gain in (0.7, 1.3):
        arguments = (np.array([0.4]), np.array([0.2]), np.empty(0), np.array([gain]))
        actual_arguments = (
            tuple(np.tile(a, (2, 1)) for a in arguments) if batch else arguments
        )
        for is_flow, expected_fn, actual_fn in (
            (False, reference.continuous_fn, model.continuous_fn),
            (False, reference.discrete_fn, model.discrete_fn),
            (False, reference.constrain_fn, model.constrain_fn),
            (True, reference.flow_fn, model.flow_fn),
        ):
            for duration in (0.0, 0.17) if is_flow else (None,):
                extra = () if duration is None else (duration,)
                expected = expected_fn(0.0, *arguments, *extra)
                actual = actual_fn(0.0, *actual_arguments, *extra)
                # Flow and constraints return arrays, other entries NamedTuples.
                expected_values = (
                    expected if isinstance(expected, tuple) else (expected,)
                )
                actual_values = actual if isinstance(actual, tuple) else (actual,)
                for a, b in zip(actual_values, expected_values, strict=True):
                    expected_array = np.asarray(b).reshape(-1)
                    if batch:
                        expected_array = np.tile(expected_array, (2, 1))
                    np.testing.assert_allclose(a, expected_array, atol=1e-11)


def test_fresh_native_restore_does_not_load_python_runtime_tables(tmp_path):
    import json
    import shutil
    import sys

    import fly_ruler_core as core
    from fly_ruler_core import api as fr

    @fr.block
    def Lookup():
        q = fr.input("q", 1)
        gain = fr.param("gain", default=np.arange(1536, dtype=float) / 10)
        nodes = np.linspace(0, 1, 26)
        table = fr.resource.interpolator(
            "table", [nodes], np.sin(nodes[:, None] + np.arange(128)[None, :] * 0.1)
        )
        fr.output("y", table(q) + fr.math.sum(gain))

    @fr.system
    def System():
        q = fr.input("q", 1)
        lookup = Lookup("lookup")
        q >> lookup.q
        fr.export(y=lookup.y)

    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(),
        core.CompileOptions(),
        core.OperationContext(store=tmp_path / "cache"),
    )
    reference = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                System.build("Root"),
                settings=compiler_settings,
                context=compiler_context,
            ),
            target=targets.casadi,
            options=compiler_options,
            context=compiler_context,
        )
    )
    native = runtime.bind(
        core.compiler.compile(
            reference.program,
            target=targets.NativeTarget(),
            context=compiler_context,
            options=CompileOptions(
                prune_unused=reference.target_program.description.prune_unused
            ),
        )
    )
    saved = core.artifacts.save(native.target_program, output_dir=tmp_path / "saved")
    moved = tmp_path / "relocated"
    shutil.move(saved, moved)
    shutil.rmtree(tmp_path / "cache")
    script = """
from fly_ruler_core import runtime
from fly_ruler_core import targets

import json, sys
from unittest.mock import patch
import numpy as np
import fly_ruler_core as core
from fly_ruler_core import api as fr
from numpy.lib.npyio import NpzFile

original = NpzFile.__getitem__


def selected(self, key):
    if "table" in key or key == "values":
        raise AssertionError("Python loaded a runtime table: " + key)
    return original(self, key)


with patch.object(NpzFile, "__getitem__", selected):
    model = runtime.bind(sys.argv[1])
    p = model.p.default()
    a = model.continuous_fn(0.0, np.empty(0), np.empty(0), np.array([0.41]), p).y
    p[0] += 2.0
    b = model.continuous_fn(0.0, np.empty(0), np.empty(0), np.array([0.41]), p).y
    np.testing.assert_allclose(b - a, 2.0)
print(json.dumps({"size": len(a), "parameters": len(p)}))
"""
    result = subprocess.run(
        [sys.executable, "-c", script, str(moved)],
        check=True,
        capture_output=True,
        text=True,
        cwd=tmp_path,
    )
    assert json.loads(result.stdout) == {"size": 128, "parameters": 1536}


def test_large_sparse_table_keeps_values_and_indices_out_of_c_initializers(tmp_path):
    import zipfile

    import fly_ruler_core as core
    from fly_ruler_core import api as fr
    from fly_ruler_core.codegen.casadi.native_lowering import _lower_native_program
    from fly_ruler_core.codegen.casadi.units import _emit_c_units

    rng = np.random.default_rng(215)
    size, per_row = 680, 62
    rows = np.repeat(np.arange(size), per_row)
    columns = np.sort(
        np.stack([rng.choice(size, per_row, replace=False) for _ in range(size)]),
        axis=1,
    ).reshape(-1)
    grids = np.linspace(-1, 2, 26)
    coefficients = np.sin(grids[:, None] * 0.37 + np.arange(rows.size)[None, :] * 0.1)
    values = np.zeros((26, size, size))
    values[:, rows, columns] = coefficients

    @fr.block
    def Product():
        z = fr.input("z", size + 1)
        table = fr.resource.matrix_table("A", [grids], values, sparse=True)
        fr.output("y", table(z[0]) @ z[1:])

    @fr.system
    def System():
        z = fr.input("z", size + 1)
        product = Product("product")
        z >> product.z
        fr.export(y=product.y)

    reference = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(System.build("Root")),
            target=targets.casadi,
        )
    )
    lowered, resource_plan = _lower_native_program(
        reference.program.plan,
        reference.layout,
        reference.settings,
        reference.function_set.graph,
        analysis=_analyze_plan(
            reference.program.plan,
            "casadi",
            prune_unused=reference.target_program.description.prune_unused,
            assets=reference.program.assets,
        ),
        options=CompileOptions(
            prune_unused=reference.target_program.description.prune_unused
        ),
    )
    assert resource_plan is not None
    z = np.r_[0.41, np.cos(np.arange(size) * 0.1)]
    index = np.searchsorted(grids, z[0], side="right") - 1
    alpha = (z[0] - grids[index]) / (grids[index + 1] - grids[index])
    oracle = np.bincount(
        rows,
        weights=((1 - alpha) * coefficients[index] + alpha * coefficients[index + 1])
        * z[1:][columns],
        minlength=size,
    )
    actual = lowered.continuous(0.0, [], [], z, [], resource_plan.array())[2]
    np.testing.assert_allclose(
        np.asarray(actual).reshape(-1), oracle, atol=1e-12, rtol=1e-12
    )
    emitted = _emit_c_units(
        [lowered.continuous, lowered.constrain, lowered.discrete, lowered.flow],
        tmp_path,
        resource_abi_version=1,
        symbol_prefix="probe_",
    )
    assert lowered.flow is not None
    with zipfile.ZipFile(emitted.archive) as archive:
        for name in archive.namelist():
            if name.endswith((".c", ".h")):
                text = archive.read(name).decode()
                initializers = re.findall(
                    r"(?:static\s+)?const casadi_(?:real|int) "
                    r"\w+\[\d+\]\s*=\s*\{([^}]+)\}",
                    text,
                )
                assert all(len(body.split(",")) <= 16 for body in initializers), name
                zero_buffers = re.findall(r"casadi_zeros\[(\d+)\]", text)
                assert all(int(count) <= size + 1 for count in zero_buffers), name


def test_native_sparse_product_accepts_structurally_sparse_constant_rhs(tmp_path):
    import fly_ruler_core as core
    from fly_ruler_core import api as fr

    @fr.block
    def Product():
        matrix = fr.math.matrix([[1.0, 0.0, 2.0], [0.0, 3.0, 0.0]], sparse=True)
        fr.output("y", matrix @ fr.math.eye(3))

    @fr.system
    def System():
        product = Product("product")
        fr.export(y=product.y)

    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                System.build("Root"), context=core.OperationContext(store=tmp_path)
            ),
            target=targets.NativeTarget(),
            context=core.OperationContext(store=tmp_path),
        )
    )
    actual = model.continuous_fn(0.0, [], [], [], []).y
    np.testing.assert_allclose(actual.reshape(2, 3), [[1, 0, 2], [0, 3, 0]])
