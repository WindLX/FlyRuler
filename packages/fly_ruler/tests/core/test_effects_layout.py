"""effects 的规范 ABI、目标缓存和 native 具名求值。"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from fly_ruler_core import (
    OperationContext,
    artifacts,
    compiler,
    runtime,
    targets,
)
from fly_ruler_core import api as fr
from fly_ruler_core.model.program import ModelProgram

_EXPECTED = {
    "Root::root": [103.0],
    "Root.a::first": [11.0],
    "Root.a::second": [21.0, 31.0],
    "Root.b::first": [12.0],
    "Root.b::second": [22.0, 32.0],
}


@fr.block
def Sensor() -> None:
    u = fr.input("u", 1)
    x = fr.state("x", 1)
    fr.dynamics({x: u})
    fr.output("value", x + u)
    fr.effect("first", x + 10)
    fr.effect("second", fr.math.concatenate([x + 20, x + 30]))


@fr.system
def Probe() -> None:
    u = fr.input("u", 1)
    a, b = Sensor("a"), Sensor("b")
    u >> a.u
    a.value >> b.u
    fr.export(y=b.value)
    fr.effect("root", u + 100)


def _layout(program: ModelProgram) -> list[tuple[str, int, int, tuple[int, ...]]]:
    return [
        (i.path, i.start, i.size, i.dim) for i in program.layout.spaces["effects"].infos
    ]


def _assert_values(target) -> None:
    model = runtime.bind(target)
    batched = target.description.batch_size is not None
    shape = (1, 1) if batched else (1,)
    x = model.x.build(
        {"Root.a::x": np.full(shape, 1.0), "Root.b::x": np.full(shape, 2.0)}
    )
    u = model.u.build({"Root::u": np.full(shape, 3.0)})
    result = model.continuous_fn(0.0, x, model.xd.build(), u, model.p.default())
    np.testing.assert_array_equal(np.asarray(result.y).reshape(-1), [6.0])
    actual = model.effects.read(result.effects, by="path")
    assert actual.keys() == _EXPECTED.keys()
    for path, expected in _EXPECTED.items():
        np.testing.assert_array_equal(
            np.asarray(actual[path]).reshape(-1), expected, err_msg=path
        )


def test_prepare_assigns_canonical_effects_slots_in_a_fresh_process() -> None:
    """跨进程核对实际路径和槽位；不靠两次随机布局碰巧相同。"""
    expected = [
        ("Root.a::first", 0, 1, (1,)),
        ("Root.a::second", 1, 2, (2,)),
        ("Root.b::first", 3, 1, (1,)),
        ("Root.b::second", 4, 2, (2,)),
        ("Root::root", 6, 1, (1,)),
    ]
    assert _layout(compiler.prepare(Probe.build("EffectsLayout"))) == expected
    script = (
        "import json,runpy; "
        f"m=runpy.run_path({str(Path(__file__).resolve())!r}); "
        "print(json.dumps(m['_layout'](m['compiler'].prepare(m['Probe'].build('EffectsLayout')))))"
    )
    result = subprocess.run(
        [sys.executable, "-c", script], check=True, capture_output=True, text=True
    )
    assert json.loads(result.stdout) == json.loads(json.dumps(expected))


def test_independent_prepares_share_a_correct_casadi_cache(tmp_path: Path) -> None:
    context = OperationContext(store=tmp_path / "targets")
    first = compiler.compile(
        compiler.prepare(Probe.build("EffectsLayout")),
        target=targets.casadi,
        context=context,
    )
    second = compiler.compile(
        compiler.prepare(Probe.build("EffectsLayout")),
        target=targets.casadi,
        context=context,
    )
    assert first.description.key == second.description.key
    assert second.compilation_report is not None
    assert any(
        e.stage == "program" and e.status == "cache_hit"
        for e in second.compilation_report.events
    )
    _assert_values(first)
    _assert_values(second)
    saved = artifacts.save(second, output_dir=tmp_path / "saved")
    moved = saved.rename(tmp_path / "moved")
    shutil.rmtree(context.store)
    restored = artifacts.read_target(moved)
    assert restored.description == first.description
    _assert_values(restored)

    manifest = moved / "manifest.json"
    data = json.loads(manifest.read_bytes())
    data["metadata"]["effects_layout"].reverse()
    manifest.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="effects ABI layout"):
        artifacts.read_target(moved)
    assert artifacts.read_program(moved).program_key == first.program.program_key


@pytest.mark.parametrize("batch_size", [None, 1])
def test_repeated_native_targets_preserve_named_effects_and_workspace(
    tmp_path: Path, batch_size
) -> None:
    target = (
        targets.NativeTarget(build_type="Debug")
        if batch_size is None
        else targets.NativeBatchTarget(batch_size=1, build_type="Debug")
    )
    first = compiler.compile(
        compiler.prepare(Probe.build("NativeEffectsLayout")), target=target
    )
    second = compiler.compile(
        compiler.prepare(Probe.build("NativeEffectsLayout")), target=target
    )
    assert first.description.key == second.description.key
    _assert_values(first)
    _assert_values(second)
    left, right = runtime.bind(first), runtime.bind(first)
    assert left.bound is not right.bound
    saved = artifacts.save(second, output_dir=tmp_path / "native")
    moved = saved.rename(tmp_path / "moved-native")
    restored = artifacts.read_target(moved)
    assert restored.description == first.description
    _assert_values(restored)

    manifest = moved / "manifest.json"
    data = json.loads(manifest.read_bytes())
    data["metadata"]["machine"] = "other-architecture"
    manifest.write_text(json.dumps(data))
    foreign = artifacts.read_target(moved)
    assert foreign.description.abi.machine == "other-architecture"
    with pytest.raises(ValueError, match="incompatible"):
        runtime.bind(foreign)
