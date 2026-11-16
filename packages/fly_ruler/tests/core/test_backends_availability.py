"""Optional numerical dependencies belong to execution, not source generation."""

import subprocess
import sys
from collections.abc import MutableMapping
from typing import cast

import pytest


def test_jax_generation_and_inspection_work_without_jax_but_binding_requires_it() -> (
    None
):
    script = """
import importlib.abc
import sys
class MissingJax(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname == "jax" or fullname.startswith("jax."):
            raise ModuleNotFoundError("JAX blocked by dependency probe", name="jax")
sys.meta_path.insert(0, MissingJax())
import fly_ruler_core as fr
@fr.system
def System():
    u = fr.input("u", 1)
    fr.export(y=2*u)
program = fr.compiler.prepare(System.build("Root"))
numpy_model = fr.runtime.bind(fr.compiler.compile(program, target=fr.targets.numpy))
result = numpy_model.continuous_fn(
    0.0, numpy_model.x.build(), numpy_model.xd.build(),
    numpy_model.u.build({"Root::u": [3.0]}), numpy_model.p.default())
assert result.y.tolist() == [6.0]
target = fr.compiler.compile(program, target=fr.targets.jax)
restored = fr.artifacts.read_target(target.path)
assert restored.description.backend == "jax"
assert "jax" not in sys.modules
try:
    fr.runtime.bind(restored)
except ModuleNotFoundError as error:
    assert error.name == "jax"
else:
    raise AssertionError("binding succeeded without its numerical dependency")
"""
    subprocess.run(
        [sys.executable, "-c", script], check=True, capture_output=True, text=True
    )


def test_backend_options_snapshot_is_not_changed_by_the_callers_mapping() -> None:
    from dataclasses import replace

    from fly_ruler_core import backends
    from fly_ruler_core.runtime import providers

    options = {"precision": "float64"}
    backend = replace(backends.numpy, options=options)
    provider = replace(providers.numpy, options=options)
    options["precision"] = "float32"
    assert backend.options["precision"] == "float64"
    assert provider.options["precision"] == "float64"
    with pytest.raises(TypeError):
        cast(MutableMapping[str, str], backend.options)["precision"] = "float32"
