"""统一矩阵声明的值、结构、变换、自动微分和归档回归。"""

import json
import os
import subprocess
import sys

import casadi as ca
import fly_ruler_core as core
import jax
import jax.numpy as jnp
import numpy as np
import pytest
from fly_ruler_core import api as fr
from fly_ruler_core import runtime, targets
from fly_ruler_core.artifacts import ArtifactFile
from fly_ruler_core.codegen import BackendCapabilityError
from fly_ruler_core.codegen import options as casadi_options
from fly_ruler_core.codegen.options import CompileOptions
from fly_ruler_core.codegen.python.analysis import _analyze_plan
from fly_ruler_core.codegen.python.casadi_lowering import _CasADiExpressionLowerer
from fly_ruler_core.codegen.python.resources import _render_resources
from fly_ruler_core.model.assets import _PAYLOADS

from .codegen.compiler_support import compile_c


def matrix_at(q):
    return np.array([[q, 0, 3], [0, 4, 0]], dtype=float)


def matrix_system(
    *, sparse=True, method="linear", constant=False, zeros=False, observe=True
):
    nodes = np.array([-1.0, 0.5, 2.0, 4.0])
    values = np.stack([matrix_at(q) for q in nodes])
    if zeros:
        values[:] = 0

    @fr.block
    def MatrixBlock():
        z = fr.input("z", (12,))
        if constant:
            A = fr.math.matrix(values[0], sparse=sparse)
        else:
            table = fr.resource.matrix_table(
                "A", [nodes], values, method=method, sparse=sparse
            )
            A = table(z[0])
        fr.output("matrix", A)
        fr.output("transpose", A.T)
        fr.output("vector", A @ z[1:4])
        fr.output("multi", fr.math.matmul(A, fr.math.reshape(z[4:10], (3, 2))))
        fr.output("transposed_product", fr.math.transpose(A) @ z[10:12])

    @fr.system
    def System():
        z = fr.input("z", (12,))
        block = MatrixBlock("matrix")
        z >> block.z
        if not observe:
            fr.export(vector=block.vector)
            return
        fr.export(
            matrix=block.matrix,
            transpose=block.transpose,
            vector=block.vector,
            multi=block.multi,
            transposed_product=block.transposed_product,
        )

    return System.build("Root")


def point(q=0):
    return np.array([q, 10, 20, 30, 1, 2, 3, 4, 5, 6, 7, 8], dtype=float)


def expected(z, *, constant=False, zeros=False):
    A = np.zeros((2, 3)) if zeros else matrix_at(-1 if constant else z[0])
    return {
        "matrix": A,
        "transpose": A.T,
        "vector": A @ z[1:4],
        "multi": A @ z[4:10].reshape(3, 2),
        "transposed_product": A.T @ z[10:12],
    }


def evaluate(model, z):
    return model.continuous_fn(
        0.0, model.x.build(), model.xd.build(), z, model.p.build()
    ).y


@pytest.mark.parametrize(
    "target",
    [
        targets.numpy,
        targets.jax,
        targets.casadi,
    ],
)
@pytest.mark.parametrize("sparse", [False, True])
@pytest.mark.parametrize("method", ["linear", "cubic"])
def test_matrix_table_shape_values_transpose_multi_rhs(target, sparse, method):
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(matrix_system(sparse=sparse, method=method)),
            target=target,
        )
    )
    for q in [-2.0, 0.0, 0.5, 1.0, 5.0]:
        z = point(q)
        actual = model.y.read(evaluate(model, model.u.build({"Root::z": z})), by="path")
        for name, ref in expected(z).items():
            np.testing.assert_allclose(
                model.to_numpy(actual[f"Root::{name}"]).reshape(ref.shape),
                ref,
                atol=2e-11,
            )


@pytest.mark.parametrize("constant,zeros", [(True, False), (False, True), (True, True)])
@pytest.mark.parametrize("target", [targets.numpy, targets.jax, targets.casadi])
def test_constant_and_empty_pattern(target, constant, zeros):
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(matrix_system(constant=constant, zeros=zeros)),
            target=target,
        )
    )
    actual = model.y.read(
        evaluate(model, model.u.build({"Root::z": point()})), by="path"
    )
    for name, ref in expected(point(), constant=constant, zeros=zeros).items():
        np.testing.assert_allclose(
            model.to_numpy(actual[f"Root::{name}"]).reshape(ref.shape), ref
        )


