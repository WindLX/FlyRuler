"""
Tests for fly_ruler_std.libs.linear_system — canonical, analysis, design, transform.
"""

import numpy as np
import pytest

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
    solve_continuous_lyapunov,
    solve_discrete_lyapunov,
    ss2tf,
    stability_margins,
    tf2ss,
    zeros,
)


# Shared test fixture: a simple stable 2nd-order SISO system
@pytest.fixture
def sys_2d():
    """H(s) = (s + 3) / (s^2 + 2s + 4)"""
    A, B, C, D = controllable_canonical_form([1.0, 3.0], [1.0, 2.0, 4.0])
    return A, B, C, D


# ---------------------------------------------------------------------------
# Canonical Forms
# ---------------------------------------------------------------------------


class TestControllableCanonicalForm:
    """Tests for controllable_canonical_form and tf2ss."""

    def test_shapes(self):
        A, B, C, D = controllable_canonical_form([1.0, 3.0], [1.0, 2.0, 4.0])
        assert A.shape == (2, 2)
        assert B.shape == (2, 1)
        assert C.shape == (1, 2)
        assert D.shape == (1, 1)

    def test_dc_gain_matches_expected(self, sys_2d):
        A, B, C, D = sys_2d
        dc = dc_gain(A, B, C, D).item()
        assert dc == pytest.approx(0.75, rel=1e-10)

    def test_strictly_proper(self):
        """H(s) = 1 / (s^2 + 0.2s + 1) — D should be 0."""
        A, B, C, D = controllable_canonical_form([1.0], [1.0, 0.2, 1.0])
        assert D.item() == 0.0
        dc = dc_gain(A, B, C, D).item()
        assert dc == pytest.approx(1.0, rel=1e-10)

    def test_non_monic_denominator(self):
        """Normalise den != 1 and verify same DC gain."""
        A1, _, _, _ = controllable_canonical_form([1.0, 3.0], [1.0, 2.0, 4.0])
        A2, _, _, _ = controllable_canonical_form([2.0, 6.0], [2.0, 4.0, 8.0])
        np.testing.assert_allclose(A1, A2, rtol=1e-10)

    def test_tf2ss_observable(self):
        A_o, B_o, C_o, D_o = tf2ss([1.0, 3.0], [1.0, 2.0, 4.0], form="observable")
        A_c, B_c, C_c, D_c = controllable_canonical_form([1.0, 3.0], [1.0, 2.0, 4.0])
        # observable form is the dual of controllable
        np.testing.assert_allclose(A_o, A_c.T, rtol=1e-10)
        np.testing.assert_allclose(B_o, C_c.T, rtol=1e-10)
        np.testing.assert_allclose(C_o, B_c.T, rtol=1e-10)

    def test_tf2ss_invalid_form(self):
        with pytest.raises(ValueError):
            tf2ss([1.0], [1.0, 1.0], form="invalid")  # type: ignore


class TestObservableCanonicalForm:
    """Tests for observable_canonical_form."""

    def test_observable_shapes(self):
        A, B, C, D = observable_canonical_form([1.0, 3.0], [1.0, 2.0, 4.0])
        assert A.shape == (2, 2)
        assert B.shape == (2, 1)
        assert C.shape == (1, 2)

    def test_same_dc_gain_as_controllable(self, sys_2d):
        A_o, B_o, C_o, D_o = observable_canonical_form([1.0, 3.0], [1.0, 2.0, 4.0])
        dc_o = dc_gain(A_o, B_o, C_o, D_o).item()
        assert dc_o == pytest.approx(0.75, rel=1e-10)


class TestSs2tf:
    """Tests for ss2tf."""

    def test_roundtrip_siso(self, sys_2d):
        A, B, C, D = sys_2d
        num, den = ss2tf(A, B, C, D)
        # den should be [1, 2, 4]
        np.testing.assert_allclose(den, [1.0, 2.0, 4.0], rtol=1e-10)
        # reconstruct A, B, C, D from num/den
        A2, B2, C2, D2 = controllable_canonical_form(num[0, 0, :].squeeze(), den)
        np.testing.assert_allclose(A2, A, rtol=1e-10)
        np.testing.assert_allclose(B2, B, rtol=1e-10)

    def test_feedthrough_only(self):
        """Pure D system: H(s) = 2.0"""
        A = np.array([[0.0]])
        B = np.array([[0.0]])
        C = np.array([[0.0]])
        D = np.array([[2.0]])
        num, den = ss2tf(A, B, C, D)
        assert num[0, 0, 0] == pytest.approx(2.0)


# ---------------------------------------------------------------------------
# Analysis
# ---------------------------------------------------------------------------


