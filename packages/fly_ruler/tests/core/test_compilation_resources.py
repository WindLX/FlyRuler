"""声明预算按共享 DAG 的实际节点和依赖深度计量。"""

from pathlib import Path

import fly_ruler_core as core
import numpy as np
import pytest
from fly_ruler_core import _core, runtime, targets
from fly_ruler_core import api as compilation
from fly_ruler_core import api as fr
from fly_ruler_core import operators as operator_providers
from fly_ruler_core.model import operators as ops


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


def test_actual_root_nodes_rejected_before_backend_is_called() -> None:
    with (
        compilation.build_options(compilation.BuildOptions(max_expression_nodes=50)),
        pytest.raises(
            compilation.BuildBudgetError,
            match=r"path=Root.recurrence.*operation=.*metric=expression_nodes.*actual=.*limit=50",
        ),
    ):
        Root.build("Root", 10)
    # 失败释放构建器，并恢复外层预算策略。
    assert Root.build("Root", 4).build_stats["largest_expression_nodes"] < 1000


def test_depth_and_total_are_independent_budgets() -> None:
    for limits, metric in (
        (compilation.BuildOptions(max_expression_depth=8), "expression_depth"),
        (compilation.BuildOptions(max_total_nodes=20), "total_nodes"),
    ):
        with (
            compilation.build_options(limits),
            pytest.raises(compilation.BuildBudgetError, match=metric),
        ):
            Root.build("Root", 4)


@pytest.mark.parametrize("value", [0, -1, True, 1.5])
def test_invalid_budget_rejected(value: int) -> None:
    with pytest.raises(ValueError):
        compilation.BuildOptions(max_expression_nodes=value)


def test_limits_do_not_change_ir_cache_or_values(tmp_path: Path) -> None:
    ordinary = Root.build("Root")
    with compilation.build_options(compilation.BuildOptions(max_expression_nodes=2000)):
        bounded = Root.build("Root")
    compiler_settings, compiler_options, compiler_context = (
        core.ModelSettings(),
        core.CompileOptions(),
        core.OperationContext(store=tmp_path),
    )
    first = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                ordinary, settings=compiler_settings, context=compiler_context
            ),
            target=targets.numpy,
            options=compiler_options,
            context=compiler_context,
        )
    )
    second = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(
                bounded, settings=compiler_settings, context=compiler_context
            ),
            target=targets.numpy,
            options=compiler_options,
            context=compiler_context,
        )
    )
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
        event.stage == "program" and event.status == "cache_hit"
        for event in second.compilation_report.events
    )


