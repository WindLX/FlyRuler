"""线性化结果容器。"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np


@dataclass
class LinearizationResult:
    """线性化求解结果。"""

    success: bool
    x_op: np.ndarray
    u_op: np.ndarray
    y_op: np.ndarray
    x_dot_op: np.ndarray
    A: np.ndarray
    B: np.ndarray
    C: np.ndarray
    D: np.ndarray
    x_keys: list[str]
    u_keys: list[str]
    y_keys: list[str]
    dt: float
    use_state_transform: bool = False
    T: np.ndarray | None = field(default=None)
    state_mapping: dict[str, str] | None = None

    @property
    def num_states(self) -> int:
        return self.A.shape[0]

    @property
    def num_inputs(self) -> int:
        return self.B.shape[1]

    @property
    def num_outputs(self) -> int:
        return self.C.shape[0]

    def __repr__(self) -> str:
        s = "TRANSFORMED" if self.use_state_transform else "STANDARD"
        return (
            f"LinearizationResult(status={s}, nx={self.num_states}, "
            f"nu={self.num_inputs}, ny={self.num_outputs}, dt={self.dt})"
        )
