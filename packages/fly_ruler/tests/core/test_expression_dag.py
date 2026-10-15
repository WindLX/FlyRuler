"""Repeated operands remain shared through authoring, artifacts and reload."""

import json
import subprocess
import sys
from pathlib import Path

import fly_ruler_core as fr
import numpy as np
import pytest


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


def build(iterations: int) -> fr.PyIrBuilder:
    # Projected expanded-work budgets remain independent of shared storage.
    with fr.build_limits(
        fr.BuildLimits(max_expression_nodes=sys.maxsize, max_total_nodes=sys.maxsize)
    ):
        return Root.build("Root", iterations)


def test_repeated_operands_have_linear_serialized_size() -> None:
    sizes = []
    counts = []
    for iterations in (8, 16, 24):
        source = build(iterations)
        encoded = source.to_json()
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


@pytest.mark.parametrize("backend", ["numpy", "casadi", "jax", "torch", "native"])
def test_shared_dag_compile_cache_save_load(tmp_path: Path, backend: str) -> None:
    if backend != "numpy":
        pytest.importorskip("casadi" if backend == "native" else backend)
    target = {
        "numpy": fr.targets.numpy,
        "casadi": fr.targets.casadi,
        "jax": fr.targets.jax,
        "torch": fr.targets.TorchTarget(dtype="float64"),
        "native": fr.targets.NativeTarget(),
    }[backend]
    compiler = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path / "cache"))
    source = build(24)
    model = compiler.compile(source, target=target)
    expected = 0.2
    for _ in range(24):
        expected = np.sin(expected) + np.cos(expected)

    def evaluate(runtime: fr.CompiledModel) -> None:
        result = runtime.continuous_fn(
            0.0,
            runtime.x.build(),
            runtime.xd.build(),
            runtime.u.build({"Root::u": [0.2]}),
            runtime.p.default(),
        )
        np.testing.assert_allclose(runtime.to_numpy(result.y).reshape(-1), [expected])

    evaluate(model)
    cached = compiler.compile(build(24), target=target)
    assert cached.artifact is not None and cached.artifact.cache_hit
    assert cached.artifact.key == model.artifact.key
    saved = compiler.save(model, output_dir=tmp_path / "saved")
    evaluate(compiler.load(saved.path, target=target))
    # Inspection persists the same compact graph instead of rebuilding a tree.
    blocks = model.inspect.system_ir["blocks"]
    graph = blocks["Root.recurrence"]["output_exprs"]["y"]
    assert graph["kind"] == "dag" and len(graph["nodes"]) < 200


def test_compact_artifact_loads_in_a_new_process(tmp_path: Path) -> None:
    compiler = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path / "cache"))
    model = compiler.compile(build(24), target=fr.targets.numpy)
    saved = compiler.save(model, output_dir=tmp_path / "saved")
    command = """
import sys
import fly_ruler_core as fr
model = fr.Compiler().load(sys.argv[1], target=fr.targets.numpy)
value = model.continuous_fn(0., model.x.build(), model.xd.build(),
    model.u.build({'Root::u': [.2]}), model.p.default()).y
assert 1.25 < value[0] < 1.27
"""
    subprocess.run([sys.executable, "-c", command, str(saved.path)], check=True)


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

    with fr.build_limits(
        fr.BuildLimits(max_expression_nodes=sys.maxsize, max_total_nodes=sys.maxsize)
    ):
        source = Query.build("Root")
    target = fr.targets.jax if backend == "jax" else fr.targets.casadi
    model = fr.Compiler(fr.CompilerSpec(cache_policy="off")).compile(
        source, target=target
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
