"""Configuration for the __MODEL_TITLE__ baseline."""

from __future__ import annotations

import numpy as np
from pydantic import BaseModel, Field


class AircraftConfig(BaseModel):
    """Mass, inertia, and propulsion parameters in SI units."""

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
        if not self.inertia_inv_kg_m2:
            inertia = np.asarray(self.inertia_kg_m2, dtype=np.float64)
            if inertia.shape != (3, 3):
                raise ValueError("inertia_kg_m2 must have shape (3, 3)")
            self.inertia_inv_kg_m2 = np.linalg.inv(inertia).tolist()
