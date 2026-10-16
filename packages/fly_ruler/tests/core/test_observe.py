"""纯观测入口只计算输出闭包，跨后端及归档保持相同数学。"""

import json
import os
import subprocess
import sys

import casadi as ca
import fly_ruler_core as fr
import numpy as np
import pytest
from fly_ruler_core.codegen.casadi.persistence import (
    persist_casadi_function_set,
    restore_casadi_function_set,
)


def system():
    @fr.block
    def B():
        x = fr.state("x", 1, default=[2.0])
        xd = fr.dstate("memory", 1, default=[7.0])
        u = fr.input("u", 1)
        p = fr.param("p", default=3.0)
        bad = fr.math.solve(fr.math.matrix([[u]]), fr.math.vector([1.0]))
        fr.dynamics({x: bad})
        fr.next_step({xd: bad})
        fr.effects(unused=bad)
        fr.output("y", x**2 + xd + p * u)

    @fr.system
    def S():
        u = fr.input("u", 1)
        b = B("b")
        u >> b.u
        fr.export(y=b.y)

    return S.build("Root")


@pytest.mark.parametrize(
    "target",
    [
        fr.targets.numpy,
        fr.targets.casadi,
        fr.targets.jax,
        fr.targets.TorchTarget(dtype="float64"),
    ],
)
@pytest.mark.parametrize("prune", [True, False])
def test_observe_only_roots_and_restore(target, prune, tmp_path):
    compiler = fr.Compiler(
        fr.CompilerSpec(artifact_dir=tmp_path / "cache", prune_unused=prune)
    )
    model = compiler.compile(system(), target=target)
    for x, p in [(2.0, 3.0), (4.0, 8.0)]:
        # A singular solve in dynamics/next-step/effects must not be evaluated.
        with np.errstate(all="raise"):
            value = model.observe_fn(
                0.0,
                model.x.build({"Root.b::x": [x]}),
                model.xd.build({"Root.b::memory": [7.0]}),
                model.u.build({"Root::u": [0.0]}),
                model.p.build({"Root.b::p": p}),
            )
        np.testing.assert_allclose(model.to_numpy(value).reshape(-1), [x * x + 7])
    assert all(
        not b.effects and not b.dynamics and not b.next_step
        for b in model.inspect.raw_plan.output_slice.blocks
    )
    report = next(
        entry for entry in model.optimization.entries if entry.entry == "observe"
    )
    assert report.retained < report.total
    saved = compiler.save(model, output_dir=tmp_path / "bundle")
    restored = compiler.load(saved.path, target=target)
    np.testing.assert_allclose(
        restored.to_numpy(
            restored.observe_fn(
                0.0,
                restored.x.build({"Root.b::x": [2.0]}),
                restored.xd.build({"Root.b::memory": [7.0]}),
                restored.u.build(),
                restored.p.default(),
            )
        ).reshape(-1),
        [11.0],
    )


def test_observe_symbolic_high_order_and_legacy_archive(tmp_path):
    model = fr.Compiler(fr.CompilerSpec(cache_policy="off")).compile(
        system(), target=fr.targets.casadi
    )
    for view, cls in [(model.sx, ca.SX), (model.mx, ca.MX)]:
        z = cls.sym("z", 4)
        y = view.observe_fn(0.0, z[0], z[1], z[2], z[3])
        ref = z[0] ** 2 + z[1] + z[3] * z[2]
        for _ in range(3):
            actual, expected = ca.Function("check", [z], [y, ref])([2, 7, 0, 3])
            np.testing.assert_allclose(actual, expected)
            y = ca.jacobian(ca.vec(y), z)
            ref = ca.jacobian(ca.vec(ref), z)
    # Old function sets genuinely lack observation; no full continuous fallback.
    from dataclasses import replace

    old = replace(model.function_set, observe=None)
    files = persist_casadi_function_set(old, tmp_path)
    restored = restore_casadi_function_set(files, None)
    assert restored.observe is None and restored.numeric.observe_fn is None
    assert restored.continuous.name() == "continuous_fn"