@pytest.mark.parametrize("target", [targets.numpy, targets.jax, targets.casadi])
def test_save_load_in_new_process(target, tmp_path):
    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(),
        core.CompileOptions(),
        core.OperationContext(store=tmp_path / "cache"),
    )
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                matrix_system(), settings=compiler_settings, context=compiler_context
            ),
            target=target,
            options=compiler_options,
            context=compiler_context,
        )
    )
    saved = core.artifacts.save(model.target_program, output_dir=tmp_path / "bundle")
    code = f"""from fly_ruler_core import runtime, targets
import numpy as np, json
model=runtime.bind({str(saved)!r})
z=np.array({point().tolist()!r})
y=model.continuous_fn(0.,model.x.build(),model.xd.build(),model.u.build({{"Root::z":z}}),model.p.build()).y
print(json.dumps(model.to_numpy(y).reshape(-1).tolist()))"""
    result = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        check=True,
        env=os.environ,
    )
    np.testing.assert_allclose(
        json.loads(result.stdout.splitlines()[-1]),
        model.to_numpy(evaluate(model, model.u.build({"Root::z": point()}))).reshape(
            -1
        ),
    )


def test_jax_derivatives_transforms_and_compact_jaxpr():
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(matrix_system(observe=False)),
            target=targets.jax,
        )
    )
    idx = model.y.slice_for("Root::vector")

    def f(z):
        return model.continuous_fn(0.0, jnp.zeros(0), jnp.zeros(0), z, jnp.zeros(0)).y[
            idx
        ]

    def ref(z):
        return jnp.stack([z[0] * z[1] + 3 * z[3], 4 * z[2]])

    z = jnp.asarray(point())
    for transform in [
        jax.jit,
        jax.jacfwd,
        jax.jacrev,
        lambda f: jax.hessian(lambda z: jnp.sum(f(z) ** 2)),
    ]:
        np.testing.assert_allclose(transform(f)(z), transform(ref)(z), atol=1e-12)
    _, push = jax.linearize(f, z)
    directions = jnp.eye(12)[:4]
    np.testing.assert_allclose(
        jax.vmap(push)(directions),
        jax.vmap(lambda v: jax.jvp(ref, (z,), (v,))[1])(directions),
        atol=1e-12,
    )
    scanned = jax.jit(
        lambda inputs: jax.lax.scan(lambda carry, x: (carry, f(x)), 0, inputs)[1]
    )(jnp.stack([z, z]))
    np.testing.assert_allclose(scanned, jnp.stack([ref(z), ref(z)]))
    assert float(
        jax.hessian(lambda q: jnp.sum(f(z.at[0].set(q)) ** 2))(0.0)
    ) == pytest.approx(200.0)
    # Observe only the product so a matrix output is not a legitimate dense consumer.
    text = str(jax.make_jaxpr(f)(z))
    assert "scatter-add" in text
    assert ".dense(" not in model.artifact.file(ArtifactFile.BACKEND_SOURCE).read_text(
        encoding="utf-8"
    )
    assert not any(
        e.primitive.name == "scatter" for e in jax.make_jaxpr(f)(z).jaxpr.eqns
    )


def test_jax_multi_rhs_and_transpose_derivatives():
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(matrix_system()),
            target=targets.jax,
        )
    )
    multi = model.y.slice_for("Root::multi")
    transposed = model.y.slice_for("Root::transposed_product")

    def f(z):
        y = model.continuous_fn(0.0, jnp.zeros(0), jnp.zeros(0), z, jnp.zeros(0)).y
        return jnp.concatenate([y[multi], y[transposed]])

    def ref(z):
        A = jnp.array([[z[0], 0.0, 3.0], [0.0, 4.0, 0.0]])
        return jnp.concatenate(
            [(A @ z[4:10].reshape(3, 2)).reshape(-1), A.T @ z[10:12]]
        )

    z = jnp.asarray(point())
    for transform in [
        jax.jit,
        jax.jacfwd,
        jax.jacrev,
        lambda f: jax.hessian(lambda z: jnp.sum(f(z) ** 2)),
    ]:
        np.testing.assert_allclose(transform(f)(z), transform(ref)(z), atol=1e-11)


