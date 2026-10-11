"""Cubic 的 native、C 高阶导数、缓存及可搬迁产物。"""

import shutil
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import casadi as ca
import fly_ruler_core as fr
import numpy as np
import pytest

from .test_resource_cubic import (
    analytic,
    casadi_evaluator,
    definition,
    grids_for,
    values_for,
)


@pytest.mark.parametrize("d", [1, 2])
def test_public_native_batch_and_generated_hessian(d, tmp_path):
    grids = [np.arange(4, dtype=float)] if d == 1 else grids_for(d)
    values = grids[0][:, None] ** 2 if d == 1 else values_for(grids)
    builder = definition(grids, values)
    compiler = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path))
    symbolic = compiler.compile(builder)
    native = compiler.convert(symbolic, target=fr.targets.NativeTarget())
    batch = compiler.convert(
        symbolic, target=fr.targets.NativeBatchTarget(batch_size=3, num_threads=1)
    )
    points = (
        np.array([[0.5], [-1.1], [3.2]])
        if d == 1
        else np.array([[0.3, 0.43], [-1.1, 1.5], [0.1, 0.23]])
    )

    def reference(point):
        return (
            (point**2, np.array([2 * point]), np.array([[[2.0]]]))
            if d == 1
            else analytic(point)
        )

    named = batch.y.read(
        batch.continuous_fn(
            0.0, batch.x.build(), batch.xd.build(), points, batch.p.build()
        ).y,
        by="path",
    )
    for row, point in enumerate(points):
        v, j, _ = reference(point)
        scalar = native.y.read(
            native.continuous_fn(
                0.0, native.x.build(), native.xd.build(), point, native.p.build()
            ).y,
            by="path",
        )
        for key, expected in [("value", v), ("gain", j)]:
            np.testing.assert_allclose(
                scalar["Root::" + key].reshape(expected.shape), expected, atol=1e-10
            )
            np.testing.assert_allclose(
                named["Root::" + key][row].reshape(expected.shape), expected, atol=1e-10
            )
    evaluate = casadi_evaluator(symbolic, d)
    z = ca.SX.sym("z", d)
    outputs = list(evaluate(z))
    generated = ca.Function(
        "cubic_hessian_c",
        [z],
        outputs,
        {"jit": True, "jit_options": {"directory": str(tmp_path) + "/"}},
    )
    restored = ca.Function.deserialize(evaluate.serialize())
    for point in points:
        v, j, h = reference(point)
        for f in (generated, restored):
            a, b, c = f(point)
            np.testing.assert_allclose(np.asarray(a).ravel(), v, atol=1e-10)
            np.testing.assert_allclose(b, j, atol=1e-10)
            np.testing.assert_allclose(
                c, h.reshape(v.size * d, d, order="F"), atol=1e-9
            )


@pytest.mark.parametrize("backend", ["numpy", "casadi", "jax", "torch"])
def test_cache_and_relocated_bundle(backend, tmp_path):
    if backend in ("jax", "torch"):
        pytest.importorskip(backend)
    target = (
        fr.targets.TorchTarget(dtype="float64")
        if backend == "torch"
        else {
            "numpy": fr.targets.numpy,
            "casadi": fr.targets.casadi,
            "jax": fr.targets.jax,
        }[backend]
    )
    grids = [np.linspace(-0.9, 1.25, 9) + axis * 0.13 for axis in range(3)]
    compiler = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path / "cache"))
    first = compiler.compile(
        definition(grids, values_for(grids), gain=backend != "numpy"), target=target
    )
    hit = compiler.compile(
        definition(grids, values_for(grids), gain=backend != "numpy"), target=target
    )
    assert hit.artifact.cache_hit
    saved = compiler.save(first, output_dir=tmp_path / "saved")
    shutil.move(str(saved.path), tmp_path / "relocated")
    shutil.rmtree(tmp_path / "cache")
    loaded = fr.Compiler.load(tmp_path / "relocated", target=target)
    for model in (hit, loaded):
        point = np.array([0.3, 0.43, 0.56])
        result = model.continuous_fn(
            0.0,
            model.x.build(),
            model.xd.build(),
            model.u.build({"Root::z": point}),
            model.p.build(),
        )
        named = model.y.read(result.y, by="path")
        v, j, _ = analytic(point)
        np.testing.assert_allclose(
            model.to_numpy(named["Root::value"]).ravel(), v, atol=1e-10
        )
        if backend != "numpy":
            np.testing.assert_allclose(
                model.to_numpy(named["Root::gain"]), j, atol=1e-10
            )
        if backend == "casadi":
            np.testing.assert_allclose(
                casadi_evaluator(model, 3)(point)[2],
                analytic(point)[2].reshape(6, 3, order="F"),
                atol=1e-9,
            )
            script = """
import sys
import casadi as ca
import fly_ruler_core as fr
import numpy as np
model = fr.Compiler.load(sys.argv[1], target=fr.targets.casadi)
z = ca.SX.sym('z', 3)
named = model.y.read(model.continuous_fn(0., [], [], z, []).y, by='path')
hessian = ca.Function('h', [z], [ca.jacobian(ca.vec(named['Root::gain']), z)])
assert np.all(np.isfinite(np.asarray(hessian([.3,.43,.56]))))
np.testing.assert_allclose(np.asarray(hessian([.3,.43,.56]))[0,0], 2.66, atol=1e-9)
"""
            subprocess.run(
                [sys.executable, "-c", script, str(tmp_path / "relocated")], check=True
            )


