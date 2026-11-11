from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import fly_ruler_core as core
import numpy as np
import pytest
from fly_ruler_core import api as fr
from fly_ruler_core import runtime, targets
from fly_ruler_core.artifacts import ArtifactFile
from fly_ruler_core.artifacts.publication import staged_output


@fr.block
def BundlePlant():
    x = fr.state("x", 1)
    memory = fr.dstate("memory", 1)
    u = fr.input("u", 1)
    gain = fr.param("gain", 1, default=[2.0])
    table = fr.resource.interpolator(
        name="table",
        grid_points=[np.linspace(0.0, 1.0, 2049)],
        values=np.linspace(1.0, 3.0, 2049),
    )
    fr.dynamics({x: gain * u - x})
    fr.next_step({memory: x})
    fr.output("y", memory + table(u))


@fr.system
def BundleSystem():
    u = fr.input("u", 1)
    plant = BundlePlant("plant")
    u >> plant.u
    fr.export(y=plant.y)


@pytest.mark.parametrize("backend", ["numpy", "casadi", "jax"])
def test_bundle_relocation_fresh_process(tmp_path: Path, backend: str) -> None:
    if backend == "jax":
        pytest.importorskip("jax")
    cache = tmp_path / "cache"
    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(dt=0.04, integrator="rk4"),
        core.CompileOptions(),
        core.OperationContext(store=cache),
    )
    ir = BundleSystem.build("BundleSystem")
    if backend == "numpy":
        model = runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(
                    ir, settings=compiler_settings, context=compiler_context
                ),
                target=targets.numpy,
                options=compiler_options,
                context=compiler_context,
            )
        )
    elif backend == "casadi":
        model = runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(
                    ir, settings=compiler_settings, context=compiler_context
                ),
                target=targets.casadi,
                options=compiler_options,
                context=compiler_context,
            )
        )
    else:
        model = runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(
                    ir, settings=compiler_settings, context=compiler_context
                ),
                target=targets.jax,
                options=compiler_options,
                context=compiler_context,
            )
        )
    artifact = core.artifacts.save(model.target_program, output_dir=tmp_path / "saved")
    assert core.artifacts.open(artifact).file(ArtifactFile.ASSETS).is_file()
    relocated = tmp_path / "relocated"
    artifact.rename(relocated)
    shutil.rmtree(cache)
    code = """from fly_ruler_core import runtime, targets

import json
import sys
from unittest.mock import patch
import fly_ruler_core as core
from fly_ruler_core import api as fr

target = {"numpy": targets.numpy, "casadi": targets.casadi, "jax": targets.jax}[
    sys.argv[2]
]
from fly_ruler_core.model.payloads import PAYLOADS

with patch.object(PAYLOADS, "load", wraps=PAYLOADS.load) as load_assets:
    if sys.argv[2] == "casadi":
        with patch(
            "fly_ruler_core.runtime.python.bind_source",
            side_effect=AssertionError("CasADi must not execute generated source"),
        ):
            model = runtime.bind(sys.argv[1])
    else:
        model = runtime.bind(sys.argv[1])
x = model.x.build({"Root.plant::x": [1.0]})
xd = model.xd.build({"Root.plant::memory": [0.5]})
u = model.u.build({"Root::u": [0.25]})
result = model.discrete_fn(0.0, x, xd, u, model.p.default())
print(
    json.dumps(
        {
            "x": model.to_numpy(result.x_next).reshape(-1).tolist(),
            "xd": model.to_numpy(result.xd_next).reshape(-1).tolist(),
            "y": model.to_numpy(result.y).reshape(-1).tolist(),
            "dt": model.dt,
        }
    )
)
"""
    completed = subprocess.run(
        [sys.executable, "-c", code, str(relocated), backend],
        cwd=tmp_path,
        check=True,
        capture_output=True,
        text=True,
    )
    result = json.loads(completed.stdout)
    np.testing.assert_allclose(result["x"], [0.5 + 0.5 * np.exp(-0.04)], rtol=1e-7)
    np.testing.assert_allclose(result["xd"], result["x"])
    np.testing.assert_allclose(result["y"], [2.0])
    assert result["dt"] == 0.04
    assert not cache.exists()


@pytest.mark.parametrize("batch_size", [None, 1, 4])
def test_native_bundle_has_no_casadi_restore_dependency(
    tmp_path: Path, batch_size: int | None
) -> None:
    cache = tmp_path / "cache"
    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(dt=0.04),
        core.CompileOptions(),
        core.OperationContext(),
    )
    target = (
        targets.NativeTarget()
        if batch_size is None
        else targets.NativeBatchTarget(batch_size=batch_size)
    )
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                BundleSystem.build("BundleSystem"),
                settings=compiler_settings,
                context=compiler_context,
            ),
            target=target,
            options=compiler_options,
            context=compiler_context,
        )
    )
    artifact = core.artifacts.save(model.target_program, output_dir=tmp_path / "saved")
    relocated = tmp_path / "relocated"
    artifact.rename(relocated)
    with patch(
        "fly_ruler_core.artifacts.casadi.read_graph",
        side_effect=AssertionError("native bundles must not restore CasADi"),
    ):
        restored = runtime.bind(relocated)
    assert restored.settings == model.settings
    p = restored.p.default()
    expected_shape = (1,) if batch_size is None else (batch_size, 1)
    assert p.shape == expected_shape
    np.testing.assert_allclose(p, 2.0)
    result = restored.discrete_fn(
        np.array(0.0),
        restored.x.build(),
        restored.xd.build(),
        restored.u.build(),
        p,
    )
    assert result.x_next.shape == expected_shape
    assert (
        restored.constrain_fn(
            0.0, restored.x.build(), restored.xd.build(), restored.u.build(), p
        ).shape
        == expected_shape
    )
    assert not cache.exists()
    with pytest.raises(TypeError):
        runtime.bind(relocated, target=targets.NativeTarget())


def test_save_directory_protection_integrity_and_target(tmp_path: Path) -> None:
    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(),
        core.CompileOptions(),
        core.OperationContext(),
    )
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                BundleSystem.build("BundleSystem"),
                settings=compiler_settings,
                context=compiler_context,
            ),
            target=targets.numpy,
            options=compiler_options,
            context=compiler_context,
        )
    )
    destination = tmp_path / "saved"
    core.artifacts.save(model.target_program, output_dir=destination)
    marker = destination / "user-file"
    marker.write_text("keep")
    with pytest.raises(FileExistsError):
        core.artifacts.save(model.target_program, output_dir=destination)
    assert marker.read_text() == "keep"
    with (
        pytest.raises(RuntimeError, match="generation failed"),
        staged_output(destination, overwrite=True) as stage,
    ):
        (stage / "incomplete").write_text("partial")
        raise RuntimeError("generation failed")
    assert marker.read_text() == "keep"
    artifact = core.artifacts.save(
        model.target_program, output_dir=destination, overwrite=True
    )
    assert not marker.exists()
    with pytest.raises(TypeError):
        runtime.bind(destination, target=targets.casadi)
    source = core.artifacts.open(artifact).file(ArtifactFile.BACKEND_SOURCE)
    source.write_text("raise AssertionError('must not execute')")
    with pytest.raises(ValueError, match="checksum|digest|integrity"):
        runtime.bind(destination)
