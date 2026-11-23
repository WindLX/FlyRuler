"""诊断声明元数据、实际求值、闭包恢复与无模型记录回读。"""

from __future__ import annotations

from pathlib import Path

import fly_ruler_core as fr
import numpy as np
import pytest
from fly_ruler_core import OperationContext, artifacts, compiler, runtime, targets
from fly_ruler_std.runtime.record import Loader, Recorder


@fr.block
def _Probe() -> None:
    u = fr.input("u", (2, 2))
    fr.effect(
        "matrix", 2 * u, unit="N", description="加倍矩阵", dim=(2, 2), dtype="Float"
    )
    fr.effect("positive", u[0, 0] > 0, description="首元素为正", dtype="Bool")
    fr.output("y", u)


@fr.system
def _Child() -> None:
    u = fr.input("u", (2, 2))
    probe = _Probe("probe")
    u >> probe.u
    fr.effect("sum", fr.math.sum(probe.y), unit="N", description="子系统求和")
    fr.export(y=probe.y)


@fr.system
def _System() -> None:
    u = fr.input("u", (2, 2))
    child = _Child("child")
    u >> child.u
    fr.effect("sum", fr.math.sum(child.y), unit="N", description="系统求和")
    fr.export(y=child.y)


@pytest.mark.parametrize("kind", ["numpy", "jax", "casadi", "native", "batch"])
def test_effect_metadata_survives_real_execution_cache_and_record(
    tmp_path: Path, kind: str
) -> None:
    choices = {
        "numpy": targets.numpy,
        "jax": targets.jax,
        "casadi": targets.casadi,
        "native": targets.NativeTarget(),
        "batch": targets.NativeBatchTarget(batch_size=2),
    }
    context = OperationContext(store=tmp_path / "cache")
    program = compiler.prepare(_System.build("Probe"), context=context)
    target = compiler.compile(program, target=choices[kind], context=context)
    cached = compiler.compile(program, target=choices[kind], context=context)
    assert cached.artifact.cache_hit
    model_path = artifacts.save(program, output_dir=tmp_path / "program")
    restored_program = artifacts.read_program(model_path)
    assert restored_program.layout == program.layout
    path = artifacts.save(target, output_dir=tmp_path / "target")
    model = runtime.bind(artifacts.read_target(path))
    inputs = np.array([[1.0, 2.0], [3.0, 4.0]])
    value = np.stack([inputs, 2 * inputs]) if kind == "batch" else inputs
    result = model.discrete_fn(
        0.0,
        model.x.build(),
        model.xd.build(),
        model.u.build({"Root::u": value}),
        model.p.default(),
    )
    infos = {info.path: info for info in model.effects.infos}
    assert set(infos) == {
        "Root::sum",
        "Root.child::sum",
        "Root.child.probe::matrix",
        "Root.child.probe::positive",
    }
    matrix = infos["Root.child.probe::matrix"]
    assert (matrix.dim, matrix.dtype, matrix.unit, matrix.description) == (
        (2, 2),
        "Float",
        "N",
        "加倍矩阵",
    )
    assert infos["Root.child.probe::positive"].dtype == "Bool"
    actual = model.effects.read(result.effects, by="path")
    np.testing.assert_allclose(model.to_numpy(actual[matrix.path]), 2 * value)
    np.testing.assert_allclose(
        model.to_numpy(actual["Root::sum"]), [[10], [20]] if kind == "batch" else 10
    )
    recorder = Recorder(model, tmp_path / "record")
    if kind == "batch":
        recorder.record_batch(np.array([0.0]), effect=result.effects[:, None, :])
    else:
        recorder.record(0, 0.0, effect=result.effects)
    recorder.save("probe")
    # 不提供运行模型，使用记录自身的形状与元数据恢复矩阵及标量。
    loader = Loader(tmp_path / "record", filename="probe")
    assert loader.info("effect", matrix.path) == matrix
    assert loader.info("effect", "Root.child::sum").description == "子系统求和"
    assert loader.info("effect", "Root.child.probe::positive").dtype == "Bool"
    np.testing.assert_allclose(
        loader.get_effect(matrix.path),
        2 * value.reshape((-1, 4)),
    )


@pytest.mark.parametrize("include_effects", [True, False])
@pytest.mark.parametrize("scope", ["block", "system", "nested"])
def test_duplicate_effects_fail_in_the_declaring_scope(
    scope: str, include_effects: bool
) -> None:
    def declarations():
        fr.effect("probe", 1.0)
        fr.effect("probe", 2.0)

    block = fr.block(declarations)
    child = fr.system(declarations)

    @fr.system
    def Root():
        if scope == "block":
            block("probe")
        elif scope == "nested":
            child("child")
        else:
            declarations()

    with (
        fr.build_options(fr.BuildOptions(include_effects=include_effects)),
        pytest.raises(ValueError, match="already declared"),
    ):
        Root.build("Root")


@pytest.mark.parametrize("include_effects", [True, False])
@pytest.mark.parametrize(
    "options",
    [
        {"dim": (4,)},
        {"dtype": "Bool"},
        {"dtype": "int32"},
        {"unit": None},
        {"description": 123},
        {"dim": (True,)},
    ],
)
def test_invalid_metadata_does_not_silently_relabel_values(
    options, include_effects: bool
) -> None:
    @fr.system
    def Root():
        fr.effect("probe", [[1.0, 2.0], [3.0, 4.0]], **options)

    with (
        fr.build_options(fr.BuildOptions(include_effects=include_effects)),
        pytest.raises((TypeError, ValueError)),
    ):
        Root.build("Root")


@pytest.mark.parametrize("include_effects", [True, False])
@pytest.mark.parametrize("name", ["", "a.b", "a::b"])
def test_invalid_effect_names_are_rejected(name: str, include_effects: bool) -> None:
    @fr.system
    def Root():
        fr.effect(name, 1.0)

    with (
        fr.build_options(fr.BuildOptions(include_effects=include_effects)),
        pytest.raises(ValueError, match="declaration names"),
    ):
        Root.build("Root")


def test_changing_annotations_cannot_reuse_a_cached_diagnostic_description(
    tmp_path: Path,
) -> None:
    context = OperationContext(store=tmp_path / "cache")
    keys = []
    for unit, description in (("m", "位移"), ("cm", "另一套单位约定")):

        @fr.system
        def Root(unit: str = unit, description: str = description):
            value = fr.input("value", 1)
            fr.effect("probe", value, unit=unit, description=description)

        program = compiler.prepare(Root.build("SameName"), context=context)
        target = compiler.compile(program, target=targets.numpy, context=context)
        model = runtime.bind(target)
        info = model.effects.info("Root::probe")
        assert (info.unit, info.description) == (unit, description)
        result = model.continuous_fn(
            0.0,
            model.x.build(),
            model.xd.build(),
            model.u.build({"Root::value": [3.0]}),
            model.p.default(),
        )
        np.testing.assert_allclose(result.effects, [3.0])
        keys.append((program.program_key, target.artifact.key))
    assert keys[0][0] != keys[1][0]
    assert keys[0][1] != keys[1][1]
