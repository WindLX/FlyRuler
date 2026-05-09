"""
线性系统变换模块。

提供相似变换、平衡实现等状态空间变换工具。
对标 MATLAB: ss2ss, balreal, canon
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
    相似变换: x = T * z.

    变换后: A_tilde = T^(-1)*A*T, B_tilde = T^(-1)*B, C_tilde = C*T, D_tilde = D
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
    平衡实现 (Balanced Realization)。

    找到 T 使得可控 Gramian 与可观 Gramian 相等且对角:
        Wc = Wo = diag(hsv)

    Returns: (A_bal, B_bal, C_bal, T, hsv)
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
