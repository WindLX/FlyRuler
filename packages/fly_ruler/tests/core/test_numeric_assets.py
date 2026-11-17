"""统一数值 intake、可变默认值与同源 native 资源回归。"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import fly_ruler_core as core
import numpy as np
import pytest
from fly_ruler_core import api as fr
from fly_ruler_core import api as payloads
from fly_ruler_core import artifacts, runtime, targets
from fly_ruler_core._core import expr
from fly_ruler_core.artifacts._assets import _read_assets, _write_assets
from fly_ruler_core.codegen.assets import _AssetManifest
from fly_ruler_core.codegen.options import CompileOptions
from fly_ruler_core.model.assets import _PAYLOADS


def test_policy_threshold_identity_snapshot_and_context_isolation(tmp_path):
    values = np.arange(4.0)

    @fr.block
    def Block():
        p = fr.param("p", default=values)
        fr.output("y", p)

    @fr.system
    def System():
        block = Block("block")
        fr.export(y=block.y)

    inline = System.build("Root")
    with fr.build_options(fr.BuildOptions(externalize_threshold=3)):
        external = System.build("Root")
        with fr.build_options(fr.BuildOptions(externalize_threshold=4)):
            assert not System.build("Root").assets
    assert not inline.assets
    assert external.assets
    inline_ref = next(iter(_PAYLOADS.references(inline.ir._artifact_schema()).values()))
    external_ref = next(
        iter(_PAYLOADS.references(external.ir._artifact_schema()).values())
    )
    assert inline_ref["asset_key"] == external_ref["asset_key"]
    values[:] = -1
    np.testing.assert_array_equal(_PAYLOADS.resolve(inline_ref), np.arange(4.0))
    np.testing.assert_array_equal(
        _PAYLOADS.resolve(external_ref, assets=external.assets), np.arange(4.0)
    )
    archive = tmp_path / "assets.npz"
    _write_assets(archive, external.assets)
    restored = _read_assets(archive)
    assert not _PAYLOADS.resolve(external_ref, assets=restored).flags.writeable
    np.testing.assert_array_equal(
        _PAYLOADS.resolve(external_ref, assets=restored), np.arange(4.0)
    )

    def selected(limit):
        with fr.build_options(fr.BuildOptions(externalize_threshold=limit)):
            return bool(System.build("Thread").assets)

    with ThreadPoolExecutor(2) as pool:
        assert list(pool.map(selected, [3, 4])) == [True, False]
    assert not System.build("Root").assets


@pytest.mark.parametrize("limit", [-1, 1.5, True])
def test_policy_rejects_invalid_threshold(limit):
    with pytest.raises(ValueError, match="non-negative integer"):
        payloads.BuildOptions(externalize_threshold=limit)


@pytest.mark.parametrize("declaration", ["param", "state", "dstate"])
@pytest.mark.parametrize(
    "bad", [[[1.0], [2.0, 3.0]], ["bad", "value"], np.ones((1, 1, 1)), [1.0, 2.0, 3.0]]
)
def test_defaults_share_numeric_shape_validation(declaration, bad):
    @fr.block
    def B():
        if declaration == "param":
            fr.param("a", (2,), default=bad)
        elif declaration == "state":
            fr.state("a", (2,), default=bad)
        else:
            fr.dstate("a", (2,), default=bad)

    @fr.system
    def S():
        B("b")
        fr.export()

    with pytest.raises((ValueError, TypeError)):
        S.build("Root")


def make_system():
    # Prebuilt constants retain their ordinary use inside a later build.
    prebuilt = fr.math.vector(np.arange(6.0) + 0.125)

    @fr.block
    def B():
        q = fr.input("q", 1)
        p = fr.param("p", default=[[1.0], [2.0]])
        x = fr.state("x", (2, 1), default=[[3.0], [4.0]])
        d = fr.dstate("d", (2, 1), default=np.array([[5.0], [6.0]]))
        dense = fr.math.matrix(np.arange(6.0).reshape(2, 3) / 3)
        compact = fr.math.matrix(np.eye(2), sparse=True)
        table = fr.resource.interpolator("table", [[0.0, 1.0]], [[1.0], [2.0]])
        literal_matrix = expr("matrix", [[2.0, 3.0], [4.0, 5.0]])
        implicit = q + np.arange(5.0)
        fr.output(
            "y",
            fr.math.sum(prebuilt) * q * q
            + fr.math.sum(implicit)
            + fr.math.sum(dense)
            + fr.math.sum(compact @ p)
            + fr.math.sum(literal_matrix @ x)
            + fr.math.sum(d)
            + table(q),
        )
        fr.output("literal", [8.0, 9.0])
        fr.dynamics({x: x * 0.0})
        fr.next_step({d: d})

    @fr.system
    def S():
        q = fr.input("q", 1)
        b = B("b")
        q >> b.q
        fr.export(y=b.y, literal=b.literal)

    return S


def evaluate(model, q=0.25):
    return model.to_numpy(
        model.continuous_fn(
            0.0, model.x.build(), model.xd.build(), np.array([q]), model.p.build()
        ).y
    ).reshape(-1)


@pytest.mark.parametrize("backend", ["numpy", "casadi", "jax"])
def test_all_numeric_paths_defaults_and_relocated_archive(backend, tmp_path):
    if backend in ("jax",):
        pytest.importorskip(backend)
    target = {"numpy": targets.numpy, "casadi": targets.casadi, "jax": targets.jax}[
        backend
    ]
    with payloads.build_options(payloads.BuildOptions(externalize_threshold=2)):
        system = make_system()
        source = system.build("Root")
    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(),
        core.CompileOptions(),
        core.OperationContext(store=tmp_path / "cache"),
    )
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                source, settings=compiler_settings, context=compiler_context
            ),
            target=target,
            options=compiler_options,
            context=compiler_context,
        )
    )
    np.testing.assert_allclose(evaluate(model), [8.0, 9.0, 82.484375], rtol=1e-6)
    assert model.p.info("Root.b::p").dim == (2, 1)
    manifest = _AssetManifest.from_plan(model.program.plan)
    assert len(manifest.literals) >= 4
    assert any(ref["kind"] == "state" for ref in manifest.references.values())
    saved = core.artifacts.save(model.target_program, output_dir=tmp_path / "saved")
    moved = tmp_path / "moved"
    shutil.move(saved, moved)
    shutil.rmtree(tmp_path / "cache")
    restored = runtime.bind(moved)
    np.testing.assert_allclose(evaluate(restored), evaluate(model), rtol=1e-6)
    output = restored.continuous_fn(
        0.0,
        restored.x.build(),
        restored.xd.build(),
        np.array([0.25]),
        restored.p.build({"Root.b::p": [[10.0], [20.0]]}),
    ).y
    np.testing.assert_allclose(
        restored.to_numpy(output).reshape(-1)[-1], evaluate(model)[-1] + 27.0, rtol=1e-6
    )


@pytest.mark.parametrize("mode", ["external_npz", "embedded"])
def test_native_literal_manifest_ad_and_fresh_process(mode, tmp_path):
    with payloads.build_options(payloads.BuildOptions(externalize_threshold=2)):
        system = make_system()
        source = system.build("Root")
    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(),
        core.CompileOptions(),
        core.OperationContext(store=tmp_path / "cache"),
    )
    reference = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                source, settings=compiler_settings, context=compiler_context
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
    np.testing.assert_allclose(evaluate(native), evaluate(reference))
    # Verify the native symbolic graph, including first and second query derivatives.
    import casadi as ca
    from fly_ruler_core.codegen.casadi.native_lowering import _lower_native_program
    from fly_ruler_core.codegen.python.analysis import _analyze_plan

    functions, layout = _lower_native_program(
        reference.program.plan,
        reference.layout,
        reference.settings,
        reference.function_set.graph,
        options=CompileOptions(
            prune_unused=reference.target_program.description.prune_unused
        ),
        analysis=_analyze_plan(
            reference.program.plan, "casadi", assets=reference.program.assets
        ),
    )
    assert layout is not None
    assert all(entry.source_assets for entry in layout.entries)
    defaults = _PAYLOADS.references(
        (
            reference.program.plan.param_defaults,
            reference.program.plan.state_defaults,
            reference.program.plan.discrete_state_defaults,
        )
    )
    assert set(defaults).isdisjoint(
        key for entry in layout.entries for key in entry.source_assets
    )
    assert any(entry.path.startswith("literal::") for entry in layout.entries)
    # Native values are exercised above; graph AD must retain q dependence.
    function = functions.continuous
    q = ca.MX.sym("q", 1)
    result = function(
        0.0,
        reference.x.build(),
        reference.xd.build(),
        q,
        reference.p.build(),
        layout.symbol,
    )
    value = result[2]
    derivative = ca.Function(
        "literal_ad",
        [q, layout.symbol],
        [ca.jacobian(value, q), ca.jacobian(ca.jacobian(value, q), q)],
    )
    first, second = derivative(0.25, layout.array())
    np.testing.assert_allclose(np.asarray(first).reshape(-1), [0, 0, 13.875])
    np.testing.assert_allclose(np.asarray(second).reshape(-1), [0, 0, 31.5])
    saved = core.artifacts.save(native.target_program, output_dir=tmp_path / "saved")
    moved = tmp_path / "moved"
    shutil.move(saved, moved)
    shutil.rmtree(tmp_path / "cache")
    script = """
