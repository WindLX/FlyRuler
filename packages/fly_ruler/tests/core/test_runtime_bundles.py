from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import fly_ruler_core as fr
import numpy as np
import pytest
from fly_ruler_core.artifacts import ArtifactFile
from fly_ruler_core.artifacts.io import staged_output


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
    compiler = fr.Compiler(
        fr.CompilerSpec(artifact_dir=cache, dt=0.04, integrator="rk4")
    )
    ir = BundleSystem.build("BundleSystem")
    if backend == "numpy":
        model = compiler.compile(ir, target=fr.targets.numpy)
    elif backend == "casadi":
        model = compiler.compile(ir, target=fr.targets.casadi)
    else:
        model = compiler.compile(ir, target=fr.targets.jax)
    artifact = compiler.save(model, output_dir=tmp_path / "saved")
    assert not artifact.dependencies
    assert artifact.file(ArtifactFile.ASSETS).is_file()
    if backend == "casadi":
        assert ArtifactFile.BACKEND_SOURCE not in artifact.files
    relocated = tmp_path / "relocated"
    artifact.path.rename(relocated)
    shutil.rmtree(cache)
    code = """
import json
import sys
from unittest.mock import patch
import fly_ruler_core as fr
target = {'numpy': fr.targets.numpy, 'casadi': fr.targets.casadi,
          'jax': fr.targets.jax}[sys.argv[2]]
from fly_ruler_core.payloads import PAYLOADS
with patch.object(PAYLOADS, 'load', wraps=PAYLOADS.load) as load_assets:
    if sys.argv[2] == 'casadi':
        with patch(
            'fly_ruler_core.codegen.python.generator._PythonModuleGenerator.restore',
            side_effect=AssertionError('CasADi must not execute generated source'),
        ):
            model = fr.Compiler.load(sys.argv[1], target=target)
    else:
        model = fr.Compiler.load(sys.argv[1], target=target)
    assert load_assets.call_count == 1
x = model.x.build({'Root.plant::x': [1.]})
xd = model.xd.build({'Root.plant::memory': [0.5]})
u = model.u.build({'Root::u': [0.25]})
result = model.discrete_fn(0., x, xd, u, model.p.default())
print(json.dumps({'x': model.to_numpy(result.x_next).reshape(-1).tolist(),
                  'xd': model.to_numpy(result.xd_next).reshape(-1).tolist(),
                  'y': model.to_numpy(result.y).reshape(-1).tolist(),
                  'dt': model.dt}))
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
    compiler = fr.Compiler(
        fr.CompilerSpec(artifact_dir=cache, cache_policy="off", dt=0.04)
    )
    target = (
        fr.targets.NativeTarget()
        if batch_size is None
        else fr.targets.NativeBatchTarget(batch_size=batch_size)
    )
    model = compiler.compile(BundleSystem.build("BundleSystem"), target=target)
    artifact = compiler.save(model, output_dir=tmp_path / "saved")
    assert set(artifact.files) == {
        ArtifactFile.SYSTEM_IR,
        ArtifactFile.COMPILED_PLAN,
        ArtifactFile.LAYOUT,
        ArtifactFile.ASSETS,
        ArtifactFile.NATIVE_MODULE,
        ArtifactFile.NATIVE_RESOURCES,
        ArtifactFile.NATIVE_RESOURCE_DESCRIPTION,
    }
    relocated = tmp_path / "relocated"
    artifact.path.rename(relocated)
    with patch(
        "fly_ruler_core.codegen.casadi.persistence.restore_casadi_function_set",
        side_effect=AssertionError("native bundles must not restore CasADi"),
    ):
        restored = fr.Compiler.load(relocated, target=target)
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
    with pytest.raises(ValueError, match="ABI|batch size"):
        fr.Compiler.load(
            relocated,
            target=fr.targets.NativeBatchTarget(batch_size=2),
        )


def test_save_directory_protection_integrity_and_target(tmp_path: Path) -> None:
    compiler = fr.Compiler(fr.CompilerSpec(cache_policy="off"))
    model = compiler.compile(
        BundleSystem.build("BundleSystem"), target=fr.targets.numpy
    )
    destination = tmp_path / "saved"
    compiler.save(model, output_dir=destination)
    marker = destination / "user-file"
    marker.write_text("keep")
    with pytest.raises(FileExistsError):
        compiler.save(model, output_dir=destination)
    assert marker.read_text() == "keep"
    with (
        pytest.raises(RuntimeError, match="generation failed"),
        staged_output(destination, overwrite=True) as stage,
    ):
        (stage / "incomplete").write_text("partial")
        raise RuntimeError("generation failed")
    assert marker.read_text() == "keep"
    artifact = compiler.save(model, output_dir=destination, overwrite=True)
    assert not marker.exists()
    with pytest.raises(ValueError, match="does not match"):
        fr.Compiler.load(destination, target=fr.targets.casadi)
    source = artifact.file(ArtifactFile.BACKEND_SOURCE)
    source.write_text("raise AssertionError('must not execute')")
    with pytest.raises(ValueError, match="checksum|digest|integrity"):
        fr.Compiler.inspect(destination)


def test_native_scalar_cache_can_load_directly(tmp_path: Path) -> None:
    compiler = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path))
    model = compiler.compile(
        BundleSystem.build("BundleSystem"), target=fr.targets.NativeTarget()
    )
    assert model.artifact is not None
    restored = fr.Compiler.load(model.artifact.path, target=fr.targets.NativeTarget())
    assert restored.p.default().shape == (1,)
