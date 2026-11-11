from __future__ import annotations

import json
import subprocess
import sys
from importlib.util import find_spec

import pytest
from fly_ruler_core.runtime import jax_config as jax_runtime


def test_configure_jax_runtime_sets_only_explicit_environment() -> None:
    script = """from fly_ruler_core.runtime import jax_config as jax_runtime

import json
import os
import fly_ruler_core as core
from fly_ruler_core import api as fr

for key in (
    "JAX_PLATFORMS",
    "XLA_PYTHON_CLIENT_PREALLOCATE",
    "XLA_PYTHON_CLIENT_MEM_FRACTION",
    "XLA_PYTHON_CLIENT_ALLOCATOR",
    "JAX_ENABLE_X64",
):
    os.environ.pop(key, None)
jax_runtime.configure_jax_runtime(
    jax_runtime.JaxRuntimePolicy(
        platforms=("cpu",), preallocate=False, memory_fraction=0.25, enable_x64=True
    )
)
print(
    json.dumps(
        {
            key: os.environ.get(key)
            for key in (
                "JAX_PLATFORMS",
                "XLA_PYTHON_CLIENT_PREALLOCATE",
                "XLA_PYTHON_CLIENT_MEM_FRACTION",
                "XLA_PYTHON_CLIENT_ALLOCATOR",
                "JAX_ENABLE_X64",
            )
        }
    )
)
"""
    result = subprocess.run(
        [sys.executable, "-c", script], check=True, capture_output=True, text=True
    )
    environment = json.loads(result.stdout)
    assert environment == {
        "JAX_PLATFORMS": "cpu",
        "XLA_PYTHON_CLIENT_PREALLOCATE": "false",
        "XLA_PYTHON_CLIENT_MEM_FRACTION": "0.25",
        "XLA_PYTHON_CLIENT_ALLOCATOR": None,
        "JAX_ENABLE_X64": "true",
    }


@pytest.mark.parametrize(
    "policy, message",
    [
        (jax_runtime.JaxRuntimePolicy(platforms=()), "at least one"),
        (jax_runtime.JaxRuntimePolicy(platforms=("cpu", "cpu")), "duplicates"),
        (jax_runtime.JaxRuntimePolicy(memory_fraction=0.0), "interval"),
        (
            jax_runtime.JaxRuntimePolicy(allocator="platform", preallocate=False),
            "cannot be combined",
        ),
    ],
)
def test_configure_jax_runtime_rejects_invalid_policy(
    policy: jax_runtime.JaxRuntimePolicy, message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        jax_runtime.configure_jax_runtime(policy)


def test_configure_jax_runtime_rejects_late_configuration() -> None:
    if find_spec("jax") is None:
        pytest.skip("JAX extra is not installed")
    script = """from fly_ruler_core.runtime import jax_config as jax_runtime

import json
import jax
import fly_ruler_core as core
from fly_ruler_core import api as fr

try:
    jax_runtime.configure_jax_runtime(jax_runtime.JaxRuntimePolicy(platforms=("cpu",)))
except RuntimeError as error:
    print(json.dumps({"message": str(error)}))
else:
    raise SystemExit(2)
"""
    result = subprocess.run(
        [sys.executable, "-c", script],
        check=True,
        capture_output=True,
        text=True,
    )
    assert "before importing jax" in json.loads(result.stdout)["message"]
