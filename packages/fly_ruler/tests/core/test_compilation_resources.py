"""Declaration budgets stop recursive expansion before a large tree is cloned."""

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
def Root(iterations: int = 4) -> None:
    u = fr.input("u", (1,))
    recurrence = Recurrence("recurrence", iterations)
    u >> recurrence.u
    fr.export(y=recurrence.y)


def test_recursive_tree_rejected_before_backend_is_called() -> None:
    with (
        fr.build_limits(fr.BuildLimits(max_expression_nodes=1000)),
        pytest.raises(
            fr.BuildBudgetError,
            match=r"path=Root.recurrence.*operation=.*predicted=.*limit=1000",
        ),
    ):
        Root.build("Root", 1000)
    # Failure releases the builder and restores the surrounding policy.
    assert Root.build("Root", 4).build_stats["largest_expression_nodes"] < 1000


def test_depth_and_total_are_independent_budgets() -> None:
    for limits, metric in (
        (fr.BuildLimits(max_expression_depth=8), "expression_depth"),
        (fr.BuildLimits(max_total_nodes=50), "total_nodes"),
    ):
        with fr.build_limits(limits), pytest.raises(fr.BuildBudgetError, match=metric):
            Root.build("Root", 4)


@pytest.mark.parametrize("value", [0, -1, True, 1.5])
def test_invalid_budget_rejected(value: int) -> None:
    with pytest.raises(ValueError):
        fr.BuildLimits(max_expression_nodes=value)


def test_limits_do_not_change_ir_cache_or_values(tmp_path: Path) -> None:
    ordinary = Root.build("Root")
    with fr.build_limits(fr.BuildLimits(max_expression_nodes=2000)):
        bounded = Root.build("Root")
    compiler = fr.Compiler(fr.CompilerSpec(artifact_dir=tmp_path))
    first = compiler.compile(ordinary, target=fr.targets.numpy)
    second = compiler.compile(bounded, target=fr.targets.numpy)
    assert first.artifact is not None and second.artifact is not None
    assert first.artifact.key == second.artifact.key
    assert second.artifact.cache_hit
    expected = 0.2
    for _ in range(4):
        expected = np.sin(expected) + np.cos(expected)
    result = second.continuous_fn(
        0.0,
        second.x.build(),
        second.xd.build(),
        second.u.build({"Root::u": [0.2]}),
        second.p.default(),
    )
    np.testing.assert_allclose(result.y, [expected])
    assert second.compilation_report is not None
    assert any(
        event.stage == "cache_lookup" for event in second.compilation_report.events
    )


def test_budget_applies_to_call_inputs_and_nested_symbolic_lists() -> None:
    definition = fr.ops.OperatorDefinition(
        id="test.budget.identity",
        version="1",
        inputs=(fr.ops.TensorSpec((1,)),),
        output=fr.ops.TensorSpec((1,)),
        contract="y=x",
    )

    fr.ops.register(
        definition,
        {
            "numpy": fr.ops.BackendImplementation(
                lambda attrs: lambda x: x, revision="1"
            )
        },
    )

    @fr.block
    def Large() -> None:
        u = fr.input("u", (1,))
        value = u
        for _ in range(4):
            value = value + value
        fr.output("y", fr.math.call(definition, value))

    @fr.system
    def Calls() -> None:
        Large("large")

    with (
        fr.build_limits(fr.BuildLimits(max_expression_nodes=47)),
        pytest.raises(fr.BuildBudgetError),
    ):
        Calls.build("Root")


def test_nested_policy_and_caught_failure_do_not_leave_usable_ir() -> None:
    with fr.build_limits(fr.BuildLimits(max_expression_nodes=1000)):
        with (
            fr.build_limits(fr.BuildLimits(max_expression_nodes=10)),
            pytest.raises(fr.BuildBudgetError),
        ):
            Root.build("Root", 4)
        Root.build("Root", 4)

    @fr.block
    def Catches() -> None:
        value = fr.input("u", (1,))
        try:
            for _ in range(100):
                value = value + value
        except fr.BuildBudgetError:
            pass
        with pytest.raises(fr.BuildBudgetError, match="state=failed"):
            fr.output("y", value)

    @fr.system
    def Swallowed() -> None:
        Catches("catches")

    with (
        fr.build_limits(fr.BuildLimits(max_expression_nodes=50)),
        pytest.raises(ValueError, match="construction failed"),
    ):
        Swallowed.build("Root")
    Root.build("Root", 1)


def test_literal_arrays_are_not_counted_as_symbolic_subtrees() -> None:
    @fr.block
    def Literal() -> None:
        matrix = fr.math.matrix([[1.0] * 20 for _ in range(20)])
        fr.output("matrix", matrix)

    @fr.system
    def Literals() -> None:
        Literal("literal")

    with fr.build_limits(fr.BuildLimits(max_expression_nodes=10)):
        source = Literals.build("Root")
    assert source.build_stats["largest_expression_nodes"] <= 10


def test_symbolic_container_is_checked_before_conversion() -> None:
    @fr.block
    def Container() -> None:
        u = fr.input("u", (1,))
        value = u
        for _ in range(3):
            value = value + value
        fr.output("y", fr.math.vector([value, value]))

    @fr.system
    def Containers() -> None:
        Container("container")

    with (
        fr.build_limits(fr.BuildLimits(max_expression_nodes=40)),
        pytest.raises(fr.BuildBudgetError),
    ):
        Containers.build("Root")


def test_low_level_builder_limits_and_failure_cleanup() -> None:
    builder = fr.PyIrBuilder()
    with pytest.raises(ValueError, match="positive"):
        builder.set_build_limits(0, 512, 1000)
    builder.set_build_limits(10, 512, 1000)
    builder.begin_system("Root")
    builder.begin_block("raw", "Raw")
    value = fr.input("u", (1,))
    with pytest.raises(fr.BuildBudgetError, match="path=Root.raw"):
        for _ in range(10):
            value = value + value
    builder.end_block()
    with pytest.raises(ValueError, match="construction failed"):
        builder.end_system()
    assert builder.build_stats["largest_expression_nodes"] <= 10
    Root.build("Root", 1)