@pytest.mark.parametrize("symbol", [ca.SX, ca.MX])
def test_casadi_derivatives_and_generated_c(symbol, tmp_path):

    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(matrix_system()),
            target=targets.casadi,
        )
    )
    z = symbol.sym("z", 12)
    y = model.continuous_fn(0.0, [], [], z, []).y
    idx = model.y.slice_for("Root::vector")
    vector = y[idx]
    function = ca.Function(
        "matrix_derivatives",
        [z],
        [y, ca.jacobian(y, z), ca.hessian(ca.dot(vector, vector), z)[0]],
    )
    generator = ca.CodeGenerator("matrix.c")
    generator.add(function)
    generator.generate(str(tmp_path) + "/")
    lib = compile_c(tmp_path, [tmp_path / "matrix.c"], name="matrix").library
    native = ca.external("matrix_derivatives", str(lib))
    for actual, ref in zip(native(point()), function(point()), strict=True):
        np.testing.assert_allclose(actual, ref, atol=1e-11)
    assert np.asarray(function(point())[2])[0, 0] == pytest.approx(200.0)


def test_sparse_unsupported_operation_is_diagnosed():
    @fr.block
    def Bad():
        A = fr.math.matrix([[1.0, 0.0], [0.0, 2.0]], sparse=True)
        fr.output("y", fr.math.solve(A, fr.math.vector([1.0, 2.0])))

    @fr.system
    def System():
        b = Bad("bad")
        fr.export(y=b.y)

    with pytest.raises(BackendCapabilityError, match="sparse matrix"):
        runtime.bind(core.compiler.compile(core.compiler.prepare(System.build("Root"))))


@pytest.mark.parametrize("shape", [(1, 1), (1, 3), (3, 1), (3, 4)])
@pytest.mark.parametrize("sparse", [False, True])
def test_rank_and_exact_structure(shape, sparse):
    values = np.zeros((2, *shape))
    values[1, 0, 0] = 1e-200

    @fr.block
    def B():
        q = fr.input("q", 1)
        table = fr.resource.matrix_table("table", [[0.0, 1.0]], values, sparse=sparse)
        a = table(q)
        assert tuple(a.dim) == shape
        fr.output("A", a)

    @fr.system
    def S():
        q = fr.input("q", 1)
        b = B("b")
        q >> b.q
        fr.export(A=b.A)

    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(S.build("Root")),
            target=targets.numpy,
        )
    )
    for q in [0.0, 0.5, 1.0]:
        output = evaluate(model, np.array([q]))
        np.testing.assert_array_equal(output, (values[1] * q).reshape(-1))
    if sparse:
        resource = model.program.plan.resources["Root.b::table"]
        # A coefficient that is zero at the first node must still be stored.
        np.testing.assert_array_equal(
            _PAYLOADS.resolve(resource["data"]["columns"]), [0]
        )


@pytest.mark.parametrize(
    "target",
    [
        targets.numpy,
        targets.jax,
        targets.casadi,
    ],
)
def test_symbolic_matrix_and_zero_default_parameter_are_not_frozen(target):
    @fr.block
    def B():
        q = fr.input("q", 1)
        p = fr.param("p", (2, 2), default=np.zeros((2, 2)))
        matrix = fr.math.matrix([[q, 0.0], [0.0, 2.0]], sparse=True)
        fr.output(
            "y", matrix @ fr.math.vector([3.0, 4.0]) + p @ fr.math.vector([1.0, 2.0])
        )

    @fr.system
    def S():
        q = fr.input("q", 1)
        b = B("b")
        q >> b.q
        fr.export(y=b.y)

    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(S.build("Root")),
            target=target,
        )
    )
    result = model.continuous_fn(
        0.0,
        model.x.build(),
        model.xd.build(),
        model.u.build({"Root::q": [2.0]}),
        model.p.build({"Root.b::p": [[1.0, 2.0], [3.0, 4.0]]}),
    ).y
    np.testing.assert_allclose(model.to_numpy(result).reshape(-1), [11.0, 19.0])


