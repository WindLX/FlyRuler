"""Configuration for the __MODEL_TITLE__ baseline."""

from __future__ import annotations

import numpy as np
from pydantic import BaseModel, ConfigDict, Field


class AircraftConfig(BaseModel):
    """Mass, inertia, and propulsion parameters in SI units."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    mass_kg: float = Field(default=1.0, gt=0.0)
    inertia_kg_m2: list[list[float]] = Field(
        default_factory=lambda: [
            [0.10, 0.0, 0.0],
            [0.0, 0.12, 0.0],
            [0.0, 0.0, 0.15],
        ]
    )
    inertia_inv_kg_m2: list[list[float]] = Field(default_factory=list)
    max_thrust_n: float = Field(default=20.0, ge=0.0)
    propulsion_time_constant_s: float = Field(default=0.1, gt=0.0)

    def model_post_init(self, __context: object) -> None:
        inertia = np.asarray(self.inertia_kg_m2, dtype=np.float64)
        if inertia.shape != (3, 3):
            raise ValueError("inertia_kg_m2 must have shape (3, 3)")
        if not np.allclose(inertia, inertia.T):
            raise ValueError("inertia_kg_m2 must be symmetric")
        if np.min(np.linalg.eigvalsh(inertia)) <= 0.0:
            raise ValueError("inertia_kg_m2 must be positive definite")
        if not self.inertia_inv_kg_m2:
            self.inertia_inv_kg_m2 = np.linalg.inv(inertia).tolist()
            return
        inertia_inv = np.asarray(self.inertia_inv_kg_m2, dtype=np.float64)
        if inertia_inv.shape != (3, 3):
            raise ValueError("inertia_inv_kg_m2 must have shape (3, 3)")
        if not np.allclose(inertia @ inertia_inv, np.eye(3), atol=1e-10):
            raise ValueError("inertia_inv_kg_m2 must invert inertia_kg_m2")
