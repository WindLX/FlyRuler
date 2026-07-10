"""Configuration tests."""

from __future__ import annotations

import numpy as np

from __MODEL_PACKAGE__.config import AircraftConfig


def test_inertia_inverse_is_consistent() -> None:
    cfg = AircraftConfig()
    inertia = np.asarray(cfg.inertia_kg_m2)
    inverse = np.asarray(cfg.inertia_inv_kg_m2)

    np.testing.assert_allclose(inertia @ inverse, np.eye(3), atol=1e-10)