@pytest.mark.parametrize("method", ["linear", "cubic"])
@pytest.mark.parametrize("target", [targets.jax, targets.casadi])
def test_multiaxis_mixed_ad_and_internal_query(method, target):
    grids = [np.array([-1.0, 0.0, 1.0, 2.0]), np.array([-2.0, 0.0, 2.0, 3.0])]
    a, b = np.meshgrid(*grids, indexing="ij")
    table = np.zeros((4, 4, 2, 3))
    table[..., 0, 0] = a * b
    table[..., 0, 2] = 3
    table[..., 1, 1] = 4

    @fr.block
    def B():
        x = fr.input("x", 3)
        A = fr.resource.matrix_table("table", grids, table, method=method, sparse=True)
        # First query is state/input dependent; AD must retain its chain term.
        fr.output("y", A(x[0] ** 2, x[1]) @ x)

    @fr.system
    def S():
        x = fr.input("x", 3)
        b = B("b")
        x >> b.x
        fr.export(y=b.y)

    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(S.build("Root")),
            target=target,
        )
    )
    z = np.array([0.4, 0.7, 1.2])
    if target is targets.jax:

        def f(x):
            return model.continuous_fn(
                0.0, jnp.zeros(0), jnp.zeros(0), x, jnp.zeros(0)
            ).y

        def ref(x):
            return jnp.stack([x[0] ** 3 * x[1] + 3 * x[2], 4 * x[1]])

        for transform in [
            jax.jacfwd,
            jax.jacrev,
            lambda f: jax.hessian(lambda x: jnp.sum(f(x) ** 2)),
            lambda f: jax.jacfwd(jax.jacfwd(jax.jacfwd(f))),
        ]:
            np.testing.assert_allclose(
                transform(f)(jnp.asarray(z)), transform(ref)(jnp.asarray(z)), atol=1e-10
            )
    else:
        x = ca.MX.sym("x", 3)
        y = model.mx.continuous_fn(0.0, [], [], x, []).y
        ref = ca.vertcat(x[0] ** 3 * x[1] + 3 * x[2], 4 * x[1])
        for _ in range(3):
            compare = ca.Function("compare", [x], [y, ref])
            actual, expected = compare(z)
            np.testing.assert_allclose(actual, expected, atol=1e-10)
            y = ca.jacobian(ca.vec(y), x)
            ref = ca.jacobian(ca.vec(ref), x)


