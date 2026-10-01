"""
线性系统设计模块。

提供 LQR、Lyapunov 方程、极点配置、连续/离散转换等控制器设计工具。
对标 MATLAB: lqr, care, lyap, place, acker, c2d, d2c
"""

from __future__ import annotations

import numpy as np
import scipy.linalg

# ---------------------------------------------------------------------------
# Algebraic Riccati Equation
# ---------------------------------------------------------------------------


def solve_continuous_are(
    A: np.ndarray,
    B: np.ndarray,
    Q: np.ndarray,
    R: np.ndarray,
    N: np.ndarray | None = None,
) -> np.ndarray:
    """
    求解连续时间代数 Riccati 方程 (CARE)。

    A^T P + P A - (P B + N) R^(-1) (B^T P + N^T) + Q = 0

    使用 scipy.linalg.solve_continuous_are。

    Args:
        A: 状态矩阵 (n × n)
        B: 输入矩阵 (n × m)
        Q: 状态权重 (n × n), 半正定
        R: 控制权重 (m × m), 正定
        N: 交叉项 (n × m), 可选

    Returns:
        P: Riccati 方程解 (n × n), 半正定
    """
    A = np.asarray(A, dtype=float)
    B = np.asarray(B, dtype=float)
    Q = np.asarray(Q, dtype=float)
    R = np.asarray(R, dtype=float)
    if N is not None:
        N = np.asarray(N, dtype=float)
    return scipy.linalg.solve_continuous_are(A, B, Q, R, e=None, s=N)


# ---------------------------------------------------------------------------
# LQR
# ---------------------------------------------------------------------------


