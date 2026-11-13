"""编译分析按表达式身份消重，同时保留包装节点和 Block 边界。"""

from __future__ import annotations

import cProfile
from types import CodeType

import fly_ruler_core as core
import numpy as np
import pytest
from fly_ruler_core import api as fr
from fly_ruler_core import compiler, runtime, targets
from fly_ruler_core._core import PyCompiler
from fly_ruler_core.codegen.capabilities import _validate_backend_capabilities
from fly_ruler_core.codegen.casadi.cubic_kernel import _lower_cubic_program
from fly_ruler_core.codegen.errors import BackendCapabilityError
from fly_ruler_core.codegen.options import CompileOptions
from fly_ruler_core.codegen.python.analysis import _analyze_plan
from fly_ruler_core.codegen.python.generator import _PythonModuleGenerator
from fly_ruler_core.codegen.resources import _CubicResource
from fly_ruler_core.model.declaration import ModelDeclaration
from fly_ruler_core.model.description import ModelDescription


@fr.block
def RepeatedLookup() -> None:
    q = fr.input("q", 1)
    table = fr.resource.interpolator("table", [[0.0, 1.0]], [0.0, 1.0])
    value = table(q[0])
    for _ in range(10):
        value = value + value
    fr.output("value", value)
    fr.output("square", value * value)


@fr.system
def RepeatedSystem() -> None:
    q = fr.input("q", 1)
    left = RepeatedLookup("left")
    right = RepeatedLookup("right")
    q >> left.q
    q >> right.q
    fr.export(left=left.value, right=right.square)


def _visits(profile: cProfile.Profile, function: str) -> int:
    return sum(
        entry.callcount
        for entry in profile.getstats()
        if isinstance(entry.code, CodeType) and entry.code.co_name == function
    )


def test_capability_walk_is_linear_in_shared_expression_nodes() -> None:
    plan = PyCompiler.compile_from_ir((RepeatedSystem.build("Root")).ir)
    profile = cProfile.Profile()
    with profile:
        operations = _validate_backend_capabilities(plan, "numpy")
    assert {"add", "mul", "resource_call"} <= operations
    # Ten doublings have a small DAG but thousands of copied tree nodes.
    # Count traversal calls instead of enforcing a machine-dependent time limit.
    assert 0 < _visits(profile, "walk") < 200


def test_resource_walk_is_linear_and_retains_each_block_resource() -> None:
    plan = PyCompiler.compile_from_ir((RepeatedSystem.build("Root")).ir)
    profile = cProfile.Profile()
    generator = _PythonModuleGenerator("numpy")
    with profile:
        source = generator._render_source(
            plan, ModelDescription.from_plan(plan, name="Root")
        )
    assert 0 < _visits(profile, "walk") < 200
    assert "Root.left::table" in source
    assert "Root.right::table" in source
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(RepeatedSystem.build("Root")),
            target=targets.numpy,
        )
    )
    _, _, y, _ = model.continuous_fn(
        0.0,
        model.x.build(),
        model.xd.build(),
        model.u.build({"Root::q": [0.25]}),
        model.p.default(),
    )
    np.testing.assert_allclose(y, [256.0, 65536.0])


def test_signal_wrapper_does_not_hide_unsupported_inner_operation() -> None:
    @fr.block
    def Unsupported() -> None:
        value = fr.input("value", (3,))
        fr.output("index", fr.math.argmax(value))

    @fr.system
    def Root() -> None:
        value = fr.input("value", (3,))
        block = Unsupported("unsupported")
        value >> block.value
        fr.export(index=block.index)

    plan = PyCompiler.compile_from_ir((Root.build("Root")).ir)
    with pytest.raises(BackendCapabilityError) as caught:
        _validate_backend_capabilities(plan, "casadi")
    assert caught.value.operation == "argmax"
    assert caught.value.path == "Root.unsupported::index"


def _cubic_builder() -> ModelDeclaration:
    @fr.block
    def Cubic() -> None:
        q = fr.input("q", 1)
        grid = np.linspace(-1.0, 1.0, 5)
        table = fr.resource.interpolator("table", [grid], grid**3, method="cubic")
        fr.output("value", table(q[0]))

    @fr.system
    def Root() -> None:
        q = fr.input("q", 1)
        block = Cubic("cubic")
        q >> block.q
        fr.export(value=block.value, gain=fr.jacobian(output=block.value, wrt=block.q))

    return Root.build("Root")