@pytest.mark.parametrize("method", ["linear", "cubic"])
def test_native_batch_and_saved_native(method, tmp_path):
    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(),
        core.CompileOptions(),
        core.OperationContext(store=tmp_path / "cache"),
    )
    model = runtime.bind(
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
    scalar = runtime.bind(
        core.compiler.compile(
            model.program,
            target=targets.NativeTarget(),
            context=compiler_context,
            options=CompileOptions(
                prune_unused=model.target_program.description.prune_unused
            ),
        )
    )
    batch = runtime.bind(
        core.compiler.compile(
            model.program,
            target=targets.NativeBatchTarget(batch_size=2, num_threads=2),
            context=compiler_context,
            options=CompileOptions(
                prune_unused=model.target_program.description.prune_unused
            ),
        )
    )
    saved = core.artifacts.save(scalar.target_program, output_dir=tmp_path / "saved")
    loaded = runtime.bind(saved)
    z = point(0.2)
    reference = model.to_numpy(evaluate(model, z)).reshape(-1)
    for candidate in [scalar, loaded]:
        np.testing.assert_allclose(evaluate(candidate, z), reference, atol=2e-11)
    actual = batch.continuous_fn(
        0.0, batch.x.build(), batch.xd.build(), np.stack([z, z]), batch.p.build()
    ).y
    np.testing.assert_allclose(actual, np.stack([reference, reference]), atol=2e-11)


def test_matrix_table_bad_shape_and_coordinate_count():
    @fr.system
    def Bad():
        fr.resource.matrix_table("bad", [[0, 1]], np.zeros((2, 3)), sparse=True)

    with pytest.raises(ValueError, match="shape"):
        Bad.build("Root")

    @fr.system
    def Missing():
        table = fr.resource.matrix_table(
            "bad", [[0, 1]], np.zeros((2, 2, 3)), sparse=True
        )
        table()

    with pytest.raises(TypeError, match="coordinates"):
        Missing.build("Root")


def test_cpp_export_build_relocation_and_px4_export(tmp_path):
    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(),
        core.CompileOptions(),
        core.OperationContext(store=tmp_path / "cache"),
    )
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                matrix_system(method="cubic"),
                settings=compiler_settings,
                context=compiler_context,
            ),
            target=targets.casadi,
            options=compiler_options,
            context=compiler_context,
        )
    )
    project = core.projects.export(
        model.target_program,
        target=targets.CppTarget(),
        output_dir=tmp_path / "cpp",
        context=compiler_context,
    )
    second = core.projects.export(
        model.target_program,
        target=targets.CppTarget(),
        output_dir=tmp_path / "relocated",
        context=compiler_context,
    )
    assert second.artifact.key == project.artifact.key
    assert second.artifact.cache_hit
    # A caller populates ordinary inputs; generated C kernels are not patched.
    consumer = second.output_dir / "examples" / "smoke.cpp"
    text = consumer.read_text().replace(
        "#include <iostream>", "#include <iostream>\n#include <iomanip>"
    )
    text = text.replace(
        "std::array<double, Model::N_U> u{};",
        "std::array<double, Model::N_U> u{" + ",".join(map(str, point(0.2))) + "};",
    )
    text = text.replace(
        'std::cout << "x_next";', 'std::cout << std::setprecision(17) << "x_next";'
    )
    consumer.write_text(text)
    build = tmp_path / "build"
    subprocess.run(
        ["cmake", "-S", str(second.output_dir), "-B", str(build)],
        check=True,
        capture_output=True,
        text=True,
    )
    subprocess.run(
        ["cmake", "--build", str(build), "--config", "Release", "--parallel", "2"],
        check=True,
        capture_output=True,
        text=True,
    )
    executable = next(
        build.rglob(
            second.description.smoke_target + (".exe" if os.name == "nt" else "")
        )
    )
    result = subprocess.run(
        [
            str(executable),
            str(second.artifact.file(core.artifacts.ArtifactFile.NATIVE_RESOURCES)),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    line = next(line for line in result.stdout.splitlines() if line.startswith("y "))
    np.testing.assert_allclose(
        np.fromstring(line[2:], sep=" "),
        model.to_numpy(evaluate(model, point(0.2))).reshape(-1),
        atol=2e-11,
    )
    px4 = core.projects.export(
        model.target_program,
        target=targets.Px4Target(),
        output_dir=tmp_path / "px4",
        context=compiler_context,
    )
    assert px4.output_dir.is_dir()
    assert px4.artifact.key != project.artifact.key


@pytest.mark.parametrize(
    "values", [np.array([[True, False]]), np.array([[1 + 2j]]), np.array([[np.nan]])]
)
def test_invalid_static_dtype_and_nonfinite(values):
    @fr.system
    def S():
        fr.math.matrix(values, sparse=True)

    with pytest.raises((TypeError, ValueError), match="Matrix"):
        S.build("Root")


@pytest.mark.parametrize("mode", ["auto", "mx", "sx"])
def test_block_modes_and_cubic_empty_channels(mode):
    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(),
        core.CompileOptions(casadi=casadi_options.CasadiOptions(block_mode=mode)),
        core.OperationContext(),
    )
    for zero in [False, True]:
        model = runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(
                    matrix_system(method="cubic", zeros=zero),
                    settings=compiler_settings,
                    context=compiler_context,
                ),
                target=targets.casadi,
                options=compiler_options,
                context=compiler_context,
            )
        )
        actual = model.y.read(evaluate(model, point(0.3)), by="path")
        for name, expected_value in expected(point(0.3), zeros=zero).items():
            np.testing.assert_allclose(
                model.to_numpy(actual[f"Root::{name}"]).reshape(expected_value.shape),
                expected_value,
                atol=2e-11,
            )


