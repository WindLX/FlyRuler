"""标准线性系统工程函数：可控性、连续 LQR 与连续/离散转换。

运行：``python packages/fly_ruler/examples/std/linear_system.py [--output 目录]``。
预期：二阶系统可控，LQR 闭环极点实部为负，ZOH 离散化步长为 0.1 秒。
"""

from __future__ import annotations

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from fly_ruler_std.libs.linear_system import (
    c2d,
    controllability_matrix,
    is_controllable,
    lqr,
    poles,
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, help="保存结果文本的目录；省略时自动清理"
    )
    args = parser.parse_args()
    with TemporaryDirectory(prefix="flyruler-linear-system-") as temporary:
        output_dir = args.output or Path(temporary)
        output_dir.mkdir(parents=True, exist_ok=True)
        A = np.array([[0.0, 1.0], [-2.0, -3.0]])
        B = np.array([[0.0], [1.0]])
        Q = np.diag([4.0, 1.0])
        R = np.array([[1.0]])
        rank_matrix = controllability_matrix(A, B)
        if not is_controllable(A, B):
            raise RuntimeError("给定状态空间模型不可控")
        gain, _, _ = lqr(A, B, Q, R)
        closed_loop_poles = poles(A - B @ gain)
        Ad, Bd, _, _ = c2d(A, B, np.eye(2), np.zeros((2, 1)), 0.1)
        if not np.all(np.real(closed_loop_poles) < 0.0):
            raise RuntimeError("LQR 闭环未稳定")
        report = (
            f"可控矩阵秩：{np.linalg.matrix_rank(rank_matrix)}\n"
            f"LQR 增益：{gain.tolist()}\n闭环极点：{closed_loop_poles.tolist()}\n"
            f"Ad(0.1s)：{Ad.tolist()}\nBd(0.1s)：{Bd.tolist()}\n"
        )
        (output_dir / "linear-system.txt").write_text(report, encoding="utf-8")
        print(report, end="")


if __name__ == "__main__":
    main()
