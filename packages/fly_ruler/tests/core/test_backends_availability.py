"""Optional numerical dependencies belong to execution, not source generation."""

import subprocess
import sys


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
from fly_ruler_core import api as fr, artifacts, compiler, runtime, targets
@fr.system
def System():
    u = fr.input("u", 1)
    fr.export(y=2*u)
program = compiler.prepare(System.build("Root"))
target = compiler.compile(program, target=targets.jax)
restored = artifacts.read_target(target.path)
assert restored.description.backend == "jax"
assert "jax" not in sys.modules
try:
    runtime.bind(restored)
except ModuleNotFoundError as error:
    assert error.name == "jax"
else:
    raise AssertionError("binding succeeded without its numerical dependency")
"""
    subprocess.run(
        [sys.executable, "-c", script], check=True, capture_output=True, text=True
    )