@pytest.mark.parametrize("backend", ["casadi", "jax"])
def test_rhs_using_spline_slope_flow_jvp_crosses_knot(backend):
    if backend == "jax":
        pytest.importorskip("jax")
    grid = np.array([-1.0, -0.3, 0.0, 0.2, 0.7, 1.2])
    values = np.sin(grid)

    @fr.block
    def Lookup():
        z = fr.input("z", 1)
        table = fr.resource.interpolator("table", [grid], values, method="cubic")
        fr.output("value", table(z))

    @fr.block
    def Integrator():
        slope = fr.input("slope", 1)
        state = fr.state("x", 1)
        fr.output("state", state)
        fr.dynamics({state: slope})

    @fr.system
    def System():
        state = Integrator("integrator")
        lookup = Lookup("lookup")
        state.state >> lookup.z
        gain = fr.jacobian(output=lookup.value, wrt=lookup.z)
        gain >> state.slope
        fr.export(state=state.state)

    model = fr.Compiler(
        fr.CompilerSpec(cache_policy="off", integrator="rk4", dt=0.02)
    ).compile(
        System.build("Root"),
        target=fr.targets.jax if backend == "jax" else fr.targets.casadi,
    )
    from scipy.interpolate import CubicSpline

    spline = CubicSpline(grid, values)

    def independent(x):
        dt = 0.02
        k1 = spline(x, 1)
        k2 = spline(x + dt * k1 / 2, 1)
        k3 = spline(x + dt * k2 / 2, 1)
        k4 = spline(x + dt * k3, 1)
        return x + dt * (k1 + 2 * k2 + 2 * k3 + k4) / 6

    if backend == "jax":
        import jax
        import jax.numpy as jnp

        def step(x):
            e = jnp.zeros(0)
            return model.discrete_fn(0.0, x, e, e, e)[0]

        differentiate = jax.jit(
            lambda x: jax.jvp(step, (jnp.reshape(x, (1,)),), (jnp.ones(1),))[1][0]
        )
    else:
        x = ca.SX.sym("x")
        next_state = model.discrete_fn(0.0, x, [], [], [])[0]
        differentiate = ca.Function(
            "flow_jvp", [x], [ca.jtimes(next_state, x, ca.SX(1.0))]
        )
    for start in [-0.01, 0.0, 0.19, 0.2, 0.69]:
        finite = (independent(start + 1e-6) - independent(start - 1e-6)) / 2e-6
        np.testing.assert_allclose(
            float(differentiate(start)), finite, rtol=1e-7, atol=1e-8
        )


def test_native_cache_fingerprint_includes_actual_codegen_files(tmp_path):
    grids = grids_for(1)
    compiler = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path))
    model = compiler.compile(definition(grids, values_for(grids)))
    first = compiler.convert(model, target=fr.targets.NativeTarget())
    from fly_ruler_core.codegen.casadi import native

    codegen_path = Path(native.__file__).resolve()
    original = Path.read_bytes

    def changed(path):
        content = original(path)
        return (
            content + b"\n# fingerprint probe\n"
            if path.resolve() == codegen_path
            else content
        )

    with patch.object(Path, "read_bytes", changed):
        second = compiler.convert(model, target=fr.targets.NativeTarget())
    assert second.artifact.key != first.artifact.key
    assert not second.artifact.cache_hit


@pytest.mark.parametrize("backend", ["numpy", "jax"])
def test_program_cache_fingerprint_includes_resource_preparation(tmp_path, backend):
    if backend == "jax":
        pytest.importorskip("jax")
        from fly_ruler_core.codegen.jax import resources
    else:
        from fly_ruler_core.codegen import resources

    compiler = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path))
    grids = grids_for(1)
    builder = definition(grids, values_for(grids), gain=False)
    target = fr.targets.numpy if backend == "numpy" else fr.targets.jax
    first = compiler.compile(builder, target=target)
    source = Path(resources.__file__).resolve()
    original = Path.read_bytes

    def changed(path):
        content = original(path)
        return (
            content + b"\n# preparation fingerprint probe\n"
            if path.resolve() == source
            else content
        )

    with patch.object(Path, "read_bytes", changed):
        second = compiler.compile(builder, target=target)
    assert second.artifact.key != first.artifact.key
    assert not second.artifact.cache_hit
    point = np.array([0.3])
    for model in (first, second):
        named = model.y.read(model.continuous_fn(0.0, [], [], point, []).y, by="path")
        np.testing.assert_allclose(
            model.to_numpy(named["Root::value"]).ravel(), analytic(point)[0], atol=1e-10
        )
