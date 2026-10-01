"""
线性系统分析模块。

提供可控性、可观性、稳定性分析与极点/零点计算工具，
对标 MATLAB: ctrb, obsv, eig, tzero, dcgain, gram, isstable。
"""

from __future__ import annotations

import numpy as np
import scipy.linalg


def controllability_matrix(A: np.ndarray, B: np.ndarray) -> np.ndarray:
    """
    构造可控性矩阵 `C = [B, AB, A^2*B, ..., A^(n-1)*B]`。

    Args:
        A: 状态矩阵 (n × n)。
        B: 输入矩阵 (n × m)。

    Returns:
        可控性矩阵 (n × n*m)。

    Examples:
        ```python
        import numpy as np
        from fly_ruler_std.libs.linear_system import controllability_matrix

        A = np.array([[0.0, 1.0], [-2.0, -3.0]])
        B = np.array([[0.0], [1.0]])
        controllability_matrix(A, B)
        ```
    """
    A = np.atleast_2d(np.asarray(A, dtype=float))
    B = np.atleast_2d(np.asarray(B, dtype=float))
    n = A.shape[0]
    cols = [B]
    for _i in range(1, n):
        cols.append(A @ cols[-1])
    return np.hstack(cols)


def observability_matrix(A: np.ndarray, C: np.ndarray) -> np.ndarray:
    """
    构造可观性矩阵 `O = [C; C*A; C*A^2; ...; C*A^(n-1)]`。

    Args:
        A: 状态矩阵 (n × n)。
        C: 输出矩阵 (p × n)。

    Returns:
        可观性矩阵 (n*p × n)。

    Examples:
        ```python
        import numpy as np
        from fly_ruler_std.libs.linear_system import observability_matrix

        A = np.array([[0.0, 1.0], [-2.0, -3.0]])
        C = np.array([[1.0, 0.0]])
        observability_matrix(A, C)
        ```
    """
    A = np.atleast_2d(np.asarray(A, dtype=float))
    C = np.atleast_2d(np.asarray(C, dtype=float))
    n = A.shape[0]
    rows = [C]
    cur = C
    for _ in range(1, n):
        cur = cur @ A
        rows.append(cur)
    return np.vstack(rows)


def is_controllable(A: np.ndarray, B: np.ndarray, tol: float = 1e-9) -> bool:
    """测试 (A, B) 是否可控，判据为 `rank(ctrb) == n`。

    Args:
        A: 状态矩阵 (n × n)。
        B: 输入矩阵 (n × m)。
        tol: 秩判定的相对容差，默认 `1e-9`。

    Returns:
        可控时返回 `True`，否则返回 `False`。

    Examples:
        ```python
        import numpy as np
        from fly_ruler_std.libs.linear_system import is_controllable

        A = np.array([[0.0, 1.0], [-2.0, -3.0]])
        B = np.array([[0.0], [1.0]])
        is_controllable(A, B)
        ```
    """
    A = np.asarray(A, dtype=float)
    n = A.shape[0]
    C = controllability_matrix(A, B)
    return np.linalg.matrix_rank(C, tol * max(C.shape)) == n


def is_observable(A: np.ndarray, C: np.ndarray, tol: float = 1e-9) -> bool:
    """测试 (A, C) 是否可观，判据为 `rank(obsv) == n`。

    Args:
        A: 状态矩阵 (n × n)。
        C: 输出矩阵 (p × n)。
        tol: 秩判定的相对容差，默认 `1e-9`。

    Returns:
        可观时返回 `True`，否则返回 `False`。

    Examples:
        ```python
        import numpy as np
        from fly_ruler_std.libs.linear_system import is_observable

        A = np.array([[0.0, 1.0], [-2.0, -3.0]])
        C = np.array([[1.0, 0.0]])
        is_observable(A, C)
        ```
    """
    A = np.asarray(A, dtype=float)
    n = A.shape[0]
    obs_mat = observability_matrix(A, C)
    return np.linalg.matrix_rank(obs_mat, tol * max(obs_mat.shape)) == n


