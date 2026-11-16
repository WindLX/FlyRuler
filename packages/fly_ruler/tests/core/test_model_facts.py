"""模型事实与目标决策沿阶段传递，不在运行实例中重新解释。"""

from pathlib import Path

import casadi as ca
import fly_ruler_core as fr
import numpy as np
import pytest
from fly_ruler_core.artifacts.optimization import OptimizationReport


@fr.block
def Plant() -> None:
    x = fr.state("x", 2, default=[1.5, -2.0])
    empty_default = fr.state("empty_default", 1)
    memory = fr.dstate("memory", 2, default=[3.0, 4.0])
    matrix = fr.param("matrix", default=[[1.0, 2.0], [3.0, 4.0]])
    fr.dynamics({x: x * 0.0, empty_default: empty_default * 0.0})
    fr.constrain({x: x})
    fr.next_step({memory: memory})
    fr.output("value", matrix @ x + memory + empty_default)
    fr.output("unused", fr.math.sin(matrix @ x))


@fr.system
def System() -> None:
    plant = Plant("plant")
    fr.export(value=plant.value)


@pytest.fixture
def program():
    # Force defaults into the asset closure so initialization exercises relocation.
    with fr.build_options(fr.BuildOptions(externalize_threshold=0)):
        return fr.compiler.prepare(System.build("Facts"))


def test_analysis_is_model_fact_and_optimization_is_saved_target_fact(
    program, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    analysis = program.analysis
    identity = program.program_key
    generated = [
        fr.compiler.compile(
            program,
            target=fr.targets.numpy,
            options=fr.CompileOptions(prune_unused=prune),
        )
        for prune in (False, True)
    ]
    assert program.analysis is analysis
    assert program.program_key == identity
    x_roots = {root.kind for root in analysis.roots if root.path == "Root.plant::x"}
    assert {"dynamics", "constraints"} <= x_roots
    assert (
        generated[0].description.optimization != generated[1].description.optimization
    )
    assert generated[1].description.optimization.removed_roots
    unpruned = generated[0].description.optimization
    assert all(
        entry.strategy == ("slice" if entry.entry == "observe" else "all")
        for entry in unpruned.entries
    )

    def forbidden(*args, **kwargs):
        raise AssertionError("bind/read_target must not reapply generation policy")

    monkeypatch.setattr(OptimizationReport, "_from_analysis", forbidden)
    for index, target in enumerate(generated):
        path = fr.artifacts.save(target, output_dir=tmp_path / str(index))
        restored = fr.artifacts.read_target(path)
        assert restored.compilation_report is None
        assert restored.description.optimization == target.description.optimization
        assert restored.program.analysis == analysis
        model = fr.runtime.bind(restored)
        assert model.optimization is restored.description.optimization
        result = model.continuous_fn(
            0.0, model.x.build(), model.xd.build(), model.u.build(), model.p.default()
        )
        np.testing.assert_allclose(result.y, [0.5, 0.5])


@pytest.mark.parametrize("backend", ["numpy", "casadi", "jax", "native_batch"])
def test_initialization_shared_by_runtime_views_and_description(
    program, backend, tmp_path: Path
) -> None:
    choices = {
        "numpy": fr.targets.numpy,
        "casadi": fr.targets.casadi,
        "jax": fr.targets.jax,
        "native_batch": fr.targets.NativeBatchTarget(batch_size=2),
    }
    saved = fr.artifacts.save(program, output_dir=tmp_path / "saved")
    restored = fr.artifacts.read_program(saved)
    model = fr.runtime.bind(fr.compiler.compile(restored, target=choices[backend]))
    description = fr.artifacts.open(saved).describe()
    for space, view in (("x", model.x), ("xd", model.xd), ("p", model.p)):
        expected = restored.initialization.vector(space)
        actual = model.to_numpy(view.build()).reshape((-1, expected.size))
        np.testing.assert_allclose(actual, np.broadcast_to(expected, actual.shape))
        np.testing.assert_array_equal(description["initial_values"][space], expected)
        expected[:] = 999.0
        assert not np.any(restored.initialization.vector(space) == 999.0)
        defaults = restored.initialization.defaults(space)
        for value in defaults.values():
            value[:] = 888.0
        assert not np.any(restored.initialization.vector(space) == 888.0)
    matrix = restored.initialization.vector("p")
    np.testing.assert_array_equal(matrix, [1.0, 2.0, 3.0, 4.0])
    assert restored.layout is model.layout
    if backend == "casadi":
        for view in (model.sx, model.mx):
            np.testing.assert_array_equal(
                np.asarray(
                    ca.Function("defaults", [], [view.p.default()])()["o0"]
                ).reshape(-1),
                matrix,
            )
            assert view.initialization is restored.initialization


def test_empty_initial_spaces_are_writable_independent_vectors() -> None:
    @fr.system
    def Empty() -> None:
        pass

    program = fr.compiler.prepare(Empty.build("Empty"))
    for space in ("x", "xd", "p"):
        left, right = (
            program.initialization.vector(space),
            program.initialization.vector(space),
        )
        assert left.shape == right.shape == (0,)
        assert left.flags.writeable and right.flags.writeable
        assert left is not right
        assert program.initialization.defaults(space) == {}
