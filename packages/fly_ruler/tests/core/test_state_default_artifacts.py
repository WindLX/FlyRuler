from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import fly_ruler_core as core
import numpy as np
import pytest
from fly_ruler_core import api as fr
from fly_ruler_core import runtime, targets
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


@pytest.mark.parametrize("policy", ["reuse", "refresh", "readonly", "temporary"])
def test_state_defaults_survive_cache_policies(tmp_path: Path, policy: str) -> None:
    cache = tmp_path / "cache"
    warm = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                DefaultSystem.build("Root"), context=core.OperationContext(store=cache)
            ),
            context=core.OperationContext(store=cache),
        )
    )
    np.testing.assert_allclose(warm.to_numpy(warm.x.build()).reshape(-1), [1.5, -2.0])
    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(),
        core.CompileOptions(),
        core.OperationContext(
            store=None if policy == "temporary" else cache,
            cache="reuse" if policy == "temporary" else policy,
        ),
    )
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                DefaultSystem.build("Root"),
                settings=compiler_settings,
                context=compiler_context,
            ),
            options=compiler_options,
            context=compiler_context,
        )
    )
    np.testing.assert_allclose(model.to_numpy(model.x.build()).reshape(-1), [1.5, -2.0])
    np.testing.assert_allclose(model.to_numpy(model.xd.build()).reshape(-1), [3.0])
    assert model.x.info("Root.plant::state").has_default
    assert model.xd.info("Root.plant::memory").has_default
    bundle = core.artifacts.save(model.target_program, output_dir=tmp_path / "bundle")
    restored = runtime.bind(bundle)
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
    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(),
        core.CompileOptions(),
        core.OperationContext(),
    )
    ir = System.build("Root")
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
    np.testing.assert_allclose(
        model.to_numpy(model.x.build()).reshape(-1), continuous_default
    )
    np.testing.assert_allclose(
        model.to_numpy(model.xd.build()).reshape(-1), discrete_default
    )
    artifact = core.artifacts.save(model.target_program, output_dir=tmp_path / "saved")
    assert core.artifacts.open(artifact).file(ArtifactFile.ASSETS).is_file()
    relocated = tmp_path / "moved"
    artifact.rename(relocated)
    if cache.exists():
        shutil.rmtree(cache)
    code = """
from fly_ruler_core import runtime
from fly_ruler_core import targets

import json
import sys
import fly_ruler_core as core
from fly_ruler_core import api as fr

target = {"numpy": targets.numpy, "casadi": targets.casadi, "jax": targets.jax}[
    sys.argv[2]
]
model = runtime.bind(sys.argv[1])
print(
    json.dumps(
        {
            "x": model.to_numpy(model.x.build()).reshape(-1).tolist(),
            "xd": model.to_numpy(model.xd.build()).reshape(-1).tolist(),
            "has_default": model.x.info("Root.plant::state").has_default,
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
    restored = json.loads(completed.stdout)
    np.testing.assert_allclose(restored["x"], continuous_default)
    np.testing.assert_allclose(restored["xd"], discrete_default)
    assert restored["has_default"]
    assert not cache.exists()