def is_stabilizable(A: np.ndarray, B: np.ndarray, tol: float = 1e-9) -> bool:
    """
    测试 (A, B) 是否可镇定。

    等价于所有不可控模态的实部均小于 0，使用 PBH 秩检验。

    Args:
        A: 状态矩阵 (n × n)。
        B: 输入矩阵 (n × m)。
        tol: 秩判定的容差，默认 `1e-9`。

    Returns:
        可镇定时返回 `True`，否则返回 `False`。

    Examples:
        ```python
        import numpy as np
        from fly_ruler_std.libs.linear_system import is_stabilizable

        A = np.array([[0.0, 1.0], [-2.0, -3.0]])
        B = np.array([[0.0], [1.0]])
        is_stabilizable(A, B)
        ```
    """
    A = np.asarray(A, dtype=float)
    B = np.asarray(B, dtype=float)
    n = A.shape[0]

    eigvals = np.linalg.eigvals(A)
    eye_n = np.eye(n)
    for lam in eigvals:
        if lam.real >= 0:
            M = np.hstack([A - lam * eye_n, B])
            r = np.linalg.matrix_rank(M, tol)
            if r < n:
                return False
    return True


def is_detectable(A: np.ndarray, C: np.ndarray, tol: float = 1e-9) -> bool:
    """
    测试 (A, C) 是否可检测。

    等价于所有不可观模态的实部均小于 0，使用 PBH 秩检验。

    Args:
        A: 状态矩阵 (n × n)。
        C: 输出矩阵 (p × n)。
        tol: 秩判定的容差，默认 `1e-9`。

    Returns:
        可检测时返回 `True`，否则返回 `False`。

    Examples:
        ```python
        import numpy as np
        from fly_ruler_std.libs.linear_system import is_detectable

        A = np.array([[0.0, 1.0], [-2.0, -3.0]])
        C = np.array([[1.0, 0.0]])
        is_detectable(A, C)
        ```
    """
    A = np.asarray(A, dtype=float)
    C = np.asarray(C, dtype=float)
    n = A.shape[0]

    eigvals = np.linalg.eigvals(A)
    eye_n = np.eye(n)
    for lam in eigvals:
        if lam.real >= 0:
            M = np.vstack([A - lam * eye_n, C])
            r = np.linalg.matrix_rank(M, tol)
            if r < n:
                return False
    return True


def poles(A: np.ndarray) -> np.ndarray:
    """返回系统极点，即 `A` 的特征值。

    Args:
        A: 状态矩阵 (n × n)。

    Returns:
        极点数组 (n,)。

    Examples:
        ```python
        import numpy as np
        from fly_ruler_std.libs.linear_system import poles

        poles(np.array([[0.0, 1.0], [-2.0, -3.0]]))
        ```
    """
    return np.linalg.eigvals(np.asarray(A, dtype=float))


def dc_gain(A: np.ndarray, B: np.ndarray, C: np.ndarray, D: np.ndarray) -> np.ndarray:
    """
    计算 DC 增益（稳态增益）`-C*A^(-1)*B + D`。

    仅当 `A` 可逆时该式有定义。

    Args:
        A: 状态矩阵 (n × n)，必须可逆。
        B: 输入矩阵 (n × m)。
        C: 输出矩阵 (p × n)。
        D: 直馈矩阵 (p × m)。

    Returns:
        DC 增益矩阵 (p × m)。

    Examples:
        ```python
        import numpy as np
        from fly_ruler_std.libs.linear_system import dc_gain

        A = np.array([[0.0, 1.0], [-2.0, -3.0]])
        B = np.array([[0.0], [1.0]])
        C = np.array([[1.0, 0.0]])
        D = np.array([[0.0]])
        dc_gain(A, B, C, D)
        ```
    """
    A = np.asarray(A, dtype=float)
    B = np.asarray(B, dtype=float)
    C = np.asarray(C, dtype=float)
    D = np.asarray(D, dtype=float)
    return -C @ np.linalg.solve(A, B) + D


def is_stable(A: np.ndarray, tol: float = 1e-9) -> bool:
    """测试连续系统是否稳定，判据为所有 `Re(lambda_i) < tol`。

    Args:
        A: 状态矩阵 (n × n)。
        tol: 实部阈值，默认 `1e-9`。

    Returns:
        稳定时返回 `True`，否则返回 `False`。

    Examples:
        ```python
        import numpy as np
        from fly_ruler_std.libs.linear_system import is_stable

        is_stable(np.array([[0.0, 1.0], [-2.0, -3.0]]))
        ```
    """
    p = poles(A)
    return bool(np.all(np.real(p) < tol))