class TestControllability:
    def test_controllable_system(self, sys_2d):
        A, B, _, _ = sys_2d
        assert is_controllable(A, B)

    def test_uncontrollable_system(self):
        A = np.diag([1.0, 2.0])
        B = np.array([[1.0], [0.0]])  # only first mode reachable
        assert not is_controllable(A, B)

    def test_controllability_matrix_rank(self, sys_2d):
        A, B, _, _ = sys_2d
        Ctrb = controllability_matrix(A, B)
        assert np.linalg.matrix_rank(Ctrb) == 2


class TestObservability:
    def test_observable_system(self, sys_2d):
        A, _, C, _ = sys_2d
        assert is_observable(A, C)

    def test_unobservable_system(self):
        A = np.diag([1.0, 2.0])
        C = np.array([[1.0, 0.0]])  # only first mode observed
        assert not is_observable(A, C)

    def test_observability_matrix_rank(self, sys_2d):
        A, _, C, _ = sys_2d
        Obs = observability_matrix(A, C)
        assert np.linalg.matrix_rank(Obs) == 2


class TestStabilizabilityDetectability:
    def test_stable_uncontrollable_is_stabilizable(self):
        A = np.diag([-1.0, -2.0, 1.0])
        B = np.array([[1.0], [0.0], [1.0]])
        assert is_stabilizable(A, B)

    def test_unstable_uncontrollable_is_not_stabilizable(self):
        A = np.diag([1.0, -2.0])
        B = np.array([[0.0], [1.0]])  # unstable mode unreachable
        assert not is_stabilizable(A, B)

    def test_stable_unobservable_is_detectable(self):
        A = np.diag([-1.0, -2.0, 1.0])
        C = np.array([[1.0, 0.0, 1.0]])
        assert is_detectable(A, C)

    def test_unstable_unobservable_is_not_detectable(self):
        A = np.diag([1.0, -2.0])
        C = np.array([[0.0, 1.0]])  # unstable mode unobserved
        assert not is_detectable(A, C)


class TestPoles:
    def test_poles(self, sys_2d):
        A, _, _, _ = sys_2d
        p = poles(A)
        # s^2 + 2s + 4 => roots: -1 ± j√3
        expected = np.array([-1.0 + np.sqrt(3) * 1j, -1.0 - np.sqrt(3) * 1j])
        np.testing.assert_allclose(np.sort(p), np.sort(expected), rtol=1e-10)


class TestDcGain:
    def test_dc_gain(self, sys_2d):
        A, B, C, D = sys_2d
        dc = dc_gain(A, B, C, D).item()
        assert dc == pytest.approx(0.75, rel=1e-10)


class TestIsStable:
    def test_stable_system(self, sys_2d):
        A, _, _, _ = sys_2d
        assert is_stable(A)

    def test_unstable_system(self):
        A = np.array([[0.1, 1.0], [-1.0, 0.0]])
        assert not is_stable(A)


class TestStabilityMargins:
    def test_margins_have_expected_keys(self, sys_2d):
        A, _, _, _ = sys_2d
        m = stability_margins(A)
        for k in ("real_min", "real_max", "damping_min", "spectral_radius"):
            assert k in m
        assert m["real_max"] < 0  # stable


class TestZeros:
    def test_zeros(self, sys_2d):
        A, B, C, D = sys_2d
        z = zeros(A, B, C, D)
        assert z is not None and len(z) > 0
        # The zero should be near -3 (numerator root)
        assert np.any(np.abs(z + 3.0) < 1e-6)

    def test_no_zeros(self):
        """Strictly proper — no transmission zeros in SISO sense."""
        A, B, C, D = controllable_canonical_form([1.0], [1.0, 0.2, 1.0])
        z = zeros(A, B, C, D)
        # Should return zeros (possibly empty or finite set)
        assert z is not None


class TestGramians:
    def test_controllability_gramian_pd(self, sys_2d):
        A, B, _, _ = sys_2d
        Wc = gramian_controllability(A, B)
        assert Wc.shape == (2, 2)
        assert np.all(np.linalg.eigvalsh(Wc) > 0)

    def test_observability_gramian_pd(self, sys_2d):
        A, _, C, _ = sys_2d
        Wo = gramian_observability(A, C)
        assert Wo.shape == (2, 2)
        assert np.all(np.linalg.eigvalsh(Wo) > 0)


# ---------------------------------------------------------------------------
# Design
# ---------------------------------------------------------------------------


class TestLQR:
    def test_lqr_stabilizes(self, sys_2d):
        A, B, _, _ = sys_2d
        Q = np.eye(2)
        R = np.eye(1)
        K, P, E = lqr(A, B, Q, R)
        assert K.shape == (1, 2)
        assert P.shape == (2, 2)
        assert np.all(np.real(E) < 0)  # closed-loop stable
        # P should be positive definite
        assert np.all(np.linalg.eigvalsh(P) > 0)

    def test_lqr_with_cross_term(self, sys_2d):
        A, B, _, _ = sys_2d
        Q = np.eye(2)
        R = np.eye(1)
        N = np.zeros((2, 1))
        K, P, E = lqr(A, B, Q, R, N)
        assert K.shape == (1, 2)
        assert np.all(np.real(E) < 0)


