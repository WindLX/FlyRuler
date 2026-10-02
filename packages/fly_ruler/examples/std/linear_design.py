"""用一个稳定可控 SISO 系统验证当前可核验的线性系统公开函数。

运行：``python packages/fly_ruler/examples/std/linear_design.py [--output 目录]``。
预期：打印「线性系统 27 个公开函数均已调用，并通过数值关系、tf/ss 还原与频响校验。」，
随后打印极点、传输零点、直流增益、LQR 增益与 Hankel 奇异值，
并把同一份摘要写入 ``linear_design.json``。

被控对象是 H(s) = (s+3)/(s²+2s+4)：极点为 -1±j√3、传输零点为 -3、
直流增益 0.75。矩阵 A、B、C、D 分别是 2×2、2×1、1×2、1×1，
状态与输入无量纲，时间单位为秒；所有断言都用解析值或方程残差验收。
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from fly_ruler_std.libs.linear_system import (
    acker,
    balreal,
    c2d,
    controllability_matrix,
    controllable_canonical_form,
    d2c,
    dc_gain,
    gramian_controllability,
    gramian_observability,
    is_controllable,
    is_detectable,
    is_observable,
    is_stabilizable,
    is_stable,
    lqr,
    observability_matrix,
    observable_canonical_form,
    place,
    poles,
    similarity_transform,
    solve_continuous_are,
    solve_continuous_lyapunov,
    solve_discrete_lyapunov,
    ss2tf,
    stability_margins,
    tf2ss,
    zeros,
)


def _complex_values(values: np.ndarray) -> list[dict[str, float]]:
    # 把复数数组序列化成 JSON 友好的 {real, imag} 列表。
    return [
        {"real": float(value.real), "imag": float(value.imag)}
        for value in np.asarray(values).reshape(-1)
    ]


def run(output: Path) -> None:
    """逐项验证 canonical、analysis、design 和 transform 接口。"""

    # 传递函数系数按降幂排列：(s+3)/(s²+2s+4) 对应分子 [1, 3]、分母 [1, 2, 4]。
    numerator = np.array([1.0, 3.0])
    denominator = np.array([1.0, 2.0, 4.0])

    # Canonical: H(s)=(s+3)/(s²+2s+4)，可控型 B、可观型互为对偶。
    # 可控型把分母系数放进状态矩阵最后一行、分子系数放进输出矩阵；
    # tf2ss 默认返回可控型，form="observable" 时返回可观型。
    A, B, C, D = controllable_canonical_form(numerator, denominator)
    A_observable, B_observable, C_observable, D_observable = observable_canonical_form(
        numerator, denominator
    )
    A_tf, B_tf, C_tf, D_tf = tf2ss(numerator, denominator)
    A_tf_observable, B_tf_observable, C_tf_observable, D_tf_observable = tf2ss(
        numerator, denominator, form="observable"
    )
    # ss2tf 把状态空间还原成传递函数，用来验证两种形式描述同一系统。
    recovered_num, recovered_den = ss2tf(A, B, C, D)
    # 可观型是可控型的转置对偶：A.T、C.T、B.T，D 不变。
    np.testing.assert_allclose(A_observable, A.T)
    np.testing.assert_allclose(B_observable, C.T)
    np.testing.assert_allclose(C_observable, B.T)
    np.testing.assert_allclose(D_observable, D)
    np.testing.assert_allclose(A_tf, A)
    np.testing.assert_allclose(B_tf, B)
    np.testing.assert_allclose(C_tf, C)
    np.testing.assert_allclose(D_tf, D)
    np.testing.assert_allclose(A_tf_observable, A_observable)
    np.testing.assert_allclose(B_tf_observable, B_observable)
    np.testing.assert_allclose(C_tf_observable, C_observable)
    np.testing.assert_allclose(D_tf_observable, D_observable)
    # 还原出的分子补零成 [0, 1, 3]，与降幂系数对齐；分母应完全一致。
    np.testing.assert_allclose(recovered_num.reshape(-1), [0.0, 1.0, 3.0], atol=1e-12)
    np.testing.assert_allclose(recovered_den, denominator, atol=1e-12)
    # 再把还原结果转回状态空间，确认 tf2ss 与 ss2tf 互为逆过程。
    A_recovered, B_recovered, C_recovered, D_recovered = tf2ss(
        recovered_num[0, 0, :], recovered_den
    )
    np.testing.assert_allclose(A_recovered, A, atol=1e-12)
    np.testing.assert_allclose(B_recovered, B, atol=1e-12)
    np.testing.assert_allclose(C_recovered, C, atol=1e-12)
    np.testing.assert_allclose(D_recovered, D, atol=1e-12)
    # 在 s = 0 与 s = 1+0.5j 两点比较状态空间频响 C(sI−A)⁻¹B + D
    # 与多项式比值 num(s)/den(s)。
    for frequency in (0.0, 1.0 + 0.5j):
        transfer_from_state_space = (
            C @ np.linalg.solve(frequency * np.eye(2) - A, B) + D
        )
        transfer_from_polynomial = np.polyval(
            recovered_num.reshape(-1), frequency
        ) / np.polyval(recovered_den, frequency)
        np.testing.assert_allclose(
            transfer_from_state_space[0, 0], transfer_from_polynomial, atol=1e-12
        )

    # Analysis: 两个极点位于左半平面，系统可控/可观且直流增益为 3/4。
    # 能控性矩阵 [B, AB] 与能观性矩阵 [C; CA] 都是 2×2；满秩即可控且可观。
    controllability = controllability_matrix(A, B)
    observability = observability_matrix(A, C)
    assert controllability.shape == (2, 2)
    assert observability.shape == (2, 2)
    assert is_controllable(A, B)
    assert is_observable(A, C)
    assert is_stabilizable(A, B)
    assert is_detectable(A, C)
    assert is_stable(A)
    # 极点是 s²+2s+4 的根，即 -1±j√3；先排序复数再比较，规避顺序差异。
    system_poles = poles(A)
    np.testing.assert_allclose(
        np.sort_complex(system_poles),
        np.sort_complex([-1.0 + np.sqrt(3.0) * 1j, -1.0 - np.sqrt(3.0) * 1j]),
    )
    # SISO 的有限传输零点来自分子 s+3；zeros 用 None 表示没有有限零点，
    # 因此先检查返回值再比较。
    transmission_zeros = zeros(A, B, C, D)
    if transmission_zeros is None:
        raise RuntimeError(
            "the square SISO example should have finite transmission zeros"
        )
    np.testing.assert_allclose(np.real(transmission_zeros), [-3.0], atol=1e-10)
    # 直流增益 H(0) = 3/4。
    gain = dc_gain(A, B, C, D)
    np.testing.assert_allclose(gain, [[0.75]], atol=1e-12)
    # 两个极点实部都为 -1，阻尼比 ζ = 1/2，谱半径 |λ| = 2。
    margins = stability_margins(A)
    np.testing.assert_allclose(margins["real_min"], -1.0, atol=1e-12)
    np.testing.assert_allclose(margins["real_max"], -1.0, atol=1e-12)
    np.testing.assert_allclose(margins["damping_min"], 0.5, atol=1e-12)
    np.testing.assert_allclose(margins["spectral_radius"], 2.0, atol=1e-12)

    # Lyapunov 解即可控/可观 Gramian；验证方程残差与正定性。
    # 可控 Gramian 满足 A·Wc + Wc·Aᵀ + B·Bᵀ = 0，
    # 可观 Gramian 满足 Aᵀ·Wo + Wo·A + Cᵀ·C = 0。
    controllability_gramian = gramian_controllability(A, B)
    observability_gramian = gramian_observability(A, C)
    np.testing.assert_allclose(
        A @ controllability_gramian + controllability_gramian @ A.T + B @ B.T,
        np.zeros((2, 2)),
        atol=1e-10,
    )
    np.testing.assert_allclose(
        A.T @ observability_gramian + observability_gramian @ A + C.T @ C,
        np.zeros((2, 2)),
        atol=1e-10,
    )
    # 两个 Gramian 都正定，与上面的布尔可控/可观判据一致。
    assert np.linalg.eigvalsh(controllability_gramian).min() > 0.0
    assert np.linalg.eigvalsh(observability_gramian).min() > 0.0

    # Design: CARE/LQR 共用权重；两个 Lyapunov 解都用方程残差验收。
    # 权重取 Q = I₂、R = I₁；solve_continuous_are 解 CARE，lqr 再用它
    # 给出反馈增益与闭环极点，两者应返回同一个 Riccati 解。
    Q = np.eye(2)
    R = np.eye(1)
    care_solution = solve_continuous_are(A, B, Q, R)
    feedback_gain, lqr_solution, closed_loop_poles = lqr(A, B, Q, R)
    np.testing.assert_allclose(lqr_solution, care_solution, atol=1e-12)
    # Riccati 残差 AᵀX + XA − XB·R⁻¹·BᵀX + Q 应为零矩阵。
    np.testing.assert_allclose(
        A.T @ care_solution
        + care_solution @ A
        - care_solution @ B @ np.linalg.solve(R, B.T @ care_solution)
        + Q,
        np.zeros((2, 2)),
        atol=1e-9,
    )
    # 闭环极点等于 A − B·K 的极点，且实部全为负，即闭环渐近稳定。
    np.testing.assert_allclose(closed_loop_poles, poles(A - B @ feedback_gain))
    assert np.all(np.real(closed_loop_poles) < 0.0)

    # solve_continuous_lyapunov(A, -Q) 解 A·X + X·Aᵀ + Q = 0；
    # 离散 Lyapunov 方程 A·X·Aᵀ − X + Q = 0 用对角阵 diag(0.8, 0.6) 验证。
    continuous_lyapunov = solve_continuous_lyapunov(A, -Q)
    np.testing.assert_allclose(
        A @ continuous_lyapunov + continuous_lyapunov @ A.T + Q,
        np.zeros((2, 2)),
        atol=1e-10,
    )
    discrete_A = np.diag([0.8, 0.6])
    discrete_lyapunov = solve_discrete_lyapunov(discrete_A, Q)
    np.testing.assert_allclose(
        discrete_A @ discrete_lyapunov @ discrete_A.T - discrete_lyapunov + Q,
        np.zeros((2, 2)),
        atol=1e-10,
    )

    # Pole placement：SISO Ackermann 与鲁棒 place 都应放到指定闭环极点。
    # 目标极点为 -4 与 -5；acker 用解析公式，place 走数值算法，
    # 两者都应使 A − B·K 的特征值等于目标位置。
    desired_poles = np.array([-4.0, -5.0])
    acker_gain = acker(A, B, desired_poles)
    place_gain = place(A, B, desired_poles)
    np.testing.assert_allclose(
        np.sort_complex(poles(A - B @ acker_gain)),
        np.sort_complex(desired_poles),
        atol=1e-9,
    )
    np.testing.assert_allclose(
        np.sort_complex(poles(A - B @ place_gain)),
        np.sort_complex(desired_poles),
        atol=1e-8,
    )

    # ZOH 连续/离散互转，并以一个非单位 T 验证相似变换合同。
    # 采样周期 0.05 s：c2d 用零阶保持离散化，d2c 做逆变换，
    # 往返后四个矩阵都应回到连续模型。
    dt = 0.05
    A_discrete, B_discrete, C_discrete, D_discrete = c2d(A, B, C, D, dt)
    A_roundtrip, B_roundtrip, C_roundtrip, D_roundtrip = d2c(
        A_discrete, B_discrete, C_discrete, D_discrete, dt
    )
    np.testing.assert_allclose(A_roundtrip, A, atol=1e-10)
    np.testing.assert_allclose(B_roundtrip, B, atol=1e-10)
    np.testing.assert_allclose(C_roundtrip, C, atol=1e-12)
    np.testing.assert_allclose(D_roundtrip, D, atol=1e-12)

    # 相似变换 x = T·z：A_t = T⁻¹AT、B_t = T⁻¹B、C_t = CT，D 保持不变。
    transform = np.array([[1.0, 0.5], [0.25, 1.5]])
    A_transformed, B_transformed, C_transformed, D_transformed = similarity_transform(
        A, B, C, D, transform
    )
    np.testing.assert_allclose(
        A_transformed, np.linalg.solve(transform, A @ transform), atol=1e-12
    )
    np.testing.assert_allclose(B_transformed, np.linalg.solve(transform, B), atol=1e-12)
    np.testing.assert_allclose(C_transformed, C @ transform, atol=1e-12)
    # D 传入非空矩阵时不能丢失。
    if D_transformed is None:
        raise AssertionError(
            "non-empty feedthrough matrix was lost by similarity transform"
        )
    np.testing.assert_allclose(D_transformed, D, atol=1e-12)
    # D 传 None 表示无直接传递项，变换结果同样为 None。
    _, _, _, no_feedthrough = similarity_transform(A, B, C, None, transform)
    assert no_feedthrough is None

    # balreal 返回平衡实现与 Hankel 奇异值；平衡变换同样满足 T⁻¹AT 的合同关系，
    # 极点保持不变，Hankel 奇异值非负且按降序排列。
    balanced_A, balanced_B, balanced_C, balancing_transform, hankel_values = balreal(
        A, B, C
    )
    np.testing.assert_allclose(
        balanced_A,
        np.linalg.solve(balancing_transform, A @ balancing_transform),
        atol=1e-9,
    )
    np.testing.assert_allclose(
        balanced_B, np.linalg.solve(balancing_transform, B), atol=1e-9
    )
    np.testing.assert_allclose(balanced_C, C @ balancing_transform, atol=1e-9)
    np.testing.assert_allclose(
        np.sort_complex(poles(balanced_A)), np.sort_complex(system_poles), atol=1e-9
    )
    assert np.all(hankel_values >= 0.0)
    assert hankel_values[0] >= hankel_values[-1]

    # 把关键数值汇总成 JSON；function_count 记录本次覆盖的公开函数个数。
    summary = {
        "function_count": 27,
        "poles": _complex_values(system_poles),
        "zeros": _complex_values(transmission_zeros),
        "dc_gain": gain.tolist(),
        "stability_margins": margins,
        "lqr_gain": feedback_gain.tolist(),
        "lqr_closed_loop_poles": _complex_values(closed_loop_poles),
        "hankel_singular_values": hankel_values.tolist(),
        "sample_period_seconds": dt,
        "discrete_A": A_discrete.tolist(),
        "discrete_B": B_discrete.tolist(),
    }
    output.mkdir(parents=True, exist_ok=True)
    (output / "linear_design.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print("线性系统 27 个公开函数均已调用，并通过数值关系、tf/ss 还原与频响校验。")
    print(f"poles={summary['poles']}; zeros={summary['zeros']}; dc_gain={gain.ravel()}")
    print(f"lqr gain={feedback_gain}; Hankel singular values={hankel_values}")
    print(f"summary: {output / 'linear_design.json'}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        help="保留数值摘要 JSON 的目录；省略时运行后清理临时目录。",
    )
    args = parser.parse_args()
    # --output 存在时把 linear_design.json 留在指定目录，否则写入临时目录并清理。
    if args.output is not None:
        run(args.output)
        return
    with TemporaryDirectory(prefix="flyruler-linear-design-") as directory:
        run(Path(directory))


if __name__ == "__main__":
    main()