from fly_ruler_core import runtime
import sys, numpy as np
from fly_ruler_core import artifacts, targets
from unittest.mock import patch
from numpy.lib.npyio import NpzFile

original = NpzFile.__getitem__


def guarded(self, key):
    if key.startswith("literal__") or key == "values":
        raise AssertionError("Python extracted fixed resource: " + key)
    return original(self, key)


target = targets.NativeTarget(resource_mode=sys.argv[2])
with patch.object(NpzFile, "__getitem__", guarded):
    m = runtime.bind(sys.argv[1])
    y = m.continuous_fn(0.0, m.x.build(), m.xd.build(), np.array([0.25]), m.p.build()).y
    np.testing.assert_allclose(y, [8.0, 9.0, 82.484375])
"""
    subprocess.run(
        [sys.executable, "-c", script, str(moved), mode], check=True, cwd=tmp_path
    )


def test_large_literal_value_and_derivative_c_have_no_payload_initializers(tmp_path):
    import zipfile

    import casadi as ca
    from fly_ruler_core.codegen.casadi.native_lowering import _lower_native_program
    from fly_ruler_core.codegen.casadi.units import _emit_c_units
    from fly_ruler_core.codegen.python.analysis import _analyze_plan

    values = np.sin(np.arange(4096) * 0.37)
    constant = fr.math.vector(values)

    @fr.block
    def B():
        q = fr.input("q", 1)
        fr.output("y", fr.math.sum(constant * q * q))
        unused = q + np.arange(2048)
        fr.output("unused", unused)

    @fr.system
    def S():
        q = fr.input("q", 1)
        b = B("b")
        q >> b.q
        fr.export(y=b.y)

    reference = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(S.build("Root")),
            target=targets.casadi,
        )
    )
    functions, layout = _lower_native_program(
        reference.program.plan,
        reference.layout,
        reference.settings,
        reference.function_set.graph,
        options=CompileOptions(
            prune_unused=reference.target_program.description.prune_unused
        ),
        analysis=_analyze_plan(
            reference.program.plan, "casadi", assets=reference.program.assets
        ),
    )
    assert layout is not None
    assert (
        len(layout.entries) == 1
    )  # Unused output literals must not leak into deployment.
    q = ca.MX.sym("q", 1)
    y = functions.continuous(0.0, [], [], q, [], layout.symbol)[2]
    jet = ca.Function(
        "literal_jet",
        [q, layout.symbol],
        [y, ca.jacobian(y, q), ca.jacobian(ca.jacobian(y, q), q)],
    )
    np.testing.assert_allclose(
        np.array(jet(0.7, layout.array())).reshape(-1),
        np.sum(values) * np.array([0.49, 1.4, 2.0]),
    )
    emitted = _emit_c_units(
        [functions.continuous, functions.discrete, jet],
        tmp_path,
        resource_abi_version=1,
        symbol_prefix="probe_",
    )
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
                assert all(
                    int(n) <= 1 for n in re.findall(r"casadi_zeros\[(\d+)\]", text)
                ), name

    from .codegen.compiler_support import compile_c

    compiled = compile_c(
        tmp_path, [tmp_path / name for name in emitted.sources], name="literal_jet"
    )
    actual = ca.external("probe_literal_jet", str(compiled.library))(
        0.7, layout.array()
    )
    np.testing.assert_allclose(
        np.array(actual).reshape(-1), np.sum(values) * np.array([0.49, 1.4, 2.0])
    )


@pytest.mark.parametrize("mode", ["external_npz", "embedded"])
def test_literal_resources_batch_workspaces(mode, tmp_path):
    with payloads.build_options(payloads.BuildOptions(externalize_threshold=2)):
        source = make_system().build("Root")
    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(),
        core.CompileOptions(),
        core.OperationContext(store=tmp_path),
    )
    reference = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                source, settings=compiler_settings, context=compiler_context
            ),
            target=targets.casadi,
            options=compiler_options,
            context=compiler_context,
        )
    )
    batch = runtime.bind(
        core.compiler.compile(
            reference.program,
            target=targets.NativeBatchTarget(3, num_threads=2, resource_mode=mode),
            context=compiler_context,
            options=CompileOptions(
                prune_unused=reference.target_program.description.prune_unused
            ),
        )
    )
    q = np.array([[0.25], [0.5], [-0.25]])
    p = np.array([[1.0, 2.0], [10.0, 20.0], [0.0, 0.0]])
    x = np.tile(reference.to_numpy(reference.x.build()).reshape(-1), (3, 1))
    d = np.tile(reference.to_numpy(reference.xd.build()).reshape(-1), (3, 1))
    x[1] *= 1.5
    d[2] += 1.0
    expected = np.stack(
        [
            reference.to_numpy(
                reference.continuous_fn(0.0, x[i], d[i], q[i], p[i]).y
            ).reshape(-1)
            for i in range(3)
        ]
    )

    def run(_):
        np.testing.assert_allclose(batch.continuous_fn(0.0, x, d, q, p).y, expected)

    with ThreadPoolExecutor(2) as pool:
        list(pool.map(run, range(6)))


@pytest.mark.parametrize("mode", ["external_npz", "embedded"])
def test_empty_literal_keeps_resource_free_native_contract(mode, tmp_path):
    @fr.block
    def B():
        fr.output("y", fr.math.vector([]))

    @fr.system
    def S():
        b = B("b")
        fr.export(y=b.y)

    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                S.build("Root"), context=core.OperationContext(store=tmp_path)
            ),
            target=targets.NativeTarget(resource_mode=mode),
            context=core.OperationContext(store=tmp_path),
        )
    )
    assert model.continuous_fn(0.0, [], [], [], []).y.size == 0
    assert model.artifact is not None
    assert artifacts.ArtifactFile.NATIVE_RESOURCES not in model.artifact.files
    assert artifacts.ArtifactFile.NATIVE_RESOURCE_BUILD not in model.artifact.files
