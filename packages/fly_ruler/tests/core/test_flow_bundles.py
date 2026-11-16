"""保存目标产物的流接口在缓存、搬迁和新进程中保持独立数值语义。"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from fly_ruler_core import (
    ModelSettings,
    OperationContext,
    artifacts,
    compiler,
    runtime,
    targets,
)
from fly_ruler_core import api as fr


@fr.block
def FlowBundlePlant() -> None:
    u = fr.input("u", 1)
    x = fr.state("x", 1, default=[0.0])
    fr.dynamics({x: u})
    fr.output("y", x)


@fr.system
def FlowBundleSystem() -> None:
    u = fr.input("u", 1)
    plant = FlowBundlePlant("plant")
    u >> plant.u
    fr.export(y=plant.y)


@pytest.mark.parametrize("backend", ["numpy", "casadi", "jax"])
def test_flow_survives_cache_and_closed_target_restore(
    tmp_path: Path, backend: str
) -> None:
    context = OperationContext(store=tmp_path / "cache")
    program = compiler.prepare(
        FlowBundleSystem.build("Root"),
        settings=ModelSettings(dt=0.01, integrator="euler"),
        context=context,
    )
    target = {"numpy": targets.numpy, "casadi": targets.casadi, "jax": targets.jax}[
        backend
    ]
    first = compiler.compile(program, target=target, context=context)
    cached = compiler.compile(program, target=target, context=context)
    assert cached.artifact.cache_hit
    saved = artifacts.save(cached, output_dir=tmp_path / "saved")
    relocated = tmp_path / "relocated"
    saved.rename(relocated)
    for source in (first, cached, relocated):
        if source == relocated:
            shutil.rmtree(tmp_path / "cache")
        model = runtime.bind(source)
        x = model.x.build({"Root.plant::x": [0.5]})
        u = model.u.build({"Root::u": [2.0]})
        for duration in (0.0, 0.0037, 0.01, 0.25):
            endpoint = model.flow_fn(
                0.2, x, model.xd.build(), u, model.p.default(), duration
            )
            np.testing.assert_allclose(
                model.to_numpy(endpoint).reshape(-1),
                [0.5 + 2.0 * duration],
                rtol=0.0,
                atol=1e-12,
            )


def test_relocated_target_flow_loads_in_fresh_process(tmp_path: Path) -> None:
    context = OperationContext(store=tmp_path / "cache")
    program = compiler.prepare(FlowBundleSystem.build("Root"), context=context)
    target = compiler.compile(program, target=targets.casadi, context=context)
    saved = artifacts.save(target, output_dir=tmp_path / "saved")
    moved = tmp_path / "moved"
    saved.rename(moved)
    shutil.rmtree(tmp_path / "cache")
    code = """
from fly_ruler_core import runtime
import json
import sys
from fly_ruler_core import artifacts

model = runtime.bind(sys.argv[1])
x = model.x.build({"Root.plant::x": [0.5]})
u = model.u.build({"Root::u": [2.0]})
result = model.flow_fn(0.0, x, model.xd.build(), u, model.p.default(), 0.25)
print(json.dumps(model.to_numpy(result).reshape(-1).tolist()))
"""
    completed = subprocess.run(
        [sys.executable, "-c", code, str(moved)],
        check=True,
        capture_output=True,
        text=True,
    )
    np.testing.assert_allclose(
        json.loads(completed.stdout), [1.0], rtol=0.0, atol=1e-12
    )


@pytest.mark.parametrize("backend", ["numpy", "casadi", "jax", "native"])
def test_numeric_flow_rejects_invalid_duration_and_preserves_symbolic_domain(
    backend: str,
) -> None:
    target = {
        "numpy": targets.numpy,
        "casadi": targets.casadi,
        "jax": targets.jax,
        "native": targets.NativeTarget(),
    }[backend]
    program = compiler.prepare(FlowBundleSystem.build("Root"))
    model = runtime.bind(compiler.compile(program, target=target))
    arguments = (
        0.2,
        model.x.build(),
        model.xd.build(),
        model.u.build({"Root::u": [2.0]}),
        model.p.default(),
    )
    for duration in (-0.1, np.inf, -np.inf, np.nan):
        with pytest.raises(ValueError, match="finite|nonnegative"):
            model.flow_fn(*arguments, duration)
    if backend == "jax":
        import jax
        import jax.numpy as jnp

        # Traced durations stay on device; the caller guarantees their domain.
        flowed = jax.jit(model.flow_fn)(*arguments, jnp.asarray(0.25))
        np.testing.assert_array_equal(np.asarray(flowed), [0.5])
    elif backend == "casadi":
        import casadi as ca

        for symbol_type in (ca.SX, ca.MX):
            duration = symbol_type.sym("duration")
            view = model.sx if symbol_type is ca.SX else model.mx
            expression = view.flow_fn(*arguments, duration)
            evaluate = ca.Function("duration_domain", [duration], [expression])
            np.testing.assert_array_equal(np.asarray(evaluate(0.25)), [[0.5]])