@pytest.mark.parametrize("prune_unused", [True, False])
def test_fused_render_reuses_analysis_and_preserves_source(prune_unused: bool) -> None:
    prepared = compiler.prepare(_cubic_builder())
    plan = prepared.plan
    description = ModelDescription.from_plan(plan, name="Root")
    analysis = _analyze_plan(
        plan,
        "casadi",
        prepared.resources,
        assets=prepared.assets,
        prune_unused=prune_unused,
    )
    canonical = _PythonModuleGenerator("casadi")
    canonical._render_source(
        plan, description, prune_unused=prune_unused, analysis=analysis
    )
    assert analysis.programs
    catalog = analysis.resources
    assert catalog.has_cubic
    assert isinstance(catalog.specs[0], _CubicResource)
    profile = cProfile.Profile()
    with profile:
        shared = _PythonModuleGenerator(
            "casadi", cubic_implementation="fused"
        )._render_source(
            plan, description, prune_unused=prune_unused, analysis=analysis
        )
    assert _visits(profile, "validate_backend_capabilities") == 0
    assert _visits(profile, "collect_resource_paths") == 0
    assert _visits(profile, "build_expression_program") == 0
    fresh = _PythonModuleGenerator(
        "casadi", cubic_implementation="fused"
    )._render_source(
        plan,
        description,
        resource_map=prepared.resources,
        assets=prepared.assets,
        prune_unused=prune_unused,
    )
    assert shared == fresh
    assert analysis.resources is catalog
    with pytest.raises(ValueError, match="different plan or codegen policy"):
        canonical._render_source(
            plan, description, prune_unused=not prune_unused, analysis=analysis
        )
    other = PyCompiler.compile_from_ir((RepeatedSystem.build("Other")).ir)
    with pytest.raises(ValueError, match="different plan or codegen policy"):
        canonical._render_source(
            other, description, prune_unused=prune_unused, analysis=analysis
        )


def test_symbolic_generation_reuses_explicit_analysis() -> None:
    prepared = compiler.prepare(_cubic_builder())
    plan = prepared.plan
    description = ModelDescription.from_plan(plan, name="Root")
    analysis = _analyze_plan(plan, "casadi", prepared.resources, assets=prepared.assets)
    program = _PythonModuleGenerator("casadi").build_graph(
        plan, description, analysis=analysis
    )
    assert analysis.plan is plan
    profile = cProfile.Profile()
    with profile:
        fused = _PythonModuleGenerator(
            "casadi", cubic_implementation="fused"
        ).build_graph(plan, description, analysis=analysis)
    assert _visits(profile, "build_expression_program") == 0
    args = (0.0, np.zeros(0), np.zeros(0), np.array([0.31]), np.zeros(0))
    for actual, expected in zip(
        fused.continuous(*args),
        program.continuous(*args),
        strict=True,
    ):
        np.testing.assert_allclose(actual, expected, rtol=1e-12, atol=1e-12)


def test_dead_cubic_resource_does_not_trigger_fused_compilation() -> None:
    @fr.block
    def Lookup() -> None:
        q = fr.input("q", 1)
        grid = np.linspace(-1.0, 1.0, 5)
        table = fr.resource.interpolator("dead", [grid], grid**3, method="cubic")
        fr.output("unused", table(q[0]))
        fr.output("value", q + 1.0)

    @fr.system
    def Root() -> None:
        q = fr.input("q", 1)
        lookup = Lookup("lookup")
        q >> lookup.q
        fr.export(value=lookup.value)

    model = runtime.bind(
        core.compiler.compile(core.compiler.prepare(Root.build("Root")))
    )
    analysis = _analyze_plan(
        model.program.plan,
        "casadi",
        prune_unused=model.target_program.description.prune_unused,
    )
    assert not analysis.resources.has_cubic
    assert not analysis.resources.specs
    assert (
        _lower_cubic_program(
            analysis.plan,
            model.description,
            model.settings,
            model.function_set.graph,
            analysis=analysis,
            options=CompileOptions(
                prune_unused=model.target_program.description.prune_unused
            ),
        )
        is model.function_set.graph
    )
