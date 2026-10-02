"""用一个稳定可控 SISO 系统验证当前可核验的线性系统公开函数。"""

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
    return [
        {"real": float(value.real), "imag": float(value.imag)}
        for value in np.asarray(values).reshape(-1)
    ]


def run(output: Path) -> None:
    """逐项验证 canonical、analysis、design 和 transform 接口。"""

    numerator = np.array([1.0, 3.0])
    denominator = np.array([1.0, 2.0, 4.0])

    # Canonical: H(s)=(s+3)/(s²+2s+4)，可控型 B、可观型互为对偶。
    A, B, C, D = controllable_canonical_form(numerator, denominator)
    A_observable, B_observable, C_observable, D_observable = observable_canonical_form(
        numerator, denominator
    )
    A_tf, B_tf, C_tf, D_tf = tf2ss(numerator, denominator)
    A_tf_observable, B_tf_observable, C_tf_observable, D_tf_observable = tf2ss(
        numerator, denominator, form="observable"
    )
    recovered_num, recovered_den = ss2tf(A, B, C, D)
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
    np.testing.assert_allclose(recovered_num.reshape(-1), [0.0, 1.0, 3.0], atol=1e-12)
    np.testing.assert_allclose(recovered_den, denominator, atol=1e-12)
    A_recovered, B_recovered, C_recovered, D_recovered = tf2ss(
        recovered_num[0, 0, :], recovered_den
    )
    np.testing.assert_allclose(A_recovered, A, atol=1e-12)
    np.testing.assert_allclose(B_recovered, B, atol=1e-12)
    np.testing.assert_allclose(C_recovered, C, atol=1e-12)
    np.testing.assert_allclose(D_recovered, D, atol=1e-12)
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
    controllability = controllability_matrix(A, B)
    observability = observability_matrix(A, C)
    assert controllability.shape == (2, 2)
    assert observability.shape == (2, 2)
    assert is_controllable(A, B)
    assert is_observable(A, C)
    assert is_stabilizable(A, B)
    assert is_detectable(A, C)
    assert is_stable(A)
    system_poles = poles(A)
    np.testing.assert_allclose(
        np.sort_complex(system_poles),
        np.sort_complex([-1.0 + np.sqrt(3.0) * 1j, -1.0 - np.sqrt(3.0) * 1j]),
    )
    transmission_zeros = zeros(A, B, C, D)
    if transmission_zeros is None:
        raise RuntimeError(
            "the square SISO example should have finite transmission zeros"
        )
    np.testing.assert_allclose(np.real(transmission_zeros), [-3.0], atol=1e-10)
    gain = dc_gain(A, B, C, D)
    np.testing.assert_allclose(gain, [[0.75]], atol=1e-12)
    margins = stability_margins(A)
    np.testing.assert_allclose(margins["real_min"], -1.0, atol=1e-12)
    np.testing.assert_allclose(margins["real_max"], -1.0, atol=1e-12)
    np.testing.assert_allclose(margins["damping_min"], 0.5, atol=1e-12)
    np.testing.assert_allclose(margins["spectral_radius"], 2.0, atol=1e-12)

    # Lyapunov 解即可控/可观 Gramian；验证方程残差与正定性。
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
    assert np.linalg.eigvalsh(controllability_gramian).min() > 0.0
    assert np.linalg.eigvalsh(observability_gramian).min() > 0.0

    # Design: CARE/LQR 共用权重；两个 Lyapunov 解都用方程残差验收。
    Q = np.eye(2)
    R = np.eye(1)
    care_solution = solve_continuous_are(A, B, Q, R)
    feedback_gain, lqr_solution, closed_loop_poles = lqr(A, B, Q, R)
    np.testing.assert_allclose(lqr_solution, care_solution, atol=1e-12)
    np.testing.assert_allclose(
        A.T @ care_solution
        + care_solution @ A
        - care_solution @ B @ np.linalg.solve(R, B.T @ care_solution)
        + Q,
        np.zeros((2, 2)),
        atol=1e-9,
    )
    np.testing.assert_allclose(closed_loop_poles, poles(A - B @ feedback_gain))
    assert np.all(np.real(closed_loop_poles) < 0.0)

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
    dt = 0.05
    A_discrete, B_discrete, C_discrete, D_discrete = c2d(A, B, C, D, dt)
    A_roundtrip, B_roundtrip, C_roundtrip, D_roundtrip = d2c(
        A_discrete, B_discrete, C_discrete, D_discrete, dt
    )
    np.testing.assert_allclose(A_roundtrip, A, atol=1e-10)
    np.testing.assert_allclose(B_roundtrip, B, atol=1e-10)
    np.testing.assert_allclose(C_roundtrip, C, atol=1e-12)
    np.testing.assert_allclose(D_roundtrip, D, atol=1e-12)

    transform = np.array([[1.0, 0.5], [0.25, 1.5]])
    A_transformed, B_transformed, C_transformed, D_transformed = similarity_transform(
        A, B, C, D, transform
    )
    np.testing.assert_allclose(
        A_transformed, np.linalg.solve(transform, A @ transform), atol=1e-12
    )
    np.testing.assert_allclose(B_transformed, np.linalg.solve(transform, B), atol=1e-12)
    np.testing.assert_allclose(C_transformed, C @ transform, atol=1e-12)
    if D_transformed is None:
        raise AssertionError(
            "non-empty feedthrough matrix was lost by similarity transform"
        )
    np.testing.assert_allclose(D_transformed, D, atol=1e-12)
    _, _, _, no_feedthrough = similarity_transform(A, B, C, None, transform)
    assert no_feedthrough is None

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
    if args.output is not None:
        run(args.output)
        return
    with TemporaryDirectory(prefix="flyruler-linear-design-") as directory:
        run(Path(directory))


if __name__ == "__main__":
    main()
