from abc import ABC, abstractmethod
from typing import Generic, Protocol, Type

from .basic import ManifoldIndicesPlan
from .core import MathBackend, Symbol


# 定义连续 ODE 函数签名: f(t, x) -> x_dot
class ContinuousODE(Protocol, Generic[Symbol]):
    def __call__(self, t: Symbol, x: Symbol, /) -> Symbol: ...


class Integrator(ABC, Generic[Symbol]):
    """
    积分器构建工厂。
    将连续时间 ODE 转换为离散时间状态更新映射。
    """

    def __init__(
        self,
        backend: Type[MathBackend[Symbol]],
        dt: float,
        manifold_indices_plan: ManifoldIndicesPlan,
    ):
        """
        Args:
            backend: 数学后端
            dt: 固定时间步长
            manifold_indices_dict: 需要进行流形投影(归一化)的状态索引列表。
                              Dict[ManifoldType, List[List[int]]],
                              例如 {"Quaternion": [[0,1,2,3], [7,8,9,10]]}
                              表示有两个四元数分别位于这些索引上。
        """
        self.backend = backend
        self.dt = dt
        self.manifold_indices_plan = manifold_indices_plan

    @abstractmethod
    def apply_manifold_projection(self, x_next: Symbol) -> Symbol:
        raise NotImplementedError

    @abstractmethod
    def step(self, t: Symbol, x: Symbol, ode_fn: ContinuousODE[Symbol]) -> Symbol:
        """计算一步积分: x[k] -> x[k+1]"""
        raise NotImplementedError
