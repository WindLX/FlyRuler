"""Cubic 的 native、C 高阶导数、缓存及可搬迁产物。"""

import shutil
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import casadi as ca
import fly_ruler_core as core
import numpy as np
import pytest
from fly_ruler_core import api as fr
from fly_ruler_core import artifacts, runtime, targets
from fly_ruler_core.codegen.options import CompileOptions
from fly_ruler_core.codegen.python.analysis import _analyze_plan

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
    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(),
        core.CompileOptions(),
        core.OperationContext(store=tmp_path),
    )
    symbolic = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                builder, settings=compiler_settings, context=compiler_context
            ),
            options=compiler_options,
            context=compiler_context,
        )
    )
    native = runtime.bind(
        core.compiler.compile(
            symbolic.program,
            target=targets.NativeTarget(),
            context=compiler_context,
            options=CompileOptions(
                prune_unused=symbolic.target_program.description.prune_unused
            ),
        )
    )
    batch = runtime.bind(
        core.compiler.compile(
            symbolic.program,
            target=targets.NativeBatchTarget(batch_size=3, num_threads=1),
            context=compiler_context,
            options=CompileOptions(
                prune_unused=symbolic.target_program.description.prune_unused
            ),
        )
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


@pytest.mark.parametrize("backend", ["numpy", "casadi", "jax"])
def test_cache_and_relocated_bundle(backend, tmp_path):
    if backend in ("jax",):
        pytest.importorskip(backend)
    target = {
        "numpy": targets.numpy,
        "casadi": targets.casadi,
        "jax": targets.jax,
    }[backend]
    grids = [np.linspace(-0.9, 1.25, 9) + axis * 0.13 for axis in range(3)]
    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(),
        core.CompileOptions(),
        core.OperationContext(store=tmp_path / "cache"),
    )
    first = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                definition(grids, values_for(grids), gain=backend != "numpy"),
                settings=compiler_settings,
                context=compiler_context,
            ),
            target=target,
            options=compiler_options,
            context=compiler_context,
        )
    )
    hit = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                definition(grids, values_for(grids), gain=backend != "numpy"),
                settings=compiler_settings,
                context=compiler_context,
            ),
            target=target,
            options=compiler_options,
            context=compiler_context,
        )
    )
    assert hit.artifact.cache_hit
    saved = core.artifacts.save(first.target_program, output_dir=tmp_path / "saved")
    shutil.move(str(saved), tmp_path / "relocated")
    shutil.rmtree(tmp_path / "cache")
    loaded = runtime.bind(tmp_path / "relocated")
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
from fly_ruler_core import runtime
from fly_ruler_core import targets

import sys
import casadi as ca
import fly_ruler_core as core
from fly_ruler_core import api as fr
import numpy as np

model = runtime.bind(sys.argv[1])
z = ca.SX.sym("z", 3)
named = model.y.read(model.continuous_fn(0.0, [], [], z, []).y, by="path")
hessian = ca.Function("h", [z], [ca.jacobian(ca.vec(named["Root::gain"]), z)])
assert np.all(np.isfinite(np.asarray(hessian([0.3, 0.43, 0.56]))))
np.testing.assert_allclose(
    np.asarray(hessian([0.3, 0.43, 0.56]))[0, 0], 2.66, atol=1e-9
)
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

    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(integrator="rk4", dt=0.02),
        core.CompileOptions(),
        core.OperationContext(),
    )
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                System.build("Root"),
                settings=compiler_settings,
                context=compiler_context,
            ),
            target=targets.jax if backend == "jax" else targets.casadi,
            options=compiler_options,
            context=compiler_context,
        )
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
        from fly_ruler_core.codegen.casadi.cubic_kernel import _lower_cubic_program

        x = ca.SX.sym("x")
        next_state = model.discrete_fn(0.0, x, [], [], [])[0]
        differentiate = ca.Function(
            "flow_jvp", [x], [ca.jtimes(next_state, x, ca.SX(1.0))]
        )
        lowered = _lower_cubic_program(
            model.program.plan,
            model.layout,
            model.settings,
            model.function_set.graph,
            analysis=_analyze_plan(
                model.program.plan,
                "casadi",
                model.program.resources,
                assets=model.program.assets,
                prune_unused=model.target_program.description.prune_unused,
            ),
            options=CompileOptions(
                prune_unused=model.target_program.description.prune_unused
            ),
        )
        fused_next = lowered.discrete(0.0, x, [], [], [])[0]
        compiled_jvp = ca.Function(
            "compiled_flow_jvp",
            [x],
            [ca.jtimes(fused_next, x, ca.SX(1.0))],
            {"jit": True, "jit_options": {"flags": ["-O3"]}},
        )
    for start in [-0.01, 0.0, 0.19, 0.2, 0.69]:
        finite = (independent(start + 1e-6) - independent(start - 1e-6)) / 2e-6
        np.testing.assert_allclose(
            float(differentiate(start)), finite, rtol=1e-7, atol=1e-8
        )
        if backend == "casadi":
            np.testing.assert_allclose(
                float(compiled_jvp(start)), finite, rtol=1e-7, atol=1e-8
            )


