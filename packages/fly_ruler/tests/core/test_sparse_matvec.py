"""公共 CSR 声明、查询依赖 AD 与可搬迁持久化的端到端回归。"""

from __future__ import annotations

import json
import os
import subprocess
import sys

import casadi as ca
import fly_ruler_core as fr
import jax
import jax.numpy as jnp
import numpy as np
import pytest

_ROWS = [0, 2, 2, 3, 5]
_COLS = [0, 2, 1, 0, 2]
_GRIDS = [np.array([-1.0, 0.2, 2.0]), np.array([-2.0, 0.7, 1.5])]
_a, _b = np.meshgrid(*_GRIDS, indexing="ij")
_TABLE = np.stack([_a * _a + _b, _a * _b, _b * _b, _a + 2 * _b, _a * _a * _b], axis=-1)


def _system(table=False, query=False):
    @fr.block
    def Product():
        z = fr.input("z", 5 if table else 8)
        pattern = fr.resource.sparse_pattern(
            "structure", shape=(4, 3), row_ptr=_ROWS, columns=_COLS
        )
        if table:
            coefficients = fr.resource.interpolator("coefficients", _GRIDS, _TABLE)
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


def _formula(values, x, cat):
    return cat(
        values[0] * x[0] + values[1] * x[2],
        0 * x[0],
        values[2] * x[1],
        values[3] * x[0] + values[4] * x[2],
    )


def _reference(z, table, point):
    if not table:
        return _formula(z[:5], z[5:], ca.vertcat)
    indices = [
        int(np.clip(np.searchsorted(g, q, side="right") - 1, 0, len(g) - 2))
        for g, q in zip(_GRIDS, point, strict=False)
    ]
    i, j = indices
    a = (z[0] - _GRIDS[0][i]) / np.diff(_GRIDS[0])[i]
    b = (z[1] - _GRIDS[1][j]) / np.diff(_GRIDS[1])[j]
    values = (
        (1 - a) * (1 - b) * ca.DM(_TABLE[i, j])
        + a * (1 - b) * ca.DM(_TABLE[i + 1, j])
        + (1 - a) * b * ca.DM(_TABLE[i, j + 1])
        + a * b * ca.DM(_TABLE[i + 1, j + 1])
    )
    return _formula(values, z[2:], ca.vertcat)


@pytest.mark.parametrize("table", [False, True])
@pytest.mark.parametrize("symbol", ["SX", "MX"])
def test_values_jacobian_jvp_vjp_hvp_and_native_c(table, symbol, tmp_path):
    model = fr.Compiler(fr.CompilerSpec(cache_policy="off")).compile(
        _system(table), target=fr.targets.casadi
    )
    z = ca.SX.sym("z", model.n_u) if symbol == "SX" else ca.MX.sym("z", model.n_u)
    y = model.continuous_fn(0.0, [], [], z, []).y
    v = ca.DM(np.linspace(-0.3, 0.5, model.n_u))
    w = ca.DM([0.2, -0.5, 0.7, -0.1])
    outputs = [
        y,
        ca.jacobian(y, z),
        ca.jtimes(y, z, v),
        ca.jtimes(y, z, w, True),
        ca.jtimes(ca.gradient(ca.dot(y, y) / 2, z), z, v),
    ]
    evaluate = ca.Function("evaluate", [z], outputs)
    evaluate.save(str(tmp_path / "function.casadi"))
    restored = ca.Function.load(str(tmp_path / "function.casadi"))
    generator = ca.CodeGenerator("derivatives.c")
    generator.add(evaluate)
    generator.generate(str(tmp_path) + "/")
    subprocess.run(
        [
            "cc",
            "-O3",
            "-shared",
            "-fPIC",
            str(tmp_path / "derivatives.c"),
            "-o",
            str(tmp_path / "derivatives.so"),
            "-lm",
        ],
        check=True,
    )
    native = ca.external("evaluate", str(tmp_path / "derivatives.so"))
    points = (
        [
            [q, r, 0.4, -0.2, 0.7]
            for q, r in (
                (-1.4, 1.8),
                (0.2 - 1e-6, 0.7 - 1e-6),
                (0.2, 0.7),
                (0.2 + 1e-6, 0.7 + 1e-6),
                (0.8, 1.1),
            )
        ]
        if table
        else [[0, 1e-20, -0.5, 2.0, 0.7, 0.4, -0.2, 0.7]]
    )
    for point in points:
        s = ca.SX.sym("reference", model.n_u)
        ref_y = _reference(s, table, point)
        reference = ca.Function(
            "reference",
            [s],
            [
                ref_y,
                ca.jacobian(ref_y, s),
                ca.jtimes(ref_y, s, v),
                ca.jtimes(ref_y, s, w, True),
                ca.jtimes(ca.gradient(ca.dot(ref_y, ref_y) / 2, s), s, v),
            ],
        )
        for actual in (evaluate, restored, native):
            for a, b in zip(actual(point), reference(point), strict=True):
                np.testing.assert_allclose(a, b, rtol=2e-11, atol=2e-11)


