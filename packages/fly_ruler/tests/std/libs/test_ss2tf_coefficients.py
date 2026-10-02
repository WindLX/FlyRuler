"""分子降幂系数及 MIMO 频响应与状态空间直接计算一致。"""

import numpy as np
from fly_ruler_std.libs.linear_system import controllable_canonical_form, ss2tf


def test_siso_numerator_preserves_polynomial_order() -> None:
    a, b, c, d = controllable_canonical_form([1.0, 3.0], [1.0, 2.0, 4.0])
    numerator, denominator = ss2tf(a, b, c, d)
    np.testing.assert_allclose(numerator[0, 0], [0.0, 1.0, 3.0], atol=1e-12)
    np.testing.assert_allclose(denominator, [1.0, 2.0, 4.0], atol=1e-12)


def test_mimo_coefficients_match_direct_frequency_response() -> None:
    a = np.array([[-2.0, 1.0], [0.5, -3.0]])
    b = np.array([[1.0, 2.0], [-1.0, 0.5]])
    c = np.array([[2.0, -1.0], [0.25, 3.0]])
    d = np.array([[0.5, -0.1], [0.25, 1.0]])
    numerator, denominator = ss2tf(a, b, c, d)
    np.testing.assert_allclose(numerator[:, :, 0], d, atol=1e-12)
    for frequency in (0.0j, 0.5j, 2.0j, 10.0j):
        expected = c @ np.linalg.solve(frequency * np.eye(2) - a, b) + d
        actual = np.array(
            [
                [
                    np.polyval(numerator[row, column], frequency)
                    / np.polyval(denominator, frequency)
                    for column in range(2)
                ]
                for row in range(2)
            ]
        )
        np.testing.assert_allclose(actual, expected, atol=1e-12, rtol=1e-12)
