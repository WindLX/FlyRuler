"""声明交接的数值所有权、封口和失败隔离。"""

from dataclasses import FrozenInstanceError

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
from fly_ruler_core._core import PyIrBuilder, _get_current_builder
from fly_ruler_core.api import BuildOptions, build_options
from fly_ruler_core.model.declaration import ModelDeclaration


def _declare(values: np.ndarray) -> ModelDeclaration:
    @fr.block
    def Block() -> None:
        p = fr.param("p", default=values)
        x = fr.state("x", values.shape, default=values)
        xd = fr.dstate("xd", values.shape, default=values)
        fr.dynamics({x: p})
        fr.next_step({xd: xd})
        fr.output("y", p + values)

    @fr.system
    def System() -> None:
        b = Block("plant")
        fr.export(y=b.y)

    return System.build("SameName")


@pytest.mark.parametrize("backend", [targets.numpy, targets.casadi])
def test_interleaved_declarations_own_external_defaults_and_literals(tmp_path, backend):
    values = np.arange(1100.0)
    first = _declare(values)
    values[:] = -1.0
    second = _declare(np.full(1100, 7.0))
    del values
    context = OperationContext(store=tmp_path / "cache")
    for declaration, expected in [
        (second, np.full(1100, 7.0)),
        (first, np.arange(1100.0)),
    ]:
        for preparation_context in (
            context,
            OperationContext(store=tmp_path / "cache", cache="readonly"),
        ):
            program = compiler.prepare(declaration, context=preparation_context)
            model = runtime.bind(compiler.compile(program, target=backend))
            np.testing.assert_array_equal(
                model.to_numpy(model.p.default()).reshape(-1), expected
            )
            np.testing.assert_array_equal(
                model.to_numpy(model.x.build()).reshape(-1), expected
            )
            np.testing.assert_array_equal(
                model.to_numpy(model.xd.build()).reshape(-1), expected
            )
            result = model.discrete_fn(
                0.0,
                model.x.build(),
                model.xd.build(),
                model.u.build(),
                model.p.default(),
            )
            np.testing.assert_allclose(
                model.to_numpy(result.y).reshape(-1), 2 * expected
            )


def test_declaration_is_frozen_and_assets_cannot_be_made_writable():
    declaration = _declare(np.arange(1100.0))
    with pytest.raises(FrozenInstanceError):
        declaration.ir = None
    for key, array in declaration.assets.items():
        with pytest.raises(ValueError):
            array.setflags(write=True)
        array.resize((100, 11))
        assert declaration.assets[key].shape == (1100,)
    with pytest.raises(TypeError, match="ModelDeclaration"):
        compiler.prepare(PyIrBuilder())


def test_failed_declaration_does_not_leak_assets_or_scope():
    @fr.system
    def Broken() -> None:
        fr.math.vector(np.arange(1100.0))
        raise ValueError("failed declaration")

    with pytest.raises(ValueError, match="failed declaration"):
        Broken.build("Broken")
    assert _get_current_builder(required=False) is None
    declaration = _declare(np.full(1100, 3.0))
    assert declaration.assets
    for value in declaration.assets.values():
        np.testing.assert_array_equal(value, np.full(1100, 3.0))


def test_outside_scope_signal_is_reusable_without_global_assets(tmp_path):
    source = np.arange(1100.0)
    signal = fr.math.vector(source)
    source[:] = -1

    @fr.system
    def System() -> None:
        fr.export(y=signal)

    declaration = System.build("OuterLiteral")
    saved = artifacts.save(compiler.prepare(declaration), output_dir=tmp_path / "saved")
    restored = artifacts.read_program(saved)
    model = runtime.bind(compiler.compile(restored, target=targets.numpy))
    result = model.discrete_fn(
        0.0, model.x.build(), model.xd.build(), model.u.build(), model.p.default()
    )
    np.testing.assert_array_equal(
        model.to_numpy(result.y).reshape(-1), np.arange(1100.0)
    )


def test_external_matrix_and_interpolation_survive_declaration_scope(tmp_path):
    matrix = np.arange(1089.0).reshape(33, 33)
    grid = np.linspace(0.0, 1.0, 1100)
    samples = 2 * grid

    @fr.system
    def System() -> None:
        table = fr.resource.interpolator("table", [grid], samples)
        fr.export(matrix=fr.math.matrix(matrix), sample=table(0.25))

    with build_options(BuildOptions(externalize_threshold=2)):
        declaration = System.build("Resources")
    matrix[:] = -1
    grid[:] = -1
    samples[:] = -1
    program = compiler.prepare(declaration, settings=ModelSettings(dt=0.02))
    saved = artifacts.save(program, output_dir=tmp_path / "saved-resources")
    model = runtime.bind(
        compiler.compile(artifacts.read_program(saved), target=targets.numpy)
    )
    result = model.discrete_fn(
        0.0, model.x.build(), model.xd.build(), model.u.build(), model.p.default()
    )
    observed = model.y.read(result.y)
    np.testing.assert_array_equal(observed["matrix"], np.arange(1089.0).reshape(33, 33))
    np.testing.assert_allclose(observed["sample"], [0.5])


def test_captured_builder_cannot_change_the_sealed_declaration():
    captured = []

    @fr.system
    def System() -> None:
        captured.append(_get_current_builder())
        fr.export(y=fr.math.scalar(3.0))

    declaration = System.build("Sealed")
    builder = captured.pop()
    builder.begin_system("Other")
    fr.export(y=fr.math.scalar(9.0))
    builder.end_system()
    model = runtime.bind(
        compiler.compile(compiler.prepare(declaration), target=targets.numpy)
    )
    result = model.discrete_fn(
        0.0, model.x.build(), model.xd.build(), model.u.build(), model.p.default()
    )
    np.testing.assert_array_equal(model.to_numpy(result.y).reshape(-1), [3.0])
    assert declaration.name == "Sealed"