def test_jax_transformations_preserve_values_and_x_derivatives():
    model = fr.Compiler(fr.CompilerSpec(cache_policy="off")).compile(
        _system(), target=fr.targets.jax
    )

    def value(z):
        return model.continuous_fn(0.0, jnp.zeros(0), jnp.zeros(0), z, jnp.zeros(0)).y

    def reference(z):
        return _formula(z[:5], z[5:], lambda *args: jnp.stack(args))

    point = jnp.array([0, 1e-20, -0.5, 2.0, 0.7, 0.4, -0.2, 0.7])
    v = jnp.linspace(-0.3, 0.5, 8)
    for fn in (
        jax.jit,
        jax.jacfwd,
        jax.jacrev,
        lambda f: jax.hessian(lambda z: jnp.sum(f(z) ** 2)),
    ):
        np.testing.assert_allclose(fn(value)(point), fn(reference)(point), atol=1e-12)
    np.testing.assert_allclose(
        jax.jvp(value, (point,), (v,))[1], jax.jvp(reference, (point,), (v,))[1]
    )
    np.testing.assert_allclose(
        jax.vjp(value, point)[1](jnp.ones(4))[0],
        jax.vjp(reference, point)[1](jnp.ones(4))[0],
    )


@pytest.mark.parametrize(
    "target",
    [fr.targets.numpy, fr.targets.jax, fr.targets.casadi, fr.targets.NativeTarget()],
)
def test_sparse_table_values_and_save_load(target, tmp_path):
    compiler = fr.Compiler(
        fr.CompilerSpec(cache_policy="off", artifact_dir=tmp_path / "cache")
    )
    model = compiler.compile(_system(True), target=target)
    saved = compiler.save(model, output_dir=tmp_path / "bundle")
    restored = compiler.load(saved.path, target=target)
    for point in ([0.2, 0.7, 0.4, -0.2, 0.7], [-2, 2, -0.1, 0.5, 0.9]):
        z = ca.SX.sym("z", 5)
        expected = ca.Function("reference", [z], [_reference(z, True, point)])(point)
        for candidate in (model, restored):
            actual = candidate.continuous_fn(
                0.0,
                candidate.x.build(),
                candidate.xd.build(),
                np.array(point),
                candidate.p.default(),
            ).y
            np.testing.assert_allclose(
                candidate.to_numpy(actual).reshape(-1),
                np.asarray(expected).reshape(-1),
                atol=1e-12,
            )


