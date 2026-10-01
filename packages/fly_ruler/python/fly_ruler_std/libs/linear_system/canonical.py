"""
规范型构建模块。

提供传递函数与状态空间之间的相互转换，以及可控规范型和可观规范型的构建，
对标 MATLAB: tf2ss, ss2tf, canon。
"""

from __future__ import annotations

from typing import Literal

import numpy as np


def controllable_canonical_form(
    num: list[float] | np.ndarray,
    den: list[float] | np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """
    把传递函数转换为可控规范型 (Controllable Canonical Form)。

    传递函数与规范型分别为:

        H(s) = (b0 s^n + b1 s^{n-1} + ... + bn) / (s^n + a1 s^{n-1} + ... + an)

        A = [[-a1, -a2, ..., -an],
             [  1,   0, ...,   0],
             ...
             [  0, ...,   1,   0]]      (n × n)
        B = [[1], [0], ..., [0]]        (n × 1)
        C = [[bn-b0*an, ..., b1-b0*a1]] (1 × n)
        D = [[b0]]                       (1 × 1)

    Args:
        num: 分子系数 `[b0, b1, ..., bn]`。
        den: 分母系数 `[1, a1, ..., an]`，首项会被归一化为 1。

    Returns:
        (A, B, C, D): 可控规范型矩阵。

    Examples:
        ```python
        from fly_ruler_std.libs.linear_system import controllable_canonical_form

        A, B, C, D = controllable_canonical_form([1.0], [1.0, 2.0, 1.0])
        ```
    """
    num_arr: np.ndarray = np.asarray(num, dtype=float).reshape(-1)
    den_arr: np.ndarray = np.asarray(den, dtype=float).reshape(-1)

    # 归一化分母首项为 1
    if den_arr[0] != 1.0:
        den0 = den_arr[0]
        num_arr = num_arr / den0
        den_arr = den_arr / den0

    n = len(den_arr) - 1  # 状态维度

    # 补齐分子与分母同阶
    padded_num = np.zeros(n + 1)
    start = n - len(num_arr) + 1
    if start >= 0:
        padded_num[start:] = num_arr
    else:
        padded_num = num_arr[-n - 1 :]

    b0 = padded_num[0]
    b = padded_num[1:]  # [b1, b2, ..., bn]
    a = den_arr[1:]  # [a1, a2, ..., an]

    # A matrix
    A = np.zeros((n, n))
    A[0, :] = -a
    for i in range(1, n):
        A[i, i - 1] = 1.0

    # B matrix
    B = np.zeros((n, 1))
    B[0, 0] = 1.0

    # C matrix: [b1-b0*a1, b2-b0*a2, ..., bn-b0*an]
    C = np.zeros((1, n))
    C[0, :] = b - b0 * a

    # D matrix
    D = np.array([[b0]])

    return A, B, C, D


def observable_canonical_form(
    num: list[float] | np.ndarray,
    den: list[float] | np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """
    把传递函数转换为可观规范型 (Observable Canonical Form)。

    可观规范型是可控规范型的对偶形式：
    `A_obs = A_ctrl^T`、`B_obs = C_ctrl^T`、`C_obs = B_ctrl^T`。

    Args:
        num: 分子系数 `[b0, b1, ..., bn]`。
        den: 分母系数 `[1, a1, ..., an]`。

    Returns:
        (A, B, C, D): 可观规范型矩阵。

    Examples:
        ```python
        from fly_ruler_std.libs.linear_system import observable_canonical_form

        A, B, C, D = observable_canonical_form([1.0], [1.0, 2.0, 1.0])
        ```
    """
    A_ctrl, B_ctrl, C_ctrl, D_ctrl = controllable_canonical_form(num, den)
    return A_ctrl.T, C_ctrl.T, B_ctrl.T, D_ctrl


def tf2ss(
    num: list[float] | np.ndarray,
    den: list[float] | np.ndarray,
    form: Literal["controllable", "observable"] = "controllable",
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """
    传递函数转换为状态空间的统一入口。

    Args:
        num: 分子系数 `[b0, b1, ..., bn]`。
        den: 分母系数 `[1, a1, ..., an]`。
        form: 规范型选择，`'controllable'` 或 `'observable'`，默认
            `'controllable'`。

    Returns:
        (A, B, C, D): 状态空间矩阵。

    Raises:
        ValueError: `form` 不是 `'controllable'` 或 `'observable'` 时抛出。

    Examples:
        ```python
        from fly_ruler_std.libs.linear_system import tf2ss

        A, B, C, D = tf2ss([1.0], [1.0, 2.0, 1.0], form="observable")
        ```
    """
    if form == "controllable":
        return controllable_canonical_form(num, den)
    elif form == "observable":
        return observable_canonical_form(num, den)
    else:
        raise ValueError(f"Unknown form '{form}'. Use 'controllable' or 'observable'.")


def ss2tf(
    A: np.ndarray, B: np.ndarray, C: np.ndarray, D: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """
    状态空间转换为传递函数系数。

    使用 Faddeev-Leverrier 算法计算 `C*(sI-A)^(-1)*B + D`。

    Args:
        A: 状态矩阵 (n × n)。
        B: 输入矩阵 (n × m)。
        C: 输出矩阵 (p × n)。
        D: 直馈矩阵 (p × m)。

    Returns:
        (num, den): `num` 形状为 (p, m, n+1)，`den` 为长度 n+1 的数组。

    Examples:
        ```python
        import numpy as np
        from fly_ruler_std.libs.linear_system import ss2tf

        A = np.array([[0.0, 1.0], [-2.0, -3.0]])
        B = np.array([[0.0], [1.0]])
        C = np.array([[1.0, 0.0]])
        D = np.array([[0.0]])
        num, den = ss2tf(A, B, C, D)
        ```
    """
    A = np.atleast_2d(np.asarray(A, dtype=float))
    B = np.atleast_2d(np.asarray(B, dtype=float))
    C = np.atleast_2d(np.asarray(C, dtype=float))
    D = np.atleast_2d(np.asarray(D, dtype=float))

    n = A.shape[0]
    p = D.shape[0]
    m = D.shape[1]

    # 特征多项式系数（分母）: det(sI-A) = s^n + a1*s^(n-1) + ... + an
    den = np.poly(A)  # [1, a1, ..., an]

    # Faddeev-Leverrier 算法计算 adj(sI-A)
    Identity = np.eye(n)
    E = A.copy()
    R_list = [Identity]  # R_0 = I

    for k in range(1, n):
        coef = -np.trace(E) / k
        R = E + coef * Identity
        R_list.append(R)
        E = A @ R

    # R_list[k] 对应 adj(sI-A) 中 s^(n-1-k) 项系数
    # num(s) = D * det(sI-A) + C * adj(sI-A) * B
    num = np.zeros((p, m, n + 1))

    # D 贡献: D * (s^n + a1*s^(n-1) + ... + an)
    for k in range(n + 1):
        num[:, :, k] += D * den[k]

    # C * adj(sI-A) * B 贡献
    for k, R in enumerate(R_list):
        power = n - 1 - k
        term = C @ R @ B
        num[:, :, power] += term

    return num, den


__all__ = [
    "controllable_canonical_form",
    "observable_canonical_form",
    "tf2ss",
    "ss2tf",
]
