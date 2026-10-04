"""FlyRuler 模型环境与状态容器。

公开入口：
    State — JAX PyTree 兼容的环境状态 dataclass。
    FlyRulerEnv / FlyRulerVectorizedEnv — 可扩展的单环境和定长批量基类。
    NumpyEnv — 直接执行 NumPy 编译模型，不加载 JAX。
    JaxEnv / JaxVectorizedEnv — 惰性加载 JAX 的标量/向量环境。
    CasADiEnv / CasADiVectorizedEnv — 转成 native NumPy/native batch 执行。

`reset` 对 `x` 和 `xd` 使用编译模型声明的状态默认值；显式提供的值覆盖相应默认。
单环境向量采用一维布局，向量环境采用 `(B, n)` 布局且 B=1 时不压缩批次维。
"""

from .base import FlyRulerEnv, FlyRulerVectorizedEnv, State
from .casadi import CasADiEnv, CasADiVectorizedEnv
from .jax import JaxEnv, JaxVectorizedEnv
from .numpy import NumpyEnv
from .torch import TorchEnv, TorchVectorizedEnv

__all__ = [
    "State",
    "FlyRulerEnv",
    "FlyRulerVectorizedEnv",
    "NumpyEnv",
    "TorchEnv",
    "TorchVectorizedEnv",
    "JaxEnv",
    "JaxVectorizedEnv",
    "CasADiEnv",
    "CasADiVectorizedEnv",
]