def test_large_pattern_uses_payload_and_loads_in_new_process(tmp_path):
    n = 1500

    @fr.block
    def Large():
        x = fr.input("x", n)
        v = fr.param("values", default=np.ones(n))
        pattern = fr.resource.sparse_pattern(
            "identity", shape=(n, n), row_ptr=list(range(n + 1)), columns=list(range(n))
        )
        fr.output("value", fr.math.sparse_matvec(v, x, pattern=pattern))

    @fr.system
    def System():
        x = fr.input("x", n)
        block = Large("product")
        x >> block.x
        fr.export(value=block.value)

    compiler = fr.Compiler(fr.CompilerSpec(cache_policy="off"))
    model = compiler.compile(System.build("Root"), target=fr.targets.numpy)
    saved = compiler.save(model, output_dir=tmp_path / "bundle")
    resources = model.inspect.raw_plan.resources
    assert (
        resources["Root.product::identity"]["data"]["columns"]["__flyruler_payload__"]
        == "external_array"
    )
    code = (
        "import fly_ruler_core as fr,numpy as np,sys; "
        "m=fr.Compiler.load(sys.argv[1],target=fr.targets.numpy); "
        "r=m.continuous_fn(0.,m.x.build(),m.xd.build(),"
        "np.arange(m.n_u,dtype=float),m.p.default()); "
        "np.testing.assert_allclose(r.y,np.arange(m.n_u))"
    )
    subprocess.run(
        [sys.executable, "-c", code, str(saved.path)],
        cwd=tmp_path,
        env=os.environ.copy(),
        check=True,
    )
    assert len(json.dumps(resources)) < 2000


@pytest.mark.parametrize(
    "row_ptr,columns",
    [
        ([0, 2, 1], [0]),
        ([0, 1, 2], [0, 3]),
        ([0, 2, 2], [1, 1]),
        ([0, 1], [0]),
        ([0, 1, 1], [0.5]),
    ],
)
def test_invalid_csr_rejected(row_ptr, columns):
    @fr.block
    def Bad():
        fr.resource.sparse_pattern(
            "bad", shape=(2, 3), row_ptr=row_ptr, columns=columns
        )

    @fr.system
    def System():
        Bad("bad")

    with pytest.raises(ValueError):
        System.build("Root")


def test_jax_table_query_dependency_and_hvp():
    model = fr.Compiler(fr.CompilerSpec(cache_policy="off")).compile(
        _system(True), target=fr.targets.jax
    )

    def value(z):
        return model.continuous_fn(0.0, jnp.zeros(0), jnp.zeros(0), z, jnp.zeros(0)).y

    for point in (
        [0.4, 0.9, 0.4, -0.2, 0.7],
        [-1.4, 1.8, 0.4, -0.2, 0.7],
        [0.2, 0.7, 0.4, -0.2, 0.7],
    ):
        z = ca.SX.sym("z", 5)
        ref = _reference(z, True, point)
        reference = ca.Function(
            "reference",
            [z],
            [ref, ca.jacobian(ref, z), ca.hessian(ca.dot(ref, ref) / 2, z)[0]],
        )
        expected = reference(point)
        q = jnp.array(point)
        np.testing.assert_allclose(
            jax.jit(value)(q), np.array(expected[0]).reshape(-1), atol=1e-12
        )
        np.testing.assert_allclose(jax.jacfwd(value)(q), expected[1], atol=1e-12)
        np.testing.assert_allclose(jax.jacrev(value)(q), expected[1], atol=1e-12)
        np.testing.assert_allclose(
            jax.hessian(lambda z: jnp.sum(value(z) ** 2) / 2)(q),
            expected[2],
            atol=1e-11,
        )


def test_pattern_input_metadata_rejects_wrong_vector_lengths():
    @fr.block
    def Bad():
        pattern = fr.resource.sparse_pattern(
            "structure", shape=(4, 3), row_ptr=_ROWS, columns=_COLS
        )
        fr.math.sparse_matvec(fr.input("values", 4), fr.input("x", 3), pattern=pattern)

    @fr.system
    def System():
        Bad("bad")

    with pytest.raises(ValueError, match="requires values"):
        System.build("Root")