@pytest.mark.parametrize("mode", ["external_npz", "embedded"])
@pytest.mark.parametrize("batch", [False, True])
def test_observe_native_batch_and_moved_new_process(mode, batch, tmp_path):
    compiler = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path / "cache"))
    base = compiler.compile(system(), target=fr.targets.casadi)
    target = (
        fr.targets.NativeBatchTarget(batch_size=2, num_threads=2, resource_mode=mode)
        if batch
        else fr.targets.NativeTarget(resource_mode=mode)
    )
    model = compiler.convert(base, target=target)
    x = np.array([[2.0], [4.0]]) if batch else np.array([2.0])
    xd = np.full((2, 1) if batch else (1,), 7.0)
    u = np.zeros((2, 1) if batch else (1,))
    p = np.full((2, 1) if batch else (1,), 3.0)
    expected = np.array([[11.0], [23.0]]) if batch else np.array([11.0])
    np.testing.assert_allclose(model.observe_fn(0.0, x, xd, u, p), expected)
    saved = compiler.save(model, output_dir=tmp_path / "bundle")
    moved = tmp_path / "moved bundle"
    saved.path.rename(moved)
    code = f"""import fly_ruler_core as fr,numpy as np,json
target=(fr.targets.NativeBatchTarget(batch_size=2,num_threads=2,
    resource_mode={mode!r}) if {batch!r}
    else fr.targets.NativeTarget(resource_mode={mode!r}))
m=fr.Compiler().load({str(moved)!r}, target=target)
y=m.observe_fn(0.,np.array({x.tolist()!r}),np.array({xd.tolist()!r}),np.array({u.tolist()!r}),np.array({p.tolist()!r}))
print(json.dumps(y.tolist()))"""
    result = subprocess.run(
        [sys.executable, "-c", code],
        env=os.environ,
        capture_output=True,
        text=True,
        check=True,
    )
    np.testing.assert_allclose(
        json.loads(result.stdout.strip().splitlines()[-1]), expected
    )


def test_observe_torch_batch_has_gradients_and_no_effect_solve():
    import torch

    model = fr.Compiler(fr.CompilerSpec(cache_policy="off")).compile(
        system(), target=fr.targets.TorchTarget(dtype="float64")
    )
    batch = model.batched(batch_size=2)
    x = torch.tensor([[2.0], [4.0]], dtype=torch.float64, requires_grad=True)
    y = batch.observe_fn(0.0, x, batch.xd.build(), batch.u.build(), batch.p.default())
    np.testing.assert_allclose(batch.to_numpy(y), [[11.0], [23.0]])
    (gradient,) = torch.autograd.grad(y.sum(), x, create_graph=True)
    np.testing.assert_allclose(gradient.detach().numpy(), [[4.0], [8.0]])
    (second,) = torch.autograd.grad(gradient.sum(), x)
    np.testing.assert_allclose(second.detach().numpy(), [[2.0], [2.0]])


@pytest.mark.parametrize("mode", ["external_npz", "embedded"])
def test_observe_cpp_offline_relocation_and_px4_export(mode, tmp_path):
    compiler = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path / "cache"))
    model = compiler.compile(system(), target=fr.targets.casadi)
    project = compiler.export(
        model,
        target=fr.targets.CppTarget(resource_mode=mode),
        output_dir=tmp_path / "project",
    )
    moved = tmp_path / "moved project"
    project.output_dir.rename(moved)
    (moved / "examples" / "smoke.cpp").write_text("""#include "flyruler_model.hpp"
#include <array>
int main() {
    FlyRulerModel model;
    double x[] = {2.}, xd[] = {7.}, u[] = {0.}, p[] = {3.}, y[] = {0.};
    model.observe(0., x, xd, u, p, y);
    return y[0] == 11. ? 0 : 1;
}
""")
    build = tmp_path / "build"
    subprocess.run(
        ["cmake", "-S", str(moved), "-B", str(build)],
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
        build.rglob("flyruler_model_smoke" + (".exe" if os.name == "nt" else ""))
    )
    subprocess.run(
        [str(executable)], cwd=tmp_path, check=True, capture_output=True, text=True
    )
    px4 = compiler.export(
        model, target=fr.targets.Px4Target(), output_dir=tmp_path / "px4"
    )
    headers = list(px4.output_dir.rglob("flyruler_model.hpp"))
    assert headers and "void observe(" in headers[0].read_text()


def test_observe_jax_jit_vmap_scan_and_third_ad():
    import jax
    import jax.numpy as jnp

    model = fr.Compiler(fr.CompilerSpec(cache_policy="off")).compile(
        system(), target=fr.targets.jax
    )

    def value(z):
        return model.observe_fn(0.0, z[:1], z[1:2], z[2:3], z[3:])

    def reference(z):
        return jnp.array([z[0] ** 2 + z[1] + z[2] * z[3]])

    z = jnp.array([2.0, 7.0, 0.4, 3.0])
    for transform in [
        jax.jit,
        jax.jacfwd,
        jax.jacrev,
        lambda f: jax.hessian(lambda x: jnp.sum(f(x) ** 2)),
        lambda f: jax.jacfwd(jax.jacfwd(jax.jacfwd(f))),
    ]:
        np.testing.assert_allclose(
            transform(value)(z), transform(reference)(z), atol=1e-11
        )
    points = jnp.stack([z, z.at[2].set(0.0)])
    np.testing.assert_allclose(
        jax.jit(jax.vmap(value))(points), jax.vmap(reference)(points)
    )
    scanned = jax.jit(lambda zs: jax.lax.scan(lambda c, x: (c, value(x)), 0, zs)[1])(
        points
    )
    np.testing.assert_allclose(scanned, jax.vmap(reference)(points))
