"""线性化结果容器。"""

from __future__ import annotations

from dataclasses import dataclass, field

from fly_ruler_core.runtime import NumpyArray


@dataclass
class LinearizationResult:
    """线性化求解结果。"""

    success: bool
    """线性化是否成功。"""

    x_op: NumpyArray
    """操作点连续状态向量，一维扁平数组，顺序与 `x_keys` 一致。"""

    u_op: NumpyArray
    """操作点输入向量，一维扁平数组，顺序与 `u_keys` 一致。"""

    y_op: NumpyArray
    """操作点输出向量，一维扁平数组，顺序与 `y_keys` 一致。"""

    x_dot_op: NumpyArray
    """操作点的连续状态导数，一维扁平数组。"""

    A: NumpyArray
    """状态矩阵，形状 `(num_states, num_states)`。"""

    B: NumpyArray
    """输入矩阵，形状 `(num_states, num_inputs)`。"""

    C: NumpyArray
    """输出矩阵，形状 `(num_outputs, num_states)`。"""

    D: NumpyArray
    """直通矩阵，形状 `(num_outputs, num_inputs)`。"""

    x_keys: list[str]
    """被线性化的连续状态完整路径列表。"""

    u_keys: list[str]
    """被线性化的输入完整路径列表。"""

    y_keys: list[str]
    """被线性化的输出完整路径列表。"""

    dt: float
    """线性化模型的采样周期，单位秒。"""

    use_state_transform: bool = False
    """是否应用了状态变换，默认 `False`。"""

    T: NumpyArray | None = field(default=None)
    """状态变换矩阵；未变换时为 `None`。"""

    state_mapping: dict[str, str] | None = None
    """状态变换映射 `{状态路径: 输出路径}`；未变换时为 `None`。"""

    @property
    def num_states(self) -> int:
        """连续状态维数，取 `A` 的行数。"""
        return self.A.shape[0]

    @property
    def num_inputs(self) -> int:
        """输入维数，取 `B` 的列数。"""
        return self.B.shape[1]

    @property
    def num_outputs(self) -> int:
        """输出维数，取 `C` 的行数。"""
        return self.C.shape[0]

    def __repr__(self) -> str:
        """显示是否采用状态变换及线性系统的状态、输入和输出维数。"""
        s = "TRANSFORMED" if self.use_state_transform else "STANDARD"
        return (
            f"LinearizationResult(status={s}, nx={self.num_states}, "
            f"nu={self.num_inputs}, ny={self.num_outputs}, dt={self.dt})"
        )
