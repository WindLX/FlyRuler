"""
线性系统变换模块。

提供相似变换与平衡实现等状态空间变换工具，
对标 MATLAB: ss2ss, balreal, canon。
"""

from __future__ import annotations

import numpy as np
import scipy.linalg


def similarity_transform(
    A: np.ndarray,
    B: np.ndarray,
    C: np.ndarray,
    D: np.ndarray | None,
    T: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray | None]:
    """
    对状态空间做相似变换 `x = T * z`。

    变换关系为 `A_tilde = T^(-1)*A*T`、`B_tilde = T^(-1)*B`、
    `C_tilde = C*T`、`D_tilde = D`。

    Args:
        A: 状态矩阵 (n × n)。
        B: 输入矩阵 (n × m)。
        C: 输出矩阵 (p × n)。
        D: 直馈矩阵 (p × m)；为 `None` 时表示系统没有直馈项。
        T: 非奇异变换矩阵 (n × n)。

    Returns:
        (A_tilde, B_tilde, C_tilde, D_tilde): 变换后的状态空间矩阵；
        `D_tilde` 在 `D` 为 `None` 时同样为 `None`。

    Examples:
        ```python
        import numpy as np
        from fly_ruler_std.libs.linear_system import similarity_transform

        A = np.array([[0.0, 1.0], [-2.0, -3.0]])
        B = np.array([[0.0], [1.0]])
        C = np.array([[1.0, 0.0]])
        D = np.array([[0.0]])
        similarity_transform(A, B, C, D, np.eye(2))
        ```
    """
    A = np.asarray(A, dtype=float)
    B = np.asarray(B, dtype=float)
    C = np.asarray(C, dtype=float)
    T_inv = np.linalg.inv(T)
    A_tilde = T_inv @ A @ T
    B_tilde = T_inv @ B
    C_tilde = C @ T
    D_tilde = D.copy() if D is not None else None
    return A_tilde, B_tilde, C_tilde, D_tilde


def balreal(
    A: np.ndarray,
    B: np.ndarray,
    C: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """
    计算平衡实现 (Balanced Realization)。

    求变换矩阵 `T` 使可控 Gramian 与可观 Gramian 相等且对角：
    `Wc = Wo = diag(hsv)`。

    Args:
        A: 状态矩阵 (n × n)。
        B: 输入矩阵 (n × m)。
        C: 输出矩阵 (p × n)。

    Returns:
        (A_bal, B_bal, C_bal, T, hsv): 平衡实现矩阵、变换矩阵 `T` (n × n)
        与 Hankel 奇异值 `hsv` (n,)。

    Examples:
        ```python
        import numpy as np
        from fly_ruler_std.libs.linear_system import balreal

        A = np.array([[0.0, 1.0], [-2.0, -3.0]])
        B = np.array([[0.0], [1.0]])
        C = np.array([[1.0, 0.0]])
        A_bal, B_bal, C_bal, T, hsv = balreal(A, B, C)
        ```
    """
    A = np.asarray(A, dtype=float)
    B = np.asarray(B, dtype=float)
    C = np.asarray(C, dtype=float)

    Wc = scipy.linalg.solve_continuous_lyapunov(A, -B @ B.T)
    Wo = scipy.linalg.solve_continuous_lyapunov(A.T, -C.T @ C)

    Lc, Uc = np.linalg.eigh(Wc)
    Lc = np.maximum(Lc, 0)
    mask = Lc > 1e-12
    Lc = Lc[mask]
    Uc = Uc[:, mask]
    T_c = Uc @ np.diag(np.sqrt(Lc))

    R = T_c.T @ Wo @ T_c
    Lh, Uh = np.linalg.eigh(R)
    Lh = np.maximum(Lh, 0)
    order = np.argsort(-Lh)
    Lh = Lh[order]
    Uh = Uh[:, order]

    hsv = np.sqrt(Lh)
    T = T_c @ Uh @ np.diag(1.0 / (np.sqrt(np.maximum(Lh, 1e-16)) + 1e-16))
    T_inv = np.linalg.inv(T)

    A_bal = T_inv @ A @ T
    B_bal = T_inv @ B
    C_bal = C @ T
    return A_bal, B_bal, C_bal, T, hsv


__all__ = [
    "similarity_transform",
    "balreal",
]
