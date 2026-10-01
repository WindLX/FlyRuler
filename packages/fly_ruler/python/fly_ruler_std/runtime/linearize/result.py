"""线性化结果容器。"""

from __future__ import annotations

from dataclasses import dataclass, field

from fly_ruler_core import NumpyArray


@dataclass
class LinearizationResult:
    """线性化求解结果。"""

    success: bool
    x_op: NumpyArray
    u_op: NumpyArray
    y_op: NumpyArray
    x_dot_op: NumpyArray
    A: NumpyArray
    B: NumpyArray
    C: NumpyArray
    D: NumpyArray
    x_keys: list[str]
    u_keys: list[str]
    y_keys: list[str]
    dt: float
    use_state_transform: bool = False
    T: NumpyArray | None = field(default=None)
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