def test_large_matrix_has_compact_source_and_resources():
    rows, cols = 180, 220
    column_ids = np.sort(
        (np.arange(rows)[:, None] + np.arange(7)[None, :] * 17) % cols, axis=1
    )
    data = np.zeros((4, rows, cols))
    for k in range(4):
        data[k, np.arange(rows)[:, None], column_ids] = (
            np.arange(rows * 7).reshape(rows, 7) + k
        )

    @fr.block
    def B():
        q = fr.input("q", 1)
        x = fr.input("x", cols)
        A = fr.resource.matrix_table("A", [[0.0, 1.0, 2.0, 3.0]], data, sparse=True)
        fr.output("y", A(q) @ x)

    @fr.system
    def S():
        q = fr.input("q", 1)
        x = fr.input("x", cols)
        b = B("b")
        q >> b.q
        x >> b.x
        fr.export(y=b.y)

    model = runtime.bind(core.compiler.compile(core.compiler.prepare(S.build("Root"))))
    assert (
        len(
            model.artifact.file(ArtifactFile.BACKEND_SOURCE).read_text(encoding="utf-8")
        )
        < 20000
    )
    assert model.function_set.continuous.n_nodes() < 100
    u = model.u.build({"Root::q": [0.5], "Root::x": np.ones(cols)})
    actual = evaluate(model, u)
    np.testing.assert_allclose(
        model.to_numpy(actual).reshape(-1), ((data[0] + data[1]) / 2) @ np.ones(cols)
    )
    shapes = [a.shape for a in model.program.assets.values()]
    assert (4, rows * 7) in shapes
    assert (4, rows, cols) not in shapes


@pytest.mark.parametrize("sparse", [False, True])
@pytest.mark.parametrize(
    "target",
    [targets.numpy, targets.casadi, targets.jax, targets.NativeTarget()],
)
def test_static_matrix_uses_resources_in_both_storage_modes(sparse, target, tmp_path):
    values = np.arange(1, 1201, dtype=float).reshape(30, 40)

    @fr.block
    def Product():
        x = fr.input("x", 40)
        matrix = fr.math.matrix(values, sparse=sparse)
        fr.output("y", matrix @ x)

    @fr.system
    def System():
        x = fr.input("x", 40)
        block = Product("product")
        x >> block.x
        fr.export(y=block.y)

    ir = System.build("Root")
    expected = values.sum(axis=1)
    # 声明固定的是当前值，不能让调用者随后修改数组而改变已登记的常量。
    values[:] = -1.0
    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(),
        core.CompileOptions(),
        core.OperationContext(store=tmp_path / "cache"),
    )
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                ir, settings=compiler_settings, context=compiler_context
            ),
            target=target,
            options=compiler_options,
            context=compiler_context,
        )
    )
    saved = core.artifacts.save(model.target_program, output_dir=tmp_path / "saved")
    loaded = runtime.bind(saved)
    assert len(model.program.plan.resources) == 1
    if isinstance(target, targets.NativeTarget):
        assert model.artifact.file(
            core.artifacts.ArtifactFile.NATIVE_RESOURCE_DESCRIPTION
        ).is_file()
    else:
        assert any(array.size == values.size for array in model.program.assets.values())
    for candidate in [model, loaded]:
        actual = evaluate(candidate, candidate.u.build({"Root::x": np.ones(40)}))
        np.testing.assert_allclose(candidate.to_numpy(actual).reshape(-1), expected)


@pytest.mark.parametrize("target", [targets.numpy, targets.casadi, targets.jax])
def test_matrix_expressions_outside_scope_and_bool_keep_original_contract(target):
    # 构建前的表达式没有资源副作用；同一表达式也能用于不同构建。
    constant = fr.math.matrix([[1.0, 2.0], [3.0, 4.0]])
    boolean = fr.math.matrix([[True, False], [False, True]])
    symbolic = fr.math.matrix([[constant[0, 0], 0.0], [0.0, 2.0]])
    assert boolean.dtype.lower() == "bool"

    @fr.block
    def Product():
        x = fr.input("x", 2)
        inside_bool = fr.math.matrix([[True, False], [False, True]])
        fr.output("constant", constant @ x)
        fr.output("symbolic", symbolic @ x)
        fr.output("boolean", boolean)
        fr.output("inside_bool", inside_bool)

    @fr.system
    def System():
        x = fr.input("x", 2)
        b = Product("b")
        x >> b.x
        fr.export(
            constant=b.constant,
            symbolic=b.symbolic,
            boolean=b.boolean,
            inside_bool=b.inside_bool,
        )

    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(),
        core.CompileOptions(),
        core.OperationContext(),
    )
    for _ in range(2):
        model = runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(
                    System.build("Root"),
                    settings=compiler_settings,
                    context=compiler_context,
                ),
                target=target,
                options=compiler_options,
                context=compiler_context,
            )
        )
        output = evaluate(model, model.u.build({"Root::x": [2.0, 3.0]}))
        actual = model.y.read(output, by="path")
        for name, expected in {
            "constant": [8.0, 18.0],
            "symbolic": [2.0, 6.0],
            "boolean": np.eye(2),
            "inside_bool": np.eye(2),
        }.items():
            np.testing.assert_allclose(
                model.to_numpy(actual[f"Root::{name}"]).reshape(
                    np.asarray(expected).shape
                ),
                expected,
            )


