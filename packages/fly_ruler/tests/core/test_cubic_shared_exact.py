"""用 binary64 字面量的精确有理数图验证共享轴，而非取小步长近似接缝。"""

from fractions import Fraction
from functools import lru_cache

import casadi as ca
import numpy as np
import pytest
from fly_ruler_core.codegen.casadi.resources import (
    _build_cubic_recurrence,
    _build_shared_cubic_axis,
)


def exact_jet(expression, face, probe, constants):
    """标量 SX 图的二阶有理数 jet；分支在面的一侧选择，值仍在面上。"""
    zero = (Fraction(0),) * 3

    @lru_cache(maxsize=None)
    def visit(node, at):
        if node.is_constant():
            return (Fraction(float(node)), zero[0], zero[0])
        if node.is_symbolic():
            return (
                (constants[node.name()], Fraction(0), Fraction(0))
                if node.name() in constants
                else (at, Fraction(1), Fraction(0))
            )
        op = node.op()
        a = visit(node.dep(0), at)
        if op == ca.OP_NEG:
            return tuple(-x for x in a)
        if op == ca.OP_INV:
            assert a[1:] == zero[1:]
            assert a[0] > 0
            return (1 / a[0], Fraction(0), Fraction(0))
        if op == ca.OP_TWICE:
            return tuple(2 * x for x in a)
        b = a if op == ca.OP_SQ else visit(node.dep(1), at)
        if op == ca.OP_DIV:
            assert b[1:] == zero[1:]
            assert b[0] > 0
            return tuple(x / b[0] for x in a)
        if op == ca.OP_ADD:
            return tuple(x + y for x, y in zip(a, b, strict=True))
        if op == ca.OP_SUB:
            return tuple(x - y for x, y in zip(a, b, strict=True))
        if op in (ca.OP_MUL, ca.OP_SQ):
            return (
                a[0] * b[0],
                a[1] * b[0] + a[0] * b[1],
                a[2] * b[0] + 2 * a[1] * b[1] + a[0] * b[2],
            )
        if op in (ca.OP_FMAX, ca.OP_FMIN):
            p, q = visit(node.dep(0), probe)[0], visit(node.dep(1), probe)[0]
            return a if (p >= q if op == ca.OP_FMAX else p <= q) else b
        raise AssertionError(f"精确图解释器缺少操作：{op}")

    return visit(expression, face)


@pytest.mark.parametrize("count", [4, 7])
@pytest.mark.parametrize("linear", [False, True])
@pytest.mark.parametrize("mirror", [False, True])
def test_shared_axis_exact_real_c1_after_casadi_folding(count, linear, mirror):
    # 分母在实际函数边界内是符号 knot 差。以精确有理数绑定 binary64
    # knots，不能先在测试侧把差/倒数变成浮点数，否则会改变待证图。
    from scipy.interpolate import make_interp_spline

    nodes = np.array([-0.8, -0.2, 0.1, 0.3, 0.6, 0.9, 1.4])
    if count == 4:
        nodes = nodes[[0, 2, 4, 6]]
    knots = make_interp_spline(nodes, np.sin(nodes), k=3).t
    breaks = np.unique(knots)
    coefficients = np.array([0.13, -0.4, 0.7, 1.2, -0.6, 0.2, 0.8])[:count]
    # 核对实际 wrapper 序列化后的闭包：单 span 也保留六 knot 输入，
    # 递推体中的浮点字面量仅为代数整数，不含任何预折叠逆宽。
    axis = _build_shared_cubic_axis(
        "compiled_axis", np.concatenate(([float(linear)], knots))
    )
    body = ca.Function.deserialize(axis.serialize()).find_function(
        "compiled_axis_recurrence"
    )
    assert body.n_in() == 2 and body.numel_in(1) == 6
    constants_in_body = {
        body.instruction_constant(i)
        for i in range(body.n_instructions())
        if body.instruction_id(i) == ca.OP_CONST
    }
    assert constants_in_body <= {0.0, 1.0, 2.0, 3.0}
    recurrence = _build_cubic_recurrence(
        "exact_recurrence", linear=linear, preserve_call=False
    )
    restored = ca.Function.deserialize(recurrence.serialize())
    x, k = ca.SX.sym("x"), ca.SX.sym("knots", 6)
    q = -x if mirror else x
    t = ca.fmin(ca.fmax(q, nodes[0]), nodes[-1]) if linear else q
    prepared = restored(t, k)
    weights = prepared[:4] + (q - t) * prepared[4:] if linear else prepared
    for node in nodes:
        face = Fraction(float(-node if mirror else node))
        jets = []
        for side in [-1, 1]:
            probe = face + side * Fraction(1, 1000)
            physical = float(-probe if mirror else probe)
            cell = int(
                np.clip(
                    np.searchsorted(breaks, physical, side="right") - 1,
                    0,
                    len(breaks) - 2,
                )
            )
            constants = {
                f"knots_{i}": Fraction(float(v))
                for i, v in enumerate(knots[cell + 1 : cell + 7])
            }
            value = ca.dot(ca.DM(coefficients[cell : cell + 4]), weights)
            jets.append(exact_jet(value, face, probe, constants))
        assert jets[0][:2] == jets[1][:2]
        if not linear or node not in (nodes[0], nodes[-1]):
            assert jets[0][2] == jets[1][2]
