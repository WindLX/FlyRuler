"""PyTorch 模型配置、缓存与可重定位的保存加载。"""

from __future__ import annotations

from pathlib import Path

import fly_ruler_core as fr
import pytest
from fly_ruler_core.artifacts.io import save_model

torch = pytest.importorskip("torch")


@fr.block
def TorchBundlePlant() -> None:
    x = fr.state("x", 1, default=[1.0])
    gain = fr.param("gain", default=2.0)
    fr.dynamics({x: -gain * x})
    fr.output("y", x)


@fr.system
def TorchBundleSystem() -> None:
    plant = TorchBundlePlant("plant")
    fr.export(y=plant.y)


def test_torch_cache_precision_identity_and_bundle_roundtrip(tmp_path: Path) -> None:
    compiler = fr.Compiler(
        fr.CompilerSpec(artifact_dir=tmp_path / "cache", integrator="rk4")
    )
    target = fr.targets.TorchTarget(dtype="float64")
    first = compiler.compile(TorchBundleSystem.build("Root"), target=target)
    second = compiler.compile(TorchBundleSystem.build("Root"), target=target)
    single = compiler.compile(TorchBundleSystem.build("Root"), target=fr.targets.torch)
    assert (
        first.artifact is not None
        and second.artifact is not None
        and single.artifact is not None
    )
    assert second.artifact.cache_hit
    assert first.artifact.key == second.artifact.key != single.artifact.key
    assert first.x.build().dtype == torch.float64
    assert single.x.build().dtype == torch.float32
    saved = save_model(first, tmp_path / "scalar")
    restored = fr.Compiler.load(saved.path, target=target)
    x = restored.x.build().requires_grad_()
    endpoint = restored.flow_fn(
        0.0, x, restored.xd.build(), restored.u.build(), restored.p.build(), 0.03
    )
    endpoint.sum().backward()
    assert x.grad is not None and bool(torch.isfinite(x.grad).all())
    with pytest.raises(ValueError, match="device/dtype"):
        fr.Compiler.load(saved.path, target=fr.targets.torch)
    batch = first.batched(batch_size=3)
    batch_saved = save_model(batch, tmp_path / "batch")
    loaded_batch = fr.Compiler.load(batch_saved.path, target=target)
    assert isinstance(loaded_batch, fr.BatchModel) and loaded_batch.batch_size == 3
    torch.testing.assert_close(loaded_batch.x.build(), batch.x.build())


def test_base_import_does_not_load_torch_and_missing_extra_is_explicit() -> None:
    import subprocess
    import sys

    code = """
import sys
from importlib.abc import MetaPathFinder
class WithoutTorch(MetaPathFinder):
    def find_spec(self, fullname, path, target=None):
        if fullname == "torch" or fullname.startswith("torch."):
            raise ImportError("torch deliberately unavailable")
sys.meta_path.insert(0, WithoutTorch())
import fly_ruler_core as fr
from fly_ruler_std.runtime.env import TorchEnv
assert "torch" not in sys.modules
@fr.block
def Plant():
    x = fr.state("x", 1)
    fr.dynamics({x: -x})
@fr.system
def System():
    Plant("plant")
try:
    compiler = fr.Compiler(fr.CompilerSpec(cache_policy="off"))
    compiler.compile(System.build("Root"), target=fr.targets.torch)
except ImportError as error:
    assert "fly-ruler[torch]" in str(error), str(error)
else:
    raise AssertionError("missing torch was not rejected")
"""
    completed = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=False
    )
    assert completed.returncode == 0, completed.stderr