@pytest.mark.parametrize(
    "target", [fr.targets.numpy, fr.targets.jax, fr.targets.casadi]
)
def test_empty_pattern_preserves_zero_rows(target):
    @fr.block
    def Empty():
        x = fr.input("x", 3)
        pattern = fr.resource.sparse_pattern(
            "empty", shape=(2, 3), row_ptr=[0, 0, 0], columns=[]
        )
        fr.output("y", fr.math.sparse_matvec(fr.math.zeros(0), x, pattern=pattern))

    @fr.system
    def System():
        x = fr.input("x", 3)
        b = Empty("empty")
        x >> b.x
        fr.export(y=b.y)

    model = fr.Compiler(fr.CompilerSpec(cache_policy="off")).compile(
        System.build("Root"), target=target
    )
    result = model.continuous_fn(
        0.0,
        model.x.build(),
        model.xd.build(),
        np.array([1.0, 2.0, 3.0]),
        model.p.default(),
    ).y
    np.testing.assert_array_equal(model.to_numpy(result).reshape(-1), [0.0, 0.0])
    if target is fr.targets.numpy:
        assert isinstance(result, np.ndarray)
        assert result.dtype == np.float64


def test_torch_sparse_gradient_includes_zero_coefficients():
    torch = pytest.importorskip("torch")
    model = fr.Compiler(fr.CompilerSpec(cache_policy="off")).compile(
        _system(), target=fr.targets.TorchTarget(dtype="float64")
    )
    point = torch.tensor(
        [0.0, 1e-20, -0.5, 2.0, 0.7, 0.4, -0.2, 0.7],
        dtype=torch.float64,
        requires_grad=True,
    )
    value = model.continuous_fn(
        0.0, model.x.build(), model.xd.build(), point, model.p.default()
    ).y
    expected = _formula(point[:5], point[5:], lambda *args: torch.stack(args))
    torch.testing.assert_close(value, expected)
    torch.testing.assert_close(
        torch.autograd.grad(value.sum(), point, create_graph=True)[0],
        torch.autograd.grad(expected.sum(), point, create_graph=True)[0],
    )


@pytest.mark.parametrize(
    "target", [fr.targets.numpy, fr.targets.jax, fr.targets.casadi]
)
def test_single_entry_pattern_accepts_scalar_inputs(target):
    @fr.block
    def Scalar():
        x = fr.input("x", 1)
        pattern = fr.resource.sparse_pattern(
            "scalar", shape=(1, 1), row_ptr=[0, 1], columns=[0]
        )
        fr.output("y", fr.math.sparse_matvec(x, x, pattern=pattern))

    @fr.system
    def System():
        x = fr.input("x", 1)
        b = Scalar("scalar")
        x >> b.x
        fr.export(y=b.y)

    model = fr.Compiler(fr.CompilerSpec(cache_policy="off")).compile(
        System.build("Root"), target=target
    )
    r = model.continuous_fn(
        0.0, model.x.build(), model.xd.build(), np.array([2.0]), model.p.default()
    )
    np.testing.assert_allclose(model.to_numpy(r.y).reshape(-1), [4.0])


@pytest.mark.parametrize(
    "target", [fr.targets.jax, fr.targets.casadi, fr.targets.NativeTarget()]
)
def test_public_system_jacobian_through_sparse_table(target):
    model = fr.Compiler(fr.CompilerSpec(cache_policy="off")).compile(
        _system(True, query=True), target=target
    )
    point = np.array([0.4, 0.9, 0.4, -0.2, 0.7])
    result = model.continuous_fn(
        0.0, model.x.build(), model.xd.build(), point, model.p.default()
    )
    gain = model.y.read(result.y, by="path")["Root::gain"]
    z = ca.SX.sym("z", 5)
    value = _reference(z, True, point)
    reference = ca.Function("reference", [z], [ca.jacobian(value, z)])
    np.testing.assert_allclose(model.to_numpy(gain), reference(point), atol=1e-12)