@pytest.mark.parametrize("kind", ["matrix", "interpolator"])
@pytest.mark.parametrize("shape", [2, (2, 2)])
@pytest.mark.parametrize("method", ["linear", "cubic"])
def test_resource_coordinate_shape_is_rejected_during_declaration(kind, shape, method):
    @fr.system
    def Invalid():
        q = fr.input("q", shape)
        if kind == "matrix":
            table = fr.resource.matrix_table(
                "table",
                [[0.0, 1.0, 2.0, 3.0]],
                np.ones((4, 2, 2)),
                method=method,
                sparse=True,
            )
        else:
            table = fr.resource.interpolator(
                "table",
                [[0.0, 1.0, 2.0, 3.0]],
                np.ones((4, 2)),
                method=method,
            )
        table(q)

    with pytest.raises(ValueError, match="coordinate 0 must be scalar"):
        Invalid.build("Root")


@pytest.mark.parametrize("grid", [[0.0, 0.0, 1.0], [0.0, 2.0, 1.0], [0.0, np.nan, 2.0]])
def test_matrix_and_channel_tables_share_linear_grid_validation(grid):
    @fr.system
    def Matrix():
        fr.resource.matrix_table("table", [grid], np.ones((3, 2, 2)))

    @fr.system
    def Channels():
        fr.resource.interpolator("table", [grid], np.ones((3, 4)))

    for definition in [Matrix, Channels]:
        with pytest.raises(ValueError, match="finite and strictly increasing"):
            definition.build("Root")


def test_resource_rendering_does_not_configure_lowerers():
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(matrix_system(method="cubic")),
            target=targets.casadi,
        )
    )
    analysis = _analyze_plan(
        model.program.plan,
        "casadi",
        model.program.resources,
        assets=model.program.assets,
    )
    views = dict(analysis.matrices.views)
    lowerer = _CasADiExpressionLowerer()
    lowerer.matrix_shapes = {"untouched": (1, 1)}
    lowerer.sparse_shapes = {"untouched": (1, 1)}
    lowerer.cubic_axes = {"untouched": ("name", ())}
    lowerer.linear_solvers = {(1, 1)}
    code = _render_resources(
        analysis.resources,
        backend_name="casadi",
        lowering=lowerer,
        cubic_implementation="symbolic",
    )
    assert lowerer.matrix_shapes == {"untouched": (1, 1)}
    assert lowerer.sparse_shapes == {"untouched": (1, 1)}
    assert lowerer.cubic_axes == {"untouched": ("name", ())}
    assert lowerer.linear_solvers == {(1, 1)}
    assert code.cubic_axes and "_MATRICES" in code.source
    assert analysis.matrices.views == views


@pytest.mark.parametrize("target", [targets.numpy, targets.casadi, targets.jax])
def test_matrix_views_stop_at_physical_ports(target):
    values = np.array([[2.0, 0.0, 3.0], [0.0, 4.0, 0.0]])

    @fr.block
    def Producer():
        fr.output("A", fr.math.matrix(values, sparse=True))

    @fr.block
    def Consumer():
        A = fr.input("A", (2, 3))
        x = fr.input("x", 3)
        # 端口提供普通稠密数组；不能沿生产者的编写期表达式错误传播稀疏限制。
        fr.output("y", (A + fr.math.matrix(np.ones((2, 3)))) @ x)

    @fr.system
    def System():
        x = fr.input("x", 3)
        producer = Producer("producer")
        consumer = Consumer("consumer")
        producer.A >> consumer.A
        x >> consumer.x
        fr.export(y=consumer.y)

    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(System.build("Root")),
            target=target,
        )
    )
    actual = evaluate(model, model.u.build({"Root::x": [1.0, 2.0, 3.0]}))
    np.testing.assert_allclose(
        model.to_numpy(actual).reshape(-1), (values + 1.0) @ np.array([1.0, 2.0, 3.0])
    )