def test_budget_applies_to_user_call_inputs() -> None:
    definition = ops.OperatorDefinition(
        id="test.budget.identity",
        version="1",
        inputs=(ops.TensorSpec((1,)),),
        output=ops.TensorSpec((1,)),
        contract="y=x",
    )

    operator_providers.register(
        definition,
        {
            "numpy": operator_providers.BackendImplementation(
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
        compilation.build_options(compilation.BuildOptions(max_expression_nodes=14)),
        pytest.raises(compilation.BuildBudgetError),
    ):
        Calls.build("Root")


def test_nested_policy_and_caught_failure_do_not_leave_usable_ir() -> None:
    with compilation.build_options(compilation.BuildOptions(max_expression_nodes=1000)):
        with (
            compilation.build_options(
                compilation.BuildOptions(max_expression_nodes=10)
            ),
            pytest.raises(compilation.BuildBudgetError),
        ):
            Root.build("Root", 4)
        Root.build("Root", 4)

    @fr.block
    def Catches() -> None:
        value = fr.input("u", (1,))
        try:
            for _ in range(100):
                value = value + value
        except compilation.BuildBudgetError:
            pass
        with pytest.raises(compilation.BuildBudgetError, match="state=failed"):
            fr.output("y", value)

    @fr.system
    def Swallowed() -> None:
        Catches("catches")

    with (
        compilation.build_options(compilation.BuildOptions(max_total_nodes=50)),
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

    with compilation.build_options(compilation.BuildOptions(max_expression_nodes=10)):
        source = Literals.build("Root")
    assert source.build_stats["largest_expression_nodes"] <= 10


def test_symbolic_container_counts_shared_nodes_at_root() -> None:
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
        compilation.build_options(compilation.BuildOptions(max_expression_nodes=8)),
        pytest.raises(compilation.BuildBudgetError),
    ):
        Containers.build("Root")


def test_low_level_builder_limits_and_failure_cleanup() -> None:
    builder = _core.PyIrBuilder()
    with pytest.raises(ValueError, match="positive"):
        builder.set_build_limits(0, 512, 1000)
    builder.set_build_limits(10, 512, 20)
    builder.begin_system("Root")
    builder.begin_block("raw", "Raw")
    value = fr.input("u", (1,))
    with pytest.raises(compilation.BuildBudgetError, match="path=Root.raw"):
        for _ in range(10):
            value = value + value
    builder.end_block()
    with pytest.raises(ValueError, match="construction failed"):
        builder.end_system()
    assert builder.build_stats["largest_expression_nodes"] <= 10
    Root.build("Root", 1)


def test_small_shared_graph_is_not_rejected_as_an_expanded_tree() -> None:
    source = Root.build("Root", 100)
    stats = source.build_stats
    assert stats["largest_expression_nodes"] < 800
    assert stats["created_nodes"] < 1000
    assert stats["expression_depth"] == 401
    assert "expanded_nodes" not in stats


def test_discarded_temporary_nodes_still_consume_creation_budget() -> None:
    @fr.block
    def Temporaries() -> None:
        u = fr.input("u", (1,))
        for _ in range(100):
            fr.math.sin(u)

    @fr.system
    def TemporaryRoot() -> None:
        Temporaries("temporary")

    with (
        compilation.build_options(compilation.BuildOptions(max_total_nodes=12)),
        pytest.raises(compilation.BuildBudgetError, match="metric=total_nodes"),
    ):
        TemporaryRoot.build("Root")


def test_reusing_an_output_counts_only_its_new_signal_wrapper() -> None:
    @fr.block
    def Shared(outputs: int) -> None:
        value = fr.input("u", (1,))
        for _ in range(24):
            value = value + value
        for index in range(outputs):
            fr.output(f"y{index}", value)

    @fr.system
    def SharedRoot(outputs: int) -> None:
        Shared("shared", outputs)

    one = SharedRoot.build("Root", 1).build_stats
    two = SharedRoot.build("Root", 2).build_stats
    assert two["created_nodes"] == one["created_nodes"] + 1
    assert two["stored_expression_nodes"] == one["stored_expression_nodes"] + 1
    assert two["largest_expression_nodes"] == one["largest_expression_nodes"]


def test_final_ir_includes_nodes_created_by_system_expression_assembly() -> None:
    @fr.system
    def Assembled() -> None:
        u = fr.input("u", (1,))
        fr.export(y=fr.math.sin(u))

    ordinary = Assembled.build("Root")
    assert ordinary.build_stats["created_nodes"] == 3
    assert ordinary.build_stats["stored_expression_nodes"] == 6
    with (
        compilation.build_options(compilation.BuildOptions(max_total_nodes=4)),
        pytest.raises(
            compilation.BuildBudgetError,
            match=r"operation=finalize.*metric=stored_expression_nodes.*actual=6.*limit=4",
        ),
    ):
        Assembled.build("Root")
    Assembled.build("Root")


@pytest.mark.parametrize(
    "boundary",
    [
        "dynamics",
        "next_step",
        "constrain",
        "block_effect",
        "system_effect",
        "connection",
        "system_output",
    ],
)
def test_all_expression_registration_boundaries_apply_actual_root_budget(
    boundary: str,
) -> None:
    @fr.block
    def Equation() -> None:
        u = fr.input("u", (1,))
        x = fr.state("x", (1,))
        d = fr.dstate("d", (1,))
        value = u
        for _ in range(10):
            value = fr.math.sin(value) + fr.math.cos(value)
        match boundary:
            case "dynamics":
                fr.dynamics({x: value})
            case "next_step":
                fr.next_step({d: value})
            case "constrain":
                fr.constrain({x: value})
            case "block_effect":
                fr.effect("audit", value)

    @fr.system
    def AllRoots() -> None:
        block = Equation("equation")
        u = fr.input("u", (1,))
        value = u
        for _ in range(10):
            value = fr.math.sin(value) + fr.math.cos(value)
        match boundary:
            case "system_effect":
                fr.effect("audit", value)
            case "connection":
                value >> block.u
            case "system_output":
                fr.export(y=value)

    with (
        compilation.build_options(compilation.BuildOptions(max_expression_nodes=50)),
        pytest.raises(compilation.BuildBudgetError, match="metric=expression_nodes"),
    ):
        AllRoots.build("Root")
