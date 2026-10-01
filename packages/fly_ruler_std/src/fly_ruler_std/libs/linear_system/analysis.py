"""
线性系统分析模块。

提供可控性、可观性、稳定性分析、极点/零点计算等工具。
对标 MATLAB: ctrb, obsv, eig, tzero, dcgain, gram, isstable
"""

from __future__ import annotations

import numpy as np
import scipy.linalg


def controllability_matrix(A: np.ndarray, B: np.ndarray) -> np.ndarray:
    """
    构造可控性矩阵: C = [B, AB, A^2*B, ..., A^(n-1)*B]

    Args:
        A: 状态矩阵 (n × n)
        B: 输入矩阵 (n × m)

    Returns:
        可控性矩阵 (n × n*m)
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
    构造可观性矩阵: O = [C; C*A; C*A^2; ...; C*A^(n-1)]

    Args:
        A: 状态矩阵 (n × n)
        C: 输出矩阵 (p × n)

    Returns:
        可观性矩阵 (n*p × n)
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
    """测试 (A, B) 是否可控: rank(ctrb) == n"""
    A = np.asarray(A, dtype=float)
    n = A.shape[0]
    C = controllability_matrix(A, B)
    return np.linalg.matrix_rank(C, tol * max(C.shape)) == n


def is_observable(A: np.ndarray, C: np.ndarray, tol: float = 1e-9) -> bool:
    """测试 (A, C) 是否可观: rank(obsv) == n"""
    A = np.asarray(A, dtype=float)
    n = A.shape[0]
    obs_mat = observability_matrix(A, C)
    return np.linalg.matrix_rank(obs_mat, tol * max(obs_mat.shape)) == n


def is_stabilizable(A: np.ndarray, B: np.ndarray, tol: float = 1e-9) -> bool:
    """
    测试 (A, B) 是否可镇定。

    等价于: 所有不可控模态的实部均 < 0。
    使用 PBH 秩检验。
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

    等价于: 所有不可观模态的实部均 < 0。
    使用 PBH 秩检验。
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
    """返回系统极点: eig(A)"""
    return np.linalg.eigvals(np.asarray(A, dtype=float))


def dc_gain(A: np.ndarray, B: np.ndarray, C: np.ndarray, D: np.ndarray) -> np.ndarray:
    """
    计算 DC 增益（稳态增益）：-C*A^(-1)*B + D

    仅适用于 A 可逆时。
    """
    A = np.asarray(A, dtype=float)
    B = np.asarray(B, dtype=float)
    C = np.asarray(C, dtype=float)
    D = np.asarray(D, dtype=float)
    return -C @ np.linalg.solve(A, B) + D


def is_stable(A: np.ndarray, tol: float = 1e-9) -> bool:
    """测试连续系统是否稳定: 所有 Re(lambda_i) < tol"""
    p = poles(A)
    return bool(np.all(np.real(p) < tol))


def stability_margins(A: np.ndarray) -> dict[str, float]:
    """
    计算连续系统的稳定裕度信息。

    Returns:
        dict with keys:
            real_min: 最负实部
            real_max: 最靠近虚轴的实部（负数最稳定，正数最不稳定）
            damping_min: 最小阻尼比
            spectral_radius: 谱半径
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

    使用 Rosenbrock 系统矩阵的广义特征值法:
    zeros = eig([A B; C D], [I 0; 0 0])

    仅适用于方阵系统 (p == m)。

    Returns:
        零点数组，若无零点或非方阵则返回 None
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
    求解连续时间可控性 Gramian: A*Wc + Wc*A^T + B*B^T = 0

    Args:
        A: 状态矩阵 (n × n)
        B: 输入矩阵 (n × m)

    Returns:
        可控 Gramian Wc (n × n)
    """
    A = np.asarray(A, dtype=float)
    B = np.asarray(B, dtype=float)
    Q = -B @ B.T
    return scipy.linalg.solve_continuous_lyapunov(A, Q)


def gramian_observability(A: np.ndarray, C: np.ndarray) -> np.ndarray:
    """
    求解连续时间可观性 Gramian: A^T*Wo + Wo*A + C^T*C = 0

    Args:
        A: 状态矩阵 (n × n)
        C: 输出矩阵 (p × n)

    Returns:
        可观 Gramian Wo (n × n)
    """
    A = np.asarray(A, dtype=float)
    C = np.asarray(C, dtype=float)
    Q = -C.T @ C
    return scipy.linalg.solve_continuous_lyapunov(A.T, Q)