class TestLyapunov:
    def test_solve_continuous_lyapunov(self, sys_2d):
        A, _, _, _ = sys_2d
        Q = np.eye(2)
        P = solve_continuous_lyapunov(A.T, -Q)
        assert P.shape == (2, 2)
        # Lyapunov residue check: A^T P + P A + Q ≈ 0
        residue = A.T @ P + P @ A + Q
        np.testing.assert_allclose(residue, np.zeros((2, 2)), atol=1e-8)

    def test_solve_discrete_lyapunov(self):
        A = 0.5 * np.eye(3)
        Q = np.eye(3)
        P = solve_discrete_lyapunov(A, Q)
        assert P.shape == (3, 3)
        # A P A^T - P + Q ≈ 0
        residue = A @ P @ A.T - P + Q
        np.testing.assert_allclose(residue, np.zeros((3, 3)), atol=1e-8)


class TestPolePlacement:
    def test_acker(self, sys_2d):
        A, B, _, _ = sys_2d
        K = acker(A, B, [-3.0, -5.0])
        A_cl = A - B @ K
        p_cl = poles(A_cl)
        np.testing.assert_allclose(np.sort(p_cl), [-5.0, -3.0], rtol=1e-10)

    def test_place(self, sys_2d):
        A, B, _, _ = sys_2d
        K = place(A, B, [-3.0, -5.0])
        A_cl = A - B @ K
        p_cl = poles(A_cl)
        np.testing.assert_allclose(np.sort(p_cl), [-5.0, -3.0], rtol=1e-5)

    def test_acker_raises_on_mimo(self):
        A = np.eye(3)
        B = np.eye(3)  # MIMO
        with pytest.raises(ValueError):
            acker(A, B, [-1, -2, -3])


class TestC2dD2c:
    def test_c2d_shape_preservation(self, sys_2d):
        A, B, C, D = sys_2d
        Ad, Bd, Cd, Dd = c2d(A, B, C, D, dt=0.01)
        assert Ad.shape == A.shape
        assert Bd.shape == B.shape
        assert Cd.shape == C.shape
        assert Dd.shape == D.shape

    def test_c2d_d2c_roundtrip(self, sys_2d):
        A, B, C, D = sys_2d
        dt = 0.01
        Ad, Bd, Cd, Dd = c2d(A, B, C, D, dt)
        Ac, Bc, Cc, Dc = d2c(Ad, Bd, Cd, Dd, dt)
        np.testing.assert_allclose(A, Ac, atol=1e-6)
        np.testing.assert_allclose(B, Bc, atol=1e-6)
        np.testing.assert_allclose(C, Cc, atol=1e-10)
        np.testing.assert_allclose(D, Dc, atol=1e-10)

    def test_c2d_invalid_method(self, sys_2d):
        A, B, C, D = sys_2d
        with pytest.raises(ValueError):
            c2d(A, B, C, D, dt=0.01, method="invalid")


# ---------------------------------------------------------------------------
# Transform
# ---------------------------------------------------------------------------


class TestSimilarityTransform:
    def test_similarity_preserves_poles(self, sys_2d):
        A, B, C, D = sys_2d
        T = np.array([[1.0, 0.5], [0.3, 2.0]])
        A_s, B_s, C_s, D_s = similarity_transform(A, B, C, D, T)
        p_orig = poles(A)
        p_sim = poles(A_s)
        np.testing.assert_allclose(np.sort(p_orig), np.sort(p_sim), rtol=1e-10)

    def test_similarity_D_is_none(self, sys_2d):
        A, B, C, _ = sys_2d
        T = np.eye(2)
        A_s, B_s, C_s, D_s = similarity_transform(A, B, C, None, T)
        assert D_s is None
        np.testing.assert_allclose(A_s, A)


class TestBalreal:
    def test_balreal_hankel_singular_values(self, sys_2d):
        A, B, C, _ = sys_2d
        A_b, B_b, C_b, T, hsv = balreal(A, B, C)
        assert len(hsv) == 2
        assert np.all(hsv >= 0)  # Hankel SV must be non-negative
        assert hsv[0] >= hsv[1]  # Descending order
        # balanced system should preserve poles
        np.testing.assert_allclose(np.sort(poles(A)), np.sort(poles(A_b)), rtol=1e-10)

    def test_balreal_gramians_diagonal(self, sys_2d):
        A, B, C, _ = sys_2d
        A_b, B_b, C_b, _T, _hsv = balreal(A, B, C)
        Wc = gramian_controllability(A_b, B_b)
        Wo = gramian_observability(A_b, C_b)
        # Gramians should be approximately diagonal
        np.testing.assert_allclose(Wc, np.diag(np.diag(Wc)), rtol=1e-6, atol=1e-12)
        np.testing.assert_allclose(Wo, np.diag(np.diag(Wo)), rtol=1e-6, atol=1e-12)
