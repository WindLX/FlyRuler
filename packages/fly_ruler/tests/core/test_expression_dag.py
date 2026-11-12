"""Repeated operands remain shared through authoring, artifacts and reload."""

import json
import subprocess
import sys
from pathlib import Path

import fly_ruler_core as core
import numpy as np
import pytest
from fly_ruler_core import api as fr
from fly_ruler_core import runtime, targets
from fly_ruler_core.model.declaration import ModelDeclaration


@fr.block
def Recurrence(iterations: int) -> None:
    value = fr.input("u", (1,))
    for _ in range(iterations):
        value = fr.math.sin(value) + fr.math.cos(value)
    fr.output("y", value)


@fr.system
def Root(iterations: int) -> None:
    u = fr.input("u", (1,))
    block = Recurrence("recurrence", iterations)
    u >> block.u
    fr.export(y=block.y)


def build(iterations: int) -> ModelDeclaration:
    return Root.build("Root", iterations)


def test_repeated_operands_have_linear_serialized_size() -> None:
    sizes = []
    counts = []
    for iterations in (8, 16, 24):
        source = build(iterations)
        encoded = source.ir.to_json()
        graph = json.loads(encoded)["blocks"]["Root.recurrence"]["output_exprs"]["y"]
        assert graph["kind"] == "dag" and graph["version"] == 1
        assert graph["root"] == len(graph["nodes"]) - 1
        for index, node in enumerate(graph["nodes"]):
            references = node.get("args", []) + list(node.get("kwargs", {}).values())
            if node.get("expr") is not None:
                references.append(node["expr"])
            assert all(reference < index for reference in references)
        sizes.append(len(encoded))
        counts.append(len(graph["nodes"]))
    assert counts[2] - counts[1] == counts[1] - counts[0]
    assert sizes[2] < 3 * sizes[0]


@pytest.mark.parametrize("backend", ["numpy", "casadi", "jax", "native"])
def test_shared_dag_compile_cache_save_load(tmp_path: Path, backend: str) -> None:
    if backend != "numpy":
        pytest.importorskip("casadi" if backend == "native" else backend)
    target = {
        "numpy": targets.numpy,
        "casadi": targets.casadi,
        "jax": targets.jax,
        "native": targets.NativeTarget(),
    }[backend]
    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(),
        core.CompileOptions(),
        core.OperationContext(store=tmp_path / "cache"),
    )
    source = build(24)
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                source, settings=compiler_settings, context=compiler_context
            ),
            target=target,
            options=compiler_options,
            context=compiler_context,
        )
    )
    expected = 0.2
    for _ in range(24):
        expected = np.sin(expected) + np.cos(expected)

    def evaluate(runtime: runtime.RuntimeInstance) -> None:
        result = runtime.continuous_fn(
            0.0,
            runtime.x.build(),
            runtime.xd.build(),
            runtime.u.build({"Root::u": [0.2]}),
            runtime.p.default(),
        )
        np.testing.assert_allclose(runtime.to_numpy(result.y).reshape(-1), [expected])

    evaluate(model)
    cached = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                build(24), settings=compiler_settings, context=compiler_context
            ),
            target=target,
            options=compiler_options,
            context=compiler_context,
        )
    )
    assert cached.artifact is not None and cached.artifact.cache_hit
    assert cached.artifact.key == model.artifact.key
    saved = core.artifacts.save(model.target_program, output_dir=tmp_path / "saved")
    evaluate(runtime.bind(saved))
    # Inspection persists the same compact graph instead of rebuilding a tree.
    blocks = model.program.system_ir["blocks"]
    graph = blocks["Root.recurrence"]["output_exprs"]["y"]
    assert graph["kind"] == "dag" and len(graph["nodes"]) < 200


def test_compact_artifact_loads_in_a_new_process(tmp_path: Path) -> None:
    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(),
        core.CompileOptions(),
        core.OperationContext(store=tmp_path / "cache"),
    )
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                build(24), settings=compiler_settings, context=compiler_context
            ),
            target=targets.numpy,
            options=compiler_options,
            context=compiler_context,
        )
    )
    saved = core.artifacts.save(model.target_program, output_dir=tmp_path / "saved")
    command = """
from fly_ruler_core import runtime
from fly_ruler_core import targets

import sys
import fly_ruler_core as core
from fly_ruler_core import api as fr

model = runtime.bind(sys.argv[1])
value = model.continuous_fn(
    0.0,
    model.x.build(),
    model.xd.build(),
    model.u.build({"Root::u": [0.2]}),
    model.p.default(),
).y
assert 1.25 < value[0] < 1.27
"""
    subprocess.run([sys.executable, "-c", command, str(saved)], check=True)


@pytest.mark.parametrize("backend", ["jax", "casadi"])
def test_system_jacobian_expands_shared_subgraphs_once(backend: str) -> None:
    pytest.importorskip(backend)

    @fr.system
    def Query() -> None:
        u = fr.input("u", (1,))
        block = Recurrence("recurrence", 24)
        u >> block.u
        derivative = fr.jacobian(output=block.y, wrt=block.u, name="derivative")
        fr.export(y=block.y, derivative=derivative)

    source = Query.build("Root")
    target = targets.jax if backend == "jax" else targets.casadi
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(source),
            target=target,
        )
    )
    result = model.continuous_fn(
        0.0,
        model.x.build(),
        model.xd.build(),
        model.u.build({"Root::u": [0.2]}),
        model.p.default(),
    )
    expected, derivative = 0.2, 1.0
    for _ in range(24):
        derivative *= np.cos(expected) - np.sin(expected)
        expected = np.sin(expected) + np.cos(expected)
    outputs = model.y.read(result.y, by="path")
    np.testing.assert_allclose(
        model.to_numpy(outputs["Root::y"]).reshape(-1), [expected]
    )
    np.testing.assert_allclose(
        model.to_numpy(outputs["Root::derivative"]).reshape(-1),
        [derivative],
        rtol=1e-6,
    )
