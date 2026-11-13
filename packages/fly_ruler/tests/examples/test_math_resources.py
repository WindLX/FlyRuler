"""数学专题脚本数值回归及资源后端/搬迁契约。"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from fly_ruler_core import api as fr
from fly_ruler_core import compiler, runtime, targets
from fly_ruler_core.runtime import RuntimeInstance

EXAMPLES = Path(__file__).parents[2] / "examples" / "core"


@pytest.mark.parametrize(
    ("script", "expected"),
    [
        (
            "math_shapes.py",
            {
                "Root::vector": [1.0, 2.0, 3.0],
                "Root::matrix": [[1.0, 2.0], [3.0, 4.0]],
                "Root::reshape": [[1.0], [2.0], [3.0]],
                "Root::get_at": [2.0],
                "Root::update_at": [1.0, 9.0, 3.0],
                "Root::add_at": [1.0, 7.0, 3.0],
            },
        ),
        (
            "math_elementwise.py",
            {
                "Root::power": [0.25, 2.25],
                "Root::atan2": [-0.7853981633974483, 0.3217505543966422],
                "Root::smooth_norm": [0.714142842854285],
                "Root::polyval": [0.25, 2.25],
            },
        ),
        (
            "math_logic.py",
            {
                "Root::greater_than": [0.0, 1.0, 1.0],
                "Root::logic_and": [0.0, 0.0, 1.0],
                "Root::where": [0.0, 2.0, 3.0],
            },
        ),
        (
            "math_linear_algebra.py",
            {
                "Root::dot": [32.0],
                "Root::cross": [-3.0, 6.0, -3.0],
                "Root::solve": [3.0, 2.0],
                "Root::sum_axis": [2.0, 4.0],
            },
        ),
        (
            "resources.py",
            {
                "Root::linear_scalar": [15.0],
                "Root::linear_vector": [15.0, 16.0],
                "Root::linear_surface": [16.0],
                "Root::cubic_scalar": [3.375],
            },
        ),
    ],
)
def test_math_example_runs_and_emits_expected_values(
    tmp_path: Path, script: str, expected: dict[str, list[float]]
) -> None:
    output = tmp_path / "artifacts"
    completed = subprocess.run(
        [sys.executable, str(EXAMPLES / script), "--output", str(output)],
        check=True,
        capture_output=True,
        text=True,
    )
    values = json.loads(completed.stdout)
    for value in values.values():
        assert np.isfinite(np.asarray(value, dtype=float)).all()
    for name, value in expected.items():
        np.testing.assert_allclose(values[name], value, rtol=1e-12, atol=1e-12)
    if script == "resources.py":
        assert (output / "relocated").is_dir()
        assert not (output / "cache").exists()


@fr.block
def BackendLookup() -> None:
    coordinates = fr.input("coordinates", (2,))
    scalar = fr.resource.interpolator(
        "scalar", [np.array([0.0, 1.0, 2.0])], np.array([0.0, 10.0, 20.0])
    )
    vector = fr.resource.interpolator(
        "vector",
        [np.array([0.0, 1.0, 2.0])],
        np.array([[0.0, 1.0], [10.0, 11.0], [20.0, 21.0]]),
        n_out=2,
    )
    surface = fr.resource.interpolator(
        "surface",
        [np.array([0.0, 1.0]), np.array([0.0, 2.0])],
        np.array([[0.0, 2.0], [10.0, 12.0]]),
    )
    fr.output("scalar", scalar(coordinates[0]))
    fr.output("vector", vector(coordinates[0]))
    fr.output("surface", surface(coordinates[0], coordinates[1]))


@fr.system
def BackendLookupSystem() -> None:
    coordinates = fr.input("coordinates", (2,))
    lookup = BackendLookup("lookup")
    coordinates >> lookup.coordinates
    fr.export(scalar=lookup.scalar, vector=lookup.vector, surface=lookup.surface)


@pytest.mark.parametrize("backend", ["numpy", "casadi", "jax"])
def test_resource_interpolation_backends(backend: str) -> None:
    if backend == "jax":
        pytest.importorskip("jax")
    program = compiler.prepare(BackendLookupSystem.build("Root"))
    if backend == "numpy":
        _assert_backend_values(
            runtime.bind(compiler.compile(program, target=targets.numpy))
        )
    elif backend == "casadi":
        _assert_backend_values(
            runtime.bind(compiler.compile(program, target=targets.casadi))
        )
    else:
        _assert_backend_values(
            runtime.bind(compiler.compile(program, target=targets.jax))
        )


def _assert_backend_values[ArrayT](model: RuntimeInstance[ArrayT]) -> None:
    inputs = model.u.build({"Root::coordinates": [1.5, 1.0]})
    result = model.continuous_fn(
        0.0, model.x.build(), model.xd.build(), inputs, model.p.build()
    )
    values = model.y.read(result.y, by="path")
    np.testing.assert_allclose(
        model.to_numpy(values["Root::scalar"]).reshape(-1), [15.0]
    )
    np.testing.assert_allclose(
        model.to_numpy(values["Root::vector"]).reshape(-1), [15.0, 16.0]
    )
    np.testing.assert_allclose(
        model.to_numpy(values["Root::surface"]).reshape(-1), [16.0]
    )


def test_interpolator_rejects_output_dimension_mismatch() -> None:
    @fr.system
    def InvalidInterpolatorSystem() -> None:
        fr.resource.interpolator(
            "wrong_dimension",
            [np.array([0.0, 1.0])],
            np.array([[0.0, 1.0], [2.0, 3.0]]),
            n_out=3,
        )

    with pytest.raises(ValueError, match="n_out=3 does not match"):
        InvalidInterpolatorSystem.build("Invalid")


def test_call_rejects_arbitrary_python_functions() -> None:
    with pytest.raises(TypeError, match="call requires an OperatorDefinition"):
        fr.math.call(lambda value: value, 1.0)  # type: ignore[arg-type]


def test_cubic_example_demonstrates_linear_extrapolation() -> None:
    completed = subprocess.run(
        [sys.executable, str(EXAMPLES / "resources_cubic.py")],
        check=True,
        capture_output=True,
        text=True,
    )
    values = json.loads(completed.stdout)
    np.testing.assert_allclose(values["linear_tail"], 6.272, atol=1e-12)
    np.testing.assert_allclose(values["tail_gradient"], [[5.88, 0.0]], atol=1e-12)
