"""effects 的规范 ABI、历史模型恢复、目标缓存和 native 具名求值。"""

from __future__ import annotations

import json
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from fly_ruler_core import (
    OperationContext,
    artifacts,
    compiler,
    projects,
    runtime,
    targets,
)
from fly_ruler_core import api as fr
from fly_ruler_core.model.program import ModelProgram

_LEGACY = Path(__file__).parent / "data" / "effects-layout-v0.2.0"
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
        (i.path, i.start, i.size, i.dim)
        for i in program.description.spaces["effects"].infos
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
    _assert_values(artifacts.read_target(saved))


@pytest.mark.parametrize(
    "target", [targets.numpy, targets.casadi, targets.NativeTarget(build_type="Debug")]
)
def test_legacy_same_identity_distinct_layouts_generate_distinct_correct_targets(
    tmp_path: Path, target
) -> None:
    programs = [
        _historical_program(_LEGACY / name) for name in ("legacy-a", "legacy-b")
    ]
    assert programs[0].plan_key == programs[1].plan_key
    assert _layout(programs[0]) != _layout(programs[1])
    context = OperationContext(store=tmp_path / "shared")
    compiled = [compiler.compile(p, target=target, context=context) for p in programs]
    assert compiled[0].description.key != compiled[1].description.key
    for program, generated in zip(programs, compiled, strict=True):
        _assert_values(generated)
        cached = compiler.compile(program, target=target, context=context)
        _assert_values(cached)
        assert cached.compilation_report is not None
        assert any(e.status == "cache_hit" for e in cached.compilation_report.events)
        saved = artifacts.save(
            generated, output_dir=tmp_path / generated.description.key
        )
        _assert_values(artifacts.read_target(saved))


def test_binding_rejects_mismatched_and_unidentified_effects_targets() -> None:
    left, right = [
        _historical_program(_LEGACY / name) for name in ("legacy-a", "legacy-b")
    ]
    target = compiler.compile(left, target=targets.numpy)
    with pytest.raises(ValueError, match="effects ABI layout"):
        runtime.bind(replace(target, program=right))
    metadata = dict(target.artifact.metadata)
    metadata.pop("effects_layout")
    unidentified = replace(target, artifact=replace(target.artifact, metadata=metadata))
    with pytest.raises(ValueError, match="regenerate"):
        runtime.bind(unidentified)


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
    _assert_values(artifacts.read_target(saved))


def test_legacy_target_requires_regeneration_but_model_remains_readable(
    tmp_path: Path,
) -> None:
    target = compiler.compile(
        compiler.prepare(Probe.build("OldEffectsTarget")), target=targets.numpy
    )
    saved = artifacts.save(target, output_dir=tmp_path / "saved")
    manifest = saved / "manifest.json"
    document = json.loads(manifest.read_text())
    document["metadata"].pop("effects_layout")
    manifest.write_text(json.dumps(document))
    with pytest.raises(ValueError, match="regenerate"):
        artifacts.read_target(saved)
    restored = artifacts.read_program(saved)
    _assert_values(compiler.compile(restored, target=targets.numpy))


def test_no_effects_target_does_not_require_the_new_identity() -> None:
    @fr.block
    def Constant() -> None:
        fr.output("value", 7.0)

    @fr.system
    def System() -> None:
        block = Constant("constant")
        fr.export(value=block.value)

    target = compiler.compile(
        compiler.prepare(System.build("NoEffects")), target=targets.numpy
    )
    metadata = dict(target.artifact.metadata)
    metadata.pop("effects_layout")
    model = runtime.bind(
        replace(target, artifact=replace(target.artifact, metadata=metadata))
    )
    result = model.continuous_fn(
        0.0, model.x.build(), model.xd.build(), model.u.build(), model.p.default()
    )
    np.testing.assert_array_equal(result.y, [7.0])


def test_export_rejects_a_function_graph_with_mismatched_effects_layout(
    tmp_path: Path,
) -> None:
    left, right = [
        _historical_program(_LEGACY / name) for name in ("legacy-a", "legacy-b")
    ]
    target = compiler.compile(left, target=targets.casadi)
    with pytest.raises(ValueError, match="effects ABI layout"):
        projects.export(
            replace(target, program=right),
            target=targets.CppTarget(),
            output_dir=tmp_path / "bad",
        )


def test_legacy_layouts_export_distinct_projects_with_correct_cpp_effects(
    tmp_path: Path,
) -> None:
    """模型程序直接导出也不能复用异布局工程；实际执行 C++ 的 effects ABI。"""
    context = OperationContext(store=tmp_path / "shared-projects")
    keys = []
    for name in ("legacy-a", "legacy-b"):
        program = _historical_program(_LEGACY / name)
        project = projects.export(
            program,
            target=targets.CppTarget(project_name="effects"),
            output_dir=tmp_path / name,
            context=context,
        )
        keys.append(project.artifact.key)
        (project.output_dir / "examples" / "smoke.cpp").write_text(r"""
#include "flyruler_model.hpp"
#include <array>
#include <iomanip>
#include <iostream>
int main() {
    FlyRulerModel model;
    std::array<double, FlyRulerModel::N_X> x{1.0, 2.0}, dx{};
    std::array<double, FlyRulerModel::N_XD> xd{}, nextd{};
    std::array<double, FlyRulerModel::N_U> u{3.0};
    std::array<double, FlyRulerModel::N_P> p{};
    std::array<double, FlyRulerModel::N_Y> y{};
    std::array<double, FlyRulerModel::N_E> e{};
    model.continuous(0.0, x.data(), xd.data(), u.data(), p.data(),
                     dx.data(), nextd.data(), y.data(), e.data());
    for (double value : e) std::cout << std::setprecision(17) << value << " ";
}
""")
        build = project.output_dir / "build"
        subprocess.run(
            ["cmake", "-S", str(project.output_dir), "-B", str(build)],
            check=True,
            capture_output=True,
            text=True,
        )
        subprocess.run(
            ["cmake", "--build", str(build)], check=True, capture_output=True, text=True
        )
        result = subprocess.run(
            [str(build / "effects_smoke")], check=True, capture_output=True, text=True
        )
        values = np.fromstring(result.stdout, sep=" ")
        for info in program.description.spaces["effects"].infos:
            np.testing.assert_array_equal(values[info.slice], _EXPECTED[info.path])
    assert keys[0] != keys[1]


def _historical_program(path: Path):
    """保留旧计划字节和实际布局，以当前显式契约组装 ABI 回归输入。"""
    from fly_ruler_core._core import PyCompiledPlan
    from fly_ruler_core.model._identity import _program_key
    from fly_ruler_core.model.assets import SourceAssets
    from fly_ruler_core.model.description import ModelDescription
    from fly_ruler_core.model.program import ModelProgram
    from fly_ruler_core.model.resources import PreparedResources
    from fly_ruler_core.model.settings import ModelSettings

    reader = artifacts.open(path)
    metadata = reader.metadata
    plan_bytes = reader.file("compiled_plan").read_bytes()
    plan = PyCompiledPlan.from_artifact_bytes(plan_bytes)
    assert not plan.resources
    settings = ModelSettings(
        metadata["dt"], metadata["integrator"], metadata["so3_integrator"]
    )
    description = ModelDescription.from_plan(plan, name=metadata["name"])
    resources = PreparedResources({})
    return ModelProgram(
        plan,
        settings,
        reader.topology(),
        plan_bytes,
        metadata["plan_key"],
        description,
        SourceAssets({}),
        resources,
        _program_key(metadata["plan_key"], settings, description, resources),
    )
