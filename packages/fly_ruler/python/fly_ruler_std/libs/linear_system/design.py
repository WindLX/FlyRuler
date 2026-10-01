"""
线性系统设计模块。

提供 LQR、Lyapunov 方程、极点配置与连续/离散转换等控制器设计工具，
对标 MATLAB: lqr, care, lyap, place, acker, c2d, d2c。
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

    方程为 `A^T P + P A - (P B + N) R^(-1) (B^T P + N^T) + Q = 0`，
    内部委托 `scipy.linalg.solve_continuous_are`。

    Args:
        A: 状态矩阵 (n × n)。
        B: 输入矩阵 (n × m)。
        Q: 状态权重 (n × n)，半正定。
        R: 控制权重 (m × m)，正定。
        N: 交叉项 (n × m)，可选，默认 `None`。

    Returns:
        `P`: Riccati 方程解 (n × n)，半正定。

    Examples:
        ```python
        import numpy as np
        from fly_ruler_std.libs.linear_system import solve_continuous_are

        A = np.array([[0.0, 1.0], [-2.0, -3.0]])
        B = np.array([[0.0], [1.0]])
        Q = np.eye(2)
        R = np.eye(1)
        solve_continuous_are(A, B, Q, R)
        ```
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
    求解连续时间 LQR (Linear Quadratic Regulator)。

    求解问题:

        min ∫ (x^T Q x + u^T R u + 2 x^T N u) dt
        s.t. dx = A x + B u

    Args:
        A: 状态矩阵 (n × n)。
        B: 输入矩阵 (n × m)。
        Q: 状态权重 (n × n)，半正定。
        R: 控制权重 (m × m)，正定。
        N: 交叉项 (n × m)，可选，默认 `None`。

    Returns:
        (K, P, E): `K` 为最优反馈增益 (m × n)，`P` 为 Riccati 方程解
        (n × n)，`E` 为闭环系统特征值 (n,)。

    Examples:
        ```python
        import numpy as np
        from fly_ruler_std.libs.linear_system import lqr

        A = np.array([[0.0, 1.0], [-2.0, -3.0]])
        B = np.array([[0.0], [1.0]])
        K, P, E = lqr(A, B, np.eye(2), np.eye(1))
        ```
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
    求解连续时间 Lyapunov 方程 `A P + P A^T + Q = 0`。

    Args:
        A: 系统矩阵 (n × n)。
        Q: 方阵 (n × n)。

    Returns:
        `P`: Lyapunov 解 (n × n)。

    Examples:
        ```python
        import numpy as np
        from fly_ruler_std.libs.linear_system import solve_continuous_lyapunov

        A = np.array([[0.0, 1.0], [-2.0, -3.0]])
        solve_continuous_lyapunov(A, -np.eye(2))
        ```
    """
    return scipy.linalg.solve_continuous_lyapunov(
        np.asarray(A, dtype=float),
        np.asarray(Q, dtype=float),
    )


def solve_discrete_lyapunov(A: np.ndarray, Q: np.ndarray) -> np.ndarray:
    """
    求解离散时间 Lyapunov 方程 `A P A^T - P + Q = 0`。

    Args:
        A: 系统矩阵 (n × n)。
        Q: 方阵 (n × n)。

    Returns:
        `P`: Lyapunov 解 (n × n)。

    Examples:
        ```python
        import numpy as np
        from fly_ruler_std.libs.linear_system import solve_discrete_lyapunov

        A = np.array([[0.9, 0.0], [0.0, 0.8]])
        solve_discrete_lyapunov(A, np.eye(2))
        ```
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
    使用 Ackermann 公式配置极点。

    仅适用于 SISO 系统（`B` 为列向量），按下式计算：

        K = [0 ... 0 1] * C^{-1} * polyval(A, p)

    其中 `C` 为可控性矩阵。

    Args:
        A: 状态矩阵 (n × n)。
        B: 输入矩阵 (n × 1)。
        p: 期望闭环极点，长度必须为 n。

    Returns:
        `K`: 反馈增益 (1 × n)。

    Raises:
        ValueError: `B` 不是列向量（非 SISO 系统）时抛出。

    Examples:
        ```python
        import numpy as np
        from fly_ruler_std.libs.linear_system import acker

        A = np.array([[0.0, 1.0], [-2.0, -3.0]])
        B = np.array([[0.0], [1.0]])
        acker(A, B, [-1.0, -2.0])
        ```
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
    使用鲁棒算法配置多变量系统极点。

    采用 Kautsky-Nichols-Van Dooren 算法，支持 MIMO，内部委托
    `scipy.signal.place_poles`。

    Args:
        A: 状态矩阵 (n × n)。
        B: 输入矩阵 (n × m)。
        p: 期望闭环极点，长度为 n。

    Returns:
        `K`: 反馈增益 (m × n)。

    Examples:
        ```python
        import numpy as np
        from fly_ruler_std.libs.linear_system import place

        A = np.array([[0.0, 1.0], [-2.0, -3.0]])
        B = np.array([[0.0], [1.0]])
        place(A, B, [-1.0, -2.0])
        ```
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
    把连续系统转换为离散系统（默认零阶保持器）。

    连续系统 `dx = A x + B u, y = C x + D u` 以步长 `dt` 采样后得到
    `x[k+1] = Ad x[k] + Bd u[k], y[k] = Cd x[k] + Dd u[k]`。

    Args:
        A: 连续状态矩阵 (n × n)。
        B: 连续输入矩阵 (n × m)。
        C: 连续输出矩阵 (p × n)。
        D: 连续直馈矩阵 (p × m)。
        dt: 采样周期 (s)。
        method: 离散化方法，目前仅支持 `'zoh'` (零阶保持器，默认)。

    Returns:
        (Ad, Bd, Cd, Dd): 离散系统矩阵。

    Raises:
        ValueError: `method` 不是 `'zoh'` 时抛出。

    Examples:
        ```python
        import numpy as np
        from fly_ruler_std.libs.linear_system import c2d

        A = np.array([[0.0, 1.0], [-2.0, -3.0]])
        B = np.array([[0.0], [1.0]])
        C = np.array([[1.0, 0.0]])
        D = np.array([[0.0]])
        Ad, Bd, Cd, Dd = c2d(A, B, C, D, 0.01)
        ```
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
    把离散系统转换为连续系统。

    以对数矩阵法从 `x[k+1] = Ad x[k] + Bd u[k]` 反推 `dx = A x + B u`，
    其中 `A = (1/dt) * logm(Ad)`。

    Args:
        A: 离散状态矩阵 (n × n)。
        B: 离散输入矩阵 (n × m)。
        C: 离散输出矩阵 (p × n)。
        D: 离散直馈矩阵 (p × m)。
        dt: 采样周期 (s)。

    Returns:
        (Ac, Bc, Cc, Dc): 连续系统矩阵。

    Examples:
        ```python
        import numpy as np
        from fly_ruler_std.libs.linear_system import d2c

        A = np.array([[0.9, 0.0], [0.0, 0.8]])
        B = np.array([[1.0], [1.0]])
        C = np.array([[1.0, 0.0]])
        D = np.array([[0.0]])
        Ac, Bc, Cc, Dc = d2c(A, B, C, D, 0.01)
        ```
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


__all__ = [
    "solve_continuous_are",
    "lqr",
    "solve_continuous_lyapunov",
    "solve_discrete_lyapunov",
    "acker",
    "place",
    "c2d",
    "d2c",
]