def test_native_cache_fingerprint_includes_actual_codegen_files(tmp_path):
    grids = grids_for(1)
    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(),
        core.CompileOptions(),
        core.OperationContext(store=tmp_path),
    )
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                definition(grids, values_for(grids)),
                settings=compiler_settings,
                context=compiler_context,
            ),
            options=compiler_options,
            context=compiler_context,
        )
    )
    first = runtime.bind(
        core.compiler.compile(
            model.program,
            target=targets.NativeTarget(),
            context=compiler_context,
            options=CompileOptions(
                prune_unused=model.target_program.description.prune_unused
            ),
        )
    )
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
        second = runtime.bind(
            core.compiler.compile(
                model.program,
                target=targets.NativeTarget(),
                context=compiler_context,
                options=CompileOptions(
                    prune_unused=model.target_program.description.prune_unused
                ),
            )
        )
    assert second.artifact.key != first.artifact.key
    assert not second.artifact.cache_hit


def test_fused_c_lowering_and_canonical_relocated_artifacts(tmp_path):
    """持久图继续 AD；独立旧模板与 native 资源输入分别数值对拍。"""
    from fly_ruler_core.codegen.casadi.cubic_kernel import _lower_cubic_program

    grids = [g[[0, 1, -2, -1]] for g in grids_for(4)]
    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(),
        core.CompileOptions(),
        core.OperationContext(store=tmp_path / "cache"),
    )
    symbolic = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                definition(grids, values_for(grids)),
                settings=compiler_settings,
                context=compiler_context,
            ),
            options=compiler_options,
            context=compiler_context,
        )
    )
    assert all(
        f.class_name() != "External"
        for f in symbolic.function_set.continuous.find_functions(-1)
    )
    saved = core.artifacts.save(
        symbolic.target_program, output_dir=tmp_path / "symbolic"
    )
    shutil.move(str(saved), tmp_path / "moved_symbolic")
    loaded = runtime.bind(tmp_path / "moved_symbolic")
    lowered = _lower_cubic_program(
        loaded.program.plan,
        loaded.layout,
        loaded.settings,
        loaded.function_set.graph,
        analysis=_analyze_plan(
            loaded.program.plan,
            "casadi",
            loaded.program.resources,
            assets=loaded.program.assets,
            prune_unused=loaded.target_program.description.prune_unused,
        ),
        options=CompileOptions(
            prune_unused=loaded.target_program.description.prune_unused
        ),
    )
    q = ca.SX.sym("q", 4)
    _, _, output, _ = lowered.continuous(0.0, [], [], q, [])
    named = loaded.y.read(output, by="path")
    gain = named["Root::gain"]
    hvp = ca.jtimes(gain, q, ca.DM.ones(4))
    mixed = named["Root::value"]
    for axis in range(4):
        mixed = ca.jacobian(mixed, q)[:, axis]
    evaluator = ca.Function("compiled_higher", [q], [hvp, mixed])
    generator = ca.CodeGenerator("independent.c")
    generator.add(evaluator)
    generator.generate(str(tmp_path) + "/")
    c_source = (tmp_path / "independent.c").read_text()
    # 顶层装配若强制 never_inline，会把未消费的输出也带入四阶 AD，
    # 使此固定的小表由约 2.27MB 膨胀到 7.32MB。
    assert len(c_source.encode()) < 3_000_000
    assert "fr_coef" in c_source
    assert "fly_ruler_cubic_" not in c_source
    library = tmp_path / "independent.so"
    subprocess.run(
        [
            "cc",
            # This fourth-order gate checks generated semantics. O1 avoids
            # expensive high-order graph optimisation; native stays Release.
            "-O1",
            "-fPIC",
            "-shared",
            str(tmp_path / "independent.c"),
            "-o",
            str(library),
            "-lm",
        ],
        check=True,
    )
    independent = ca.external("compiled_higher", str(library))
    for point in ([0.3, 0.43, 0.56, 0.69], [-1.2, 1.5, -1.3, 1.8]):
        h, fourth = independent(point)
        np.testing.assert_allclose(h, analytic(point)[2].sum(axis=-1), atol=1e-9)
        np.testing.assert_allclose(fourth, [[1.0], [2.0]], atol=1e-9)
    native = runtime.bind(
        core.compiler.compile(
            loaded.program,
            target=targets.NativeTarget(),
            context=compiler_context,
            options=CompileOptions(
                prune_unused=loaded.target_program.description.prune_unused
            ),
        )
    )
    native_sources = native.artifact.file(
        artifacts.ArtifactFile.GENERATED_C_SOURCE
    ).parent
    generated = "\n".join(
        path.read_text() for path in sorted((native_sources / "units").glob("*.c"))
    )
    assert "fr_coef" not in generated
    assert artifacts.ArtifactFile.NATIVE_RESOURCE_DESCRIPTION in native.artifact.files
    assert artifacts.ArtifactFile.NATIVE_RESOURCES in native.artifact.files
    core.artifacts.save(native.target_program, output_dir=tmp_path / "native")
    shutil.move(tmp_path / "native", tmp_path / "moved_native")
    shutil.rmtree(tmp_path / "cache")
    script = """
from fly_ruler_core import runtime
import sys, casadi as ca, numpy as np
from fly_ruler_core import artifacts

symbolic = runtime.bind(sys.argv[1])
q = ca.SX.sym("q", 4)
named = symbolic.y.read(symbolic.continuous_fn(0, [], [], q, []).y, by="path")
h = ca.Function("reloaded_h", [q], [ca.jacobian(ca.vec(named["Root::gain"]), q)])
np.testing.assert_allclose(
    np.asarray(h([0.3, 0.43, 0.56, 0.69]))[0, 0], 2.66, atol=1e-9
)
native = runtime.bind(sys.argv[2])
point = [0.3, 0.43, 0.56, 0.69]
a = native.continuous_fn(0, [], [], point, []).y
b = symbolic.continuous_fn(0, [], [], point, []).y
np.testing.assert_allclose(np.asarray(a).ravel(), np.asarray(b).ravel(), atol=1e-9)
"""
    subprocess.run(
        [
            sys.executable,
            "-c",
            script,
            str(tmp_path / "moved_symbolic"),
            str(tmp_path / "moved_native"),
        ],
        check=True,
    )


def test_cubic_cpp_export_embeds_kernel(tmp_path):
    grids = grids_for(2)
    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(),
        core.CompileOptions(),
        core.OperationContext(store=tmp_path / "cache"),
    )
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                definition(grids, values_for(grids)),
                settings=compiler_settings,
                context=compiler_context,
            ),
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
    source = "\n".join(
        path.read_text()
        for path in sorted((project.output_dir / "generated" / "units").glob("*.c"))
    )
    assert "fr_coef" not in source
    assert "fly_ruler_cubic_" not in source
    build = tmp_path / "cpp_build"
    subprocess.run(
        ["cmake", "-S", str(project.output_dir), "-B", str(build)],
        capture_output=True,
        text=True,
        check=True,
    )
    subprocess.run(
        ["cmake", "--build", str(build)], capture_output=True, text=True, check=True
    )
    subprocess.run(
        [
            str(build / project.description.smoke_target),
            str(project.artifact.file(core.artifacts.ArtifactFile.NATIVE_RESOURCES)),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
