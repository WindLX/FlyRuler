"""CasADi 流函数作为第四持久化角色的保存、加载与缓存回归。

边界取 artifact 文件角色、程序缓存复用、bundle 往返与跨进程重定位。参考解由
Euler 单步独立给出；本文件不涉及 sampling 声明，只验证基础可变时长流随模型
持久化恢复。
"""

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
from fly_ruler_core.artifacts.store import SCHEMA_VERSION


@fr.block
def FlowBundlePlant() -> None:
    """一阶连续状态，动力学为常量输入：ẋ = u。"""
    u = fr.input("u", 1)
    x = fr.state("x", 1, default=[0.0])
    fr.dynamics({x: u})
    fr.output("y", x)


@fr.system
def FlowBundleSystem() -> None:
    """连接输入并导出连续状态。"""
    u = fr.input("u", 1)
    plant = FlowBundlePlant("plant")
    u >> plant.u
    fr.export(y=plant.y)


def _compiler(cache: Path, *, policy: fr.ArtifactCachePolicy = "reuse") -> fr.Compiler:
    return fr.Compiler(
        fr.CompilerSpec(
            artifact_dir=cache, dt=0.01, integrator="euler", cache_policy=policy
        )
    )


def _flow_reference(position: float, u: float, duration: float) -> float:
    """ẋ = u 的 Euler 单步独立参考解。"""
    return position + duration * u


def test_casadi_program_artifact_persists_and_reuses_flow_role(tmp_path: Path) -> None:
    """程序 artifact 记录第四流函数角色，缓存命中后仍可数值推进。"""
    cache = tmp_path / "cache"
    first = _compiler(cache).compile(
        FlowBundleSystem.build("Root"), target=fr.targets.casadi
    )
    assert first.artifact is not None
    assert first.function_set.flow is not None
    assert ArtifactFile.FLOW_FUNCTION in first.artifact.files
    manifest = json.loads(first.artifact.manifest_path.read_text(encoding="utf-8"))
    assert manifest["schema_version"] == SCHEMA_VERSION
    assert ArtifactFile.FLOW_FUNCTION.value in manifest["files"]

    second = _compiler(cache).compile(
        FlowBundleSystem.build("Root"), target=fr.targets.casadi
    )
    assert second.artifact is not None and second.artifact.cache_hit
    assert second.function_set.flow is not None
    x = second.x.build({"Root.plant::x": [0.5]})
    xd = second.xd.build({})
    u = second.u.build({"Root::u": [2.0]})
    result = second.flow_fn(0.0, x, xd, u, second.p.build({}), 0.25)
    np.testing.assert_allclose(
        second.to_numpy(result).reshape(-1),
        [_flow_reference(0.5, 2.0, 0.25)],
        rtol=0.0,
        atol=1e-12,
    )


def test_bundle_round_trip_restores_the_persisted_flow(tmp_path: Path) -> None:
    """保存的 bundle 携带流函数角色，加载后数值与源模型一致。"""
    compiler = _compiler(tmp_path / "cache")
    model = compiler.compile(FlowBundleSystem.build("Root"), target=fr.targets.casadi)
    artifact = compiler.save(model, output_dir=tmp_path / "saved")
    assert ArtifactFile.FLOW_FUNCTION in artifact.files

    restored = fr.Compiler.load(artifact.path, target=fr.targets.casadi)
    x = restored.x.build({"Root.plant::x": [0.5]})
    xd = restored.xd.build({})
    u = restored.u.build({"Root::u": [2.0]})
    restored_result = restored.flow_fn(0.0, x, xd, u, restored.p.build({}), 0.25)
    source_result = model.flow_fn(
        0.0,
        model.x.build({"Root.plant::x": [0.5]}),
        model.xd.build({}),
        model.u.build({"Root::u": [2.0]}),
        model.p.build({}),
        0.25,
    )
    np.testing.assert_allclose(
        restored.to_numpy(restored_result).reshape(-1),
        model.to_numpy(source_result).reshape(-1),
        rtol=0.0,
        atol=1e-12,
    )
    np.testing.assert_allclose(
        restored.to_numpy(restored_result).reshape(-1),
        [_flow_reference(0.5, 2.0, 0.25)],
        rtol=0.0,
        atol=1e-12,
    )


def test_relocated_bundle_flow_loads_in_a_fresh_process(tmp_path: Path) -> None:
    """移除编译缓存并搬迁 bundle 后，新解释器仍能从第四角色恢复流函数。"""
    cache = tmp_path / "cache"
    compiler = _compiler(cache)
    model = compiler.compile(FlowBundleSystem.build("Root"), target=fr.targets.casadi)
    artifact = compiler.save(model, output_dir=tmp_path / "saved")
    relocated = tmp_path / "relocated"
    artifact.path.rename(relocated)
    shutil.rmtree(cache)
    code = """
import json
import sys

import fly_ruler_core as fr

model = fr.Compiler.load(sys.argv[1], target=fr.targets.casadi)
x = model.x.build({'Root.plant::x': [0.5]})
xd = model.xd.build({})
u = model.u.build({'Root::u': [2.0]})
result = model.flow_fn(0.0, x, xd, u, model.p.build({}), 0.25)
print(json.dumps(model.to_numpy(result).reshape(-1).tolist()))
"""
    completed = subprocess.run(
        [sys.executable, "-c", code, str(relocated)],
        check=True,
        capture_output=True,
        text=True,
    )
    values = json.loads(completed.stdout)
    np.testing.assert_allclose(
        values, [_flow_reference(0.5, 2.0, 0.25)], rtol=0.0, atol=1e-12
    )


def test_numpy_bundle_does_not_persist_a_flow_role(tmp_path: Path) -> None:
    """NumPy 从生成模块恢复流入口，不单独保存 CasADi 函数角色。"""
    compiler = _compiler(tmp_path / "cache")
    model = compiler.compile(FlowBundleSystem.build("Root"), target=fr.targets.numpy)
    artifact = compiler.save(model, output_dir=tmp_path / "saved")
    assert ArtifactFile.FLOW_FUNCTION not in artifact.files


@pytest.mark.parametrize("backend", ["numpy", "jax"])
def test_source_backend_cache_and_bundle_restore_flow(
    tmp_path: Path, backend: str
) -> None:
    """生成模块在缓存命中与保存恢复后仍按运行时时长推进。"""
    target = fr.targets.numpy if backend == "numpy" else fr.targets.jax
    compiler = _compiler(tmp_path / "cache")
    compiler.compile(FlowBundleSystem.build("Root"), target=target)
    cached = compiler.compile(FlowBundleSystem.build("Root"), target=target)
    assert cached.artifact is not None and cached.artifact.cache_hit
    bundle = compiler.save(cached, output_dir=tmp_path / "bundle")
    restored = fr.Compiler.load(bundle.path, target=target)
    for model in (cached, restored):
        x = model.x.build({"Root.plant::x": [0.5]})
        u = model.u.build({"Root::u": [2.0]})
        for duration in (0.0, 0.0037, 0.01):
            endpoint = model.flow_fn(
                0.2, x, model.xd.build(), u, model.p.default(), duration
            )
            np.testing.assert_allclose(
                model.to_numpy(endpoint).reshape(-1),
                [_flow_reference(0.5, 2.0, duration)],
                rtol=0.0,
                atol=1e-12,
            )