def lqr(
    A: np.ndarray,
    B: np.ndarray,
    Q: np.ndarray,
    R: np.ndarray,
    N: np.ndarray | None = None,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    连续时间 LQR (Linear Quadratic Regulator)。

    求解: min ∫ (x^T Q x + u^T R u + 2 x^T N u) dt
          s.t. dx = A x + B u

    Args:
        A: 状态矩阵 (n × n)
        B: 输入矩阵 (n × m)
        Q: 状态权重 (n × n), 半正定
        R: 控制权重 (m × m), 正定
        N: 交叉项 (n × m), 可选

    Returns:
        (K, P, E):
            K: 最优反馈增益 (m × n)
            P: Riccati 方程解 (n × n)
            E: 闭环系统特征值 (n,)
    """
    P = solve_continuous_are(A, B, Q, R, N)
    if N is not None:
        K = np.linalg.solve(R, B.T @ P + N.T)
    else:
        K = np.linalg.solve(R, B.T @ P)
    E = np.linalg.eigvals(A - B @ K)
    return K, P, E


# ---------------------------------------------------------------------------
# Lyapunov Equations
# ---------------------------------------------------------------------------


def solve_continuous_lyapunov(A: np.ndarray, Q: np.ndarray) -> np.ndarray:
    """
    求解连续时间 Lyapunov 方程: A P + P A^T + Q = 0

    Args:
        A: 系统矩阵 (n × n)
        Q: 方阵 (n × n)

    Returns:
        P: Lyapunov 解 (n × n)
    """
    return scipy.linalg.solve_continuous_lyapunov(
        np.asarray(A, dtype=float),
        np.asarray(Q, dtype=float),
    )


def solve_discrete_lyapunov(A: np.ndarray, Q: np.ndarray) -> np.ndarray:
    """
    求解离散时间 Lyapunov 方程: A P A^T - P + Q = 0

    Args:
        A: 系统矩阵 (n × n)
        Q: 方阵 (n × n)

    Returns:
        P: Lyapunov 解 (n × n)
    """
    return scipy.linalg.solve_discrete_lyapunov(
        np.asarray(A, dtype=float),
        np.asarray(Q, dtype=float),
        method="direct",
    )


# ---------------------------------------------------------------------------
# Pole Placement
# ---------------------------------------------------------------------------


def acker(A: np.ndarray, B: np.ndarray, p: list[float] | np.ndarray) -> np.ndarray:
    """
    Ackermann 极点配置。

    仅适用于 SISO 系统 (B 为列向量)。

    K = [0 ... 0 1] * C^{-1} * polyval(A, p)
    其中 C 为可控性矩阵。

    Args:
        A: 状态矩阵 (n × n)
        B: 输入矩阵 (n × 1)
        p: 期望闭环极点

    Returns:
        K: 反馈增益 (1 × n)
    """
    A = np.atleast_2d(np.asarray(A, dtype=float))
    B_arr = np.asarray(B, dtype=float)
    if B_arr.ndim == 0:
        B_arr = B_arr.reshape(1)
    p = np.asarray(p, dtype=float)
    n = A.shape[0]

    if B_arr.ndim == 2 and B_arr.shape[1] != 1:
        raise ValueError(
            "acker() only supports SISO systems (B must be a column vector)"
        )

    B_col: np.ndarray = B_arr.reshape(-1, 1)

    # 构造可控性矩阵
    Ctrb = B_col.copy()
    cur = B_col.copy()
    for _ in range(1, n):
        cur = A @ cur
        Ctrb = np.hstack([Ctrb, cur])

    # 特征多项式
    poly = np.poly(p)  # [1, a1, ..., an]
    # polyvalm: poly(A) = A^n + a1*A^(n-1) + ... + an*I
    A_poly = np.zeros_like(A)
    for k, coef in enumerate(poly):
        power = n - k
        if power == 0:
            A_poly += coef * np.eye(n)
        else:
            A_poly += coef * np.linalg.matrix_power(A, power)

    # K = [0 ... 0 1] * C^{-1} * poly(A)
    selector = np.zeros((1, n))
    selector[0, -1] = 1.0
    K = selector @ np.linalg.solve(Ctrb, A_poly)
    return K.reshape(1, -1)


def place(A: np.ndarray, B: np.ndarray, p: list[float] | np.ndarray) -> np.ndarray:
    """
    鲁棒极点配置 (多变量)。

    使用 Kautsky-Nichols-Van Dooren 算法，支持 MIMO。
    内部委托给 scipy.signal.place_poles。

    Args:
        A: 状态矩阵 (n × n)
        B: 输入矩阵 (n × m)
        p: 期望闭环极点

    Returns:
        K: 反馈增益 (m × n)
    """
    import scipy.signal

    A = np.asarray(A, dtype=float)
    B = np.asarray(B, dtype=float)
    p = np.asarray(p, dtype=complex)

    result = scipy.signal.place_poles(A, B, p, method="YT")
    return result.gain_matrix


# ---------------------------------------------------------------------------
# Continuous / Discrete Conversion
# ---------------------------------------------------------------------------


def c2d(
    A: np.ndarray,
    B: np.ndarray,
    C: np.ndarray,
    D: np.ndarray,
    dt: float,
    method: str = "zoh",
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """
    连续 → 离散系统转换（零阶保持器）。

    dx = A x + B u, y = C x + D u
    ↓ (sample at dt)
    x[k+1] = Ad x[k] + Bd u[k], y[k] = Cd x[k] + Dd u[k]

    Args:
        A, B, C, D: 连续系统矩阵
        dt: 采样周期
        method: 'zoh' (零阶保持器, 默认)

    Returns:
        (Ad, Bd, Cd, Dd): 离散系统矩阵
    """
    A = np.asarray(A, dtype=float)
    B = np.asarray(B, dtype=float)
    C = np.asarray(C, dtype=float)
    D = np.asarray(D, dtype=float)

    n = A.shape[0]
    m = B.shape[1]

    if method == "zoh":
        # 使用矩阵指数法
        # M = [[A, B], [0, 0]]
        M = np.block([[A, B], [np.zeros((m, n)), np.zeros((m, m))]])
        expM = scipy.linalg.expm(M * dt)
        Ad = expM[:n, :n]
        Bd = expM[:n, n:]
        Cd = C.copy()
        Dd = D.copy()
        return Ad, Bd, Cd, Dd
    else:
        raise ValueError(f"Unknown method '{method}'. Use 'zoh'.")


def d2c(
    A: np.ndarray,
    B: np.ndarray,
    C: np.ndarray,
    D: np.ndarray,
    dt: float,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """
    离散 → 连续系统转换。

    x[k+1] = Ad x[k] + Bd u[k] → dx = A x + B u

    使用对数矩阵法: A = (1/dt) * logm(Ad)

    Args:
        A, B, C, D: 离散系统矩阵
        dt: 采样周期

    Returns:
        (Ac, Bc, Cc, Dc): 连续系统矩阵
    """
    A = np.asarray(A, dtype=float)

    Ac = scipy.linalg.logm(A) / dt

    # 使用积分方法反推 B
    # B = inv(A) * (Ad - I) * (∫₀ᵈᵗ exp(A τ) dτ)⁻¹ * Bd
    n = A.shape[0]
    eye_n = np.eye(n)

    # ∫ exp(A τ) dτ from 0 to dt
    M = np.block([[Ac, eye_n], [np.zeros((n, n)), np.zeros((n, n))]])
    expM = scipy.linalg.expm(M * dt)
    Phi = expM[:n, n:]  # = ∫ exp(A τ) dτ

    Bd = np.asarray(B, dtype=float)
    Bc = np.linalg.solve(Phi, Bd)

    Cc = np.asarray(C, dtype=float).copy()
    Dc = np.asarray(D, dtype=float).copy()
    return Ac, Bc, Cc, Dc