def stability_margins(A: np.ndarray) -> dict[str, float]:
    """
    计算连续系统的稳定裕度信息。

    Args:
        A: 状态矩阵 (n × n)。

    Returns:
        稳定裕度字典，键为 `real_min`（最负实部）、`real_max`（最靠近虚轴的
        实部）、`damping_min`（最小阻尼比）与 `spectral_radius`（谱半径）。

    Examples:
        ```python
        import numpy as np
        from fly_ruler_std.libs.linear_system import stability_margins

        stability_margins(np.array([[0.0, 1.0], [-2.0, -3.0]]))
        ```
    """
    p = poles(A)
    reals = np.real(p)

    # 阻尼比: -real / |p|
    omega = np.abs(p)
    damping = np.where(omega > 0, -reals / omega, 1.0)

    return {
        "real_min": float(np.min(reals)),
        "real_max": float(np.max(reals)),
        "damping_min": float(np.min(damping)),
        "spectral_radius": float(np.max(omega)),
    }


def zeros(
    A: np.ndarray, B: np.ndarray, C: np.ndarray, D: np.ndarray, tol: float = 1e-9
) -> np.ndarray | None:
    """
    计算传输零点。

    对 Rosenbrock 系统矩阵做广义特征值分解：
    `zeros = eig([A B; C D], [I 0; 0 0])`。仅适用于方阵系统 (p == m)。

    Args:
        A: 状态矩阵 (n × n)。
        B: 输入矩阵 (n × m)。
        C: 输出矩阵 (p × n)。
        D: 直馈矩阵 (p × m)，p 必须等于 m。
        tol: 保留参数，当前实现未使用，默认 `1e-9`。

    Returns:
        有限零点数组；非方阵系统、无有限零点或分解失败时返回 `None`。

    Examples:
        ```python
        import numpy as np
        from fly_ruler_std.libs.linear_system import zeros

        A = np.array([[0.0, 1.0], [-2.0, -3.0]])
        B = np.array([[0.0], [1.0]])
        C = np.array([[1.0, 0.0]])
        D = np.array([[0.0]])
        zeros(A, B, C, D)
        ```
    """
    A = np.asarray(A, dtype=float)
    B = np.asarray(B, dtype=float)
    C = np.asarray(C, dtype=float)
    D = np.asarray(D, dtype=float)

    p, m = D.shape
    if p != m:
        return None

    n = A.shape[0]
    # Rosenbrock system matrix
    Z = np.block([[A, B], [C, D]])
    W = np.block([[np.eye(n), np.zeros((n, p))], [np.zeros((p, n)), np.zeros((p, p))]])

    try:
        zvals = scipy.linalg.eigvals(Z, W)
        # 过滤掉无穷大特征值
        finite = np.isfinite(zvals)
        if not np.any(finite):
            return np.array([])
        return zvals[finite]
    except scipy.linalg.LinAlgError:
        return None


def gramian_controllability(A: np.ndarray, B: np.ndarray) -> np.ndarray:
    """
    求解连续时间可控性 Gramian `A*Wc + Wc*A^T + B*B^T = 0`。

    Args:
        A: 状态矩阵 (n × n)。
        B: 输入矩阵 (n × m)。

    Returns:
        可控 Gramian `Wc` (n × n)。

    Examples:
        ```python
        import numpy as np
        from fly_ruler_std.libs.linear_system import gramian_controllability

        A = np.array([[0.0, 1.0], [-2.0, -3.0]])
        B = np.array([[0.0], [1.0]])
        gramian_controllability(A, B)
        ```
    """
    A = np.asarray(A, dtype=float)
    B = np.asarray(B, dtype=float)
    Q = -B @ B.T
    return scipy.linalg.solve_continuous_lyapunov(A, Q)


def gramian_observability(A: np.ndarray, C: np.ndarray) -> np.ndarray:
    """
    求解连续时间可观性 Gramian `A^T*Wo + Wo*A + C^T*C = 0`。

    Args:
        A: 状态矩阵 (n × n)。
        C: 输出矩阵 (p × n)。

    Returns:
        可观 Gramian `Wo` (n × n)。

    Examples:
        ```python
        import numpy as np
        from fly_ruler_std.libs.linear_system import gramian_observability

        A = np.array([[0.0, 1.0], [-2.0, -3.0]])
        C = np.array([[1.0, 0.0]])
        gramian_observability(A, C)
        ```
    """
    A = np.asarray(A, dtype=float)
    C = np.asarray(C, dtype=float)
    Q = -C.T @ C
    return scipy.linalg.solve_continuous_lyapunov(A.T, Q)


__all__ = [
    "controllability_matrix",
    "observability_matrix",
    "is_controllable",
    "is_observable",
    "is_stabilizable",
    "is_detectable",
    "poles",
    "dc_gain",
    "is_stable",
    "stability_margins",
    "zeros",
    "gramian_controllability",
    "gramian_observability",
]
