"""保留 MX 线性求解叶函数，使 SX 调用方也能继续 AD。"""

import casadi as ca


def build_linear_solver(size: int, n_rhs: int) -> ca.Function:
    """使用原生 QR 求解，保留调用而不把求解器展开到 SX。

    MX 的默认 QR 求解器没有 eval_sx。此函数边界让值和导数继续使用
    同一个可生成 C 的 MX 求解器，不改为显式逆或冻结任何系数。
    """
    matrix = ca.MX.sym("matrix", size, size)
    rhs = ca.MX.sym("rhs", size, n_rhs)
    return ca.Function(
        "linear_solve", [matrix, rhs], [ca.solve(matrix, rhs)], {"never_inline": True}
    )


__all__: list[str] = []
