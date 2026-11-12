"""单一声明选项入口的预算、编码与作用域行为。"""

import numpy as np
import pytest
from fly_ruler_core import api as fr
from fly_ruler_core import compiler, runtime, targets


@fr.block
def _Values(values):
    p = fr.param("p", default=values)
    result = p
    for _ in range(4):
        result = result + p
    fr.output("y", result)


@fr.system
def _System(values):
    b = _Values("values", values)
    fr.export(y=b.y)


def test_one_options_scope_controls_budget_and_asset_encoding():
    values = np.arange(4.0)
    with fr.build_options(
        fr.BuildOptions(max_expression_nodes=100, externalize_threshold=0)
    ):
        declaration = _System.build("Root", values)
    assert declaration.assets
    model = runtime.bind(
        compiler.compile(compiler.prepare(declaration), target=targets.numpy)
    )
    result = model.discrete_fn(
        0.0, model.x.build(), model.xd.build(), model.u.build(), model.p.default()
    )
    np.testing.assert_array_equal(model.to_numpy(result.y).reshape(-1), 5 * values)
    with (
        fr.build_options(
            fr.BuildOptions(max_expression_nodes=2, externalize_threshold=0)
        ),
        pytest.raises(fr.BuildBudgetError),
    ):
        _System.build("TooLarge", values)
    # 失败后恢复外层默认值，不能把较低预算或外置策略泄漏到下一模型。
    assert not _System.build("Healthy", values).assets


def test_options_cannot_change_during_a_nested_subsystem():
    @fr.system
    def Child():
        with (
            pytest.raises(RuntimeError, match="outside an active declaration"),
            fr.build_options(fr.BuildOptions(externalize_threshold=100)),
        ):
            raise AssertionError("active declaration must reject the scope")
        b = _Values("values", np.arange(4.0))
        fr.export(y=b.y)

    @fr.system
    def Root():
        child = Child("child")
        sibling = _Values("sibling", np.full(4, 2.0))
        fr.export(child=child.y, sibling=sibling.y)

    with fr.build_options(fr.BuildOptions(externalize_threshold=0)):
        declaration = Root.build("Root")
    model = runtime.bind(
        compiler.compile(compiler.prepare(declaration), target=targets.numpy)
    )
    result = model.discrete_fn(
        0.0, model.x.build(), model.xd.build(), model.u.build(), model.p.default()
    )
    observed = model.y.read(result.y)
    np.testing.assert_array_equal(observed["child"], 5 * np.arange(4.0))
    np.testing.assert_array_equal(observed["sibling"], np.full(4, 10.0))
    assert len(declaration.assets) == 2
