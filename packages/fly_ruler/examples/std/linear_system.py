"""标准线性系统工程函数：可控性、连续 LQR 与连续/离散转换。

运行：``python packages/fly_ruler/examples/std/linear_system.py [--output 目录]``。
预期：二阶系统可控，LQR 闭环极点实部为负，ZOH 离散化步长为 0.1 秒；
脚本把可控矩阵秩、LQR 增益、闭环极点与 ``Ad``、``Bd`` 写入
``linear-system.txt`` 并打印到标准输出。

示例中的状态与输入都无量纲，时间单位为秒；矩阵接口直接接收并返回
NumPy 数组，与 Signal 表达式无关，因此这里调用 ``fly_ruler_std.libs`` 的函数。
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
        # #region 05-linear-1
        # 被控对象是二阶线性系统 x' = A x + B u：A 的极点为 -1 与 -2，
        # 开环稳定但偏慢，下面用 LQR 把它推到更靠左的闭环位置。
        A = np.array([[0.0, 1.0], [-2.0, -3.0]])
        B = np.array([[0.0], [1.0]])
        # Q 是状态权重（位置 4、速度 1），R 是输入权重；权重越大表示
        # 该通道越“贵”，LQR 会相应减少它的偏差或控制量。
        Q = np.diag([4.0, 1.0])
        R = np.array([[1.0]])
        # 能控性矩阵 [B, AB] 满秩时系统完全能控，这里秩等于状态维数 2。
        rank_matrix = controllability_matrix(A, B)
        if not is_controllable(A, B):
            raise RuntimeError("给定状态空间模型不可控")
        # lqr 解连续代数 Riccati 方程，返回三元组：
        # 最优增益 gain、Riccati 解与闭环极点；这里只取增益。
        gain, _, _ = lqr(A, B, Q, R)
        # 闭环矩阵 A - B·K 的极点决定闭环响应快慢；实部为负即渐近稳定。
        closed_loop_poles = poles(A - B @ gain)
        # 零阶保持离散化，采样周期 0.1 s，得到 Ad 与 Bd；
        # C、D 这里取单位阵与零阵，只关心状态与输入通道。
        Ad, Bd, _, _ = c2d(A, B, np.eye(2), np.zeros((2, 1)), 0.1)
        if not np.all(np.real(closed_loop_poles) < 0.0):
            raise RuntimeError("LQR 闭环未稳定")
        # 把可核验的数值拼成报告，写入 --output 指定目录或自动清理的临时目录。
        report = (
            f"可控矩阵秩：{np.linalg.matrix_rank(rank_matrix)}\n"
            f"LQR 增益：{gain.tolist()}\n闭环极点：{closed_loop_poles.tolist()}\n"
            f"Ad(0.1s)：{Ad.tolist()}\nBd(0.1s)：{Bd.tolist()}\n"
        )
        (output_dir / "linear-system.txt").write_text(report, encoding="utf-8")
        print(report, end="")


# #endregion 05-linear-1


if __name__ == "__main__":
    main()
