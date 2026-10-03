from __future__ import annotations

import json
import os
import subprocess
import sys
from importlib.util import find_spec
from pathlib import Path

import pytest


@pytest.mark.parametrize("x64", [False, True])
def test_jax_precision_is_selected_by_user_in_fresh_process(
    tmp_path: Path, x64: bool
) -> None:
    if find_spec("jax") is None:
        pytest.skip("JAX extra is not installed")
    script = """
import json
import os
import sys
import warnings
from pathlib import Path

import fly_ruler_core as fr

warnings.filterwarnings("error", message="Explicitly requested dtype.*")
x64 = sys.argv[1] == "true"
if x64:
    fr.configure_jax_runtime(fr.JaxRuntimePolicy(enable_x64=True))
else:
    assert "JAX_ENABLE_X64" not in os.environ

import jax
import numpy as np

@fr.block
def Plant():
    x = fr.state("x", 1, default=[1.25])
    xd = fr.dstate("memory", 1, default=[-0.5])
    gain = fr.param("gain", 1, default=[0.3])
    fr.dynamics({x: -gain * x + 0.17})
    fr.next_step({xd: x})
    fr.output("y", x + xd + 0.23)

@fr.system
def System():
    plant = Plant("plant")
    fr.export(y=plant.y)

root = Path(sys.argv[2])
compiler = fr.Compiler(fr.CompilerSpec(dt=0.1, artifact_dir=root / "cache"))
ir = System.build("Root")
model = compiler.compile(ir, target=fr.targets.jax)
cached = compiler.compile(ir, target=fr.targets.jax)
bundle = compiler.save(model, output_dir=root / "bundle")
moved = root / "moved-bundle"
bundle.path.rename(moved)
restored = fr.Compiler.load(moved, target=fr.targets.jax)
expected_dtype = "float64" if x64 else "float32"
atol = 1e-12 if x64 else 2e-6
for candidate in [model, cached, restored]:
    x, xd = candidate.x.build(), candidate.xd.build()
    u, p = candidate.u.build(), candidate.p.default()
    assert all(str(a.dtype) == expected_dtype for a in (x, xd, u, p))
    expected_x, expected_xd = 1.25, -0.5
    for step in range(10):
        continuous = candidate.continuous_fn(step * 0.1, x, xd, u, p)
        result = candidate.discrete_fn(step * 0.1, x, xd, u, p)
        assert all(str(a.dtype) == expected_dtype for a in continuous)
        assert all(str(a.dtype) == expected_dtype for a in result)
        np.testing.assert_allclose(np.asarray(continuous.xdot).reshape(-1),
                                   [-0.3 * expected_x + 0.17], atol=atol, rtol=0)
        next_x = expected_x + 0.1 * (-0.3 * expected_x + 0.17)
        np.testing.assert_allclose(np.asarray(continuous.y).reshape(-1),
                                   [expected_x + expected_xd + 0.23], atol=atol, rtol=0)
        np.testing.assert_allclose(np.asarray(result.y).reshape(-1),
                                   [next_x + expected_xd + 0.23], atol=atol, rtol=0)
        expected_xd = next_x
        expected_x = next_x
        x, xd = result.x_next, result.xd_next
        np.testing.assert_allclose(np.asarray(x).reshape(-1),
                                   [expected_x], atol=atol, rtol=0)
    host = candidate.to_numpy(x)
    assert host.dtype == np.float64
assert bool(jax.config.x64_enabled) is x64
assert os.environ.get("JAX_ENABLE_X64") == ("true" if x64 else None)
print(json.dumps({"dtype": expected_dtype, "steps": 10, "cache_and_bundle": True}))
"""
    environment = os.environ.copy()
    environment.pop("JAX_ENABLE_X64", None)
    environment["JAX_PLATFORMS"] = "cpu"
    result = subprocess.run(
        [sys.executable, "-c", script, str(x64).lower(), str(tmp_path)],
        env=environment,
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == {
        "dtype": "float64" if x64 else "float32",
        "steps": 10,
        "cache_and_bundle": True,
    }
