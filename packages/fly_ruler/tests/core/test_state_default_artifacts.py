from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import fly_ruler_core as fr
import numpy as np
import pytest
from fly_ruler_core.artifacts import ArtifactFile


@fr.block
def DefaultPlant():
    state = fr.state("state", (2,), default=[1.5, -2.0])
    memory = fr.dstate("memory", (1,), default=[3.0])
    fr.dynamics({state: -state})
    fr.next_step({memory: memory})
    fr.output("value", state[0] + memory[0])


@fr.system
def DefaultSystem():
    plant = DefaultPlant("plant")
    fr.export(value=plant.value)


@pytest.mark.parametrize("policy", ["reuse", "rebuild", "readonly", "off"])
def test_state_defaults_survive_cache_policies(tmp_path: Path, policy: str) -> None:
    cache = tmp_path / "cache"
    warm = fr.Compiler(fr.CompilerSpec(artifact_dir=cache)).compile(
        DefaultSystem.build("Root")
    )
    np.testing.assert_allclose(warm.to_numpy(warm.x.build()).reshape(-1), [1.5, -2.0])
    compiler = fr.Compiler(fr.CompilerSpec(artifact_dir=cache, cache_policy=policy))
    model = compiler.compile(DefaultSystem.build("Root"))
    np.testing.assert_allclose(model.to_numpy(model.x.build()).reshape(-1), [1.5, -2.0])
    np.testing.assert_allclose(model.to_numpy(model.xd.build()).reshape(-1), [3.0])
    assert model.x.info("Root.plant::state").has_default
    assert model.xd.info("Root.plant::memory").has_default
    bundle = compiler.save(model, output_dir=tmp_path / "bundle")
    restored = fr.Compiler.load(bundle.path, target=fr.targets.casadi)
    np.testing.assert_allclose(
        restored.to_numpy(restored.x.build()).reshape(-1), [1.5, -2.0]
    )
    np.testing.assert_allclose(
        restored.to_numpy(restored.xd.build()).reshape(-1), [3.0]
    )


@pytest.mark.parametrize("backend", ["numpy", "casadi", "jax"])
def test_external_state_defaults_relocate_without_cache(
    tmp_path: Path, backend: str
) -> None:
    if backend == "jax":
        pytest.importorskip("jax")
    size = 2049
    continuous_default = np.arange(size, dtype=np.float64) + 0.25
    discrete_default = -np.arange(size, dtype=np.float64) - 0.5

    @fr.block
    def LargeDefaults():
        state = fr.state("state", (size,), default=continuous_default)
        memory = fr.dstate("memory", (size,), default=discrete_default)
        fr.dynamics({state: state * 0.0})
        fr.next_step({memory: memory})
        fr.output("value", state[0] + memory[0])

    @fr.system
    def System():
        plant = LargeDefaults("plant")
        fr.export(value=plant.value)

    cache = tmp_path / "cache"
    compiler = fr.Compiler(fr.CompilerSpec(artifact_dir=cache, cache_policy="off"))
    ir = System.build("Root")
    if backend == "numpy":
        model = compiler.compile(ir, target=fr.targets.numpy)
    elif backend == "casadi":
        model = compiler.compile(ir, target=fr.targets.casadi)
    else:
        model = compiler.compile(ir, target=fr.targets.jax)
    np.testing.assert_allclose(
        model.to_numpy(model.x.build()).reshape(-1), continuous_default
    )
    np.testing.assert_allclose(
        model.to_numpy(model.xd.build()).reshape(-1), discrete_default
    )
    artifact = compiler.save(model, output_dir=tmp_path / "saved")
    assert artifact.file(ArtifactFile.ASSETS).is_file()
    relocated = tmp_path / "moved"
    artifact.path.rename(relocated)
    if cache.exists():
        shutil.rmtree(cache)
    code = """
import json
import sys
import fly_ruler_core as fr
target = {'numpy': fr.targets.numpy, 'casadi': fr.targets.casadi,
          'jax': fr.targets.jax}[sys.argv[2]]
model = fr.Compiler.load(sys.argv[1], target=target)
print(json.dumps({'x': model.to_numpy(model.x.build()).reshape(-1).tolist(),
                  'xd': model.to_numpy(model.xd.build()).reshape(-1).tolist(),
                  'has_default': model.x.info('Root.plant::state').has_default}))
"""
    completed = subprocess.run(
        [sys.executable, "-c", code, str(relocated), backend],
        cwd=tmp_path,
        check=True,
        capture_output=True,
        text=True,
    )
    restored = json.loads(completed.stdout)
    np.testing.assert_allclose(restored["x"], continuous_default)
    np.testing.assert_allclose(restored["xd"], discrete_default)
    assert restored["has_default"]
    assert not cache.exists()
