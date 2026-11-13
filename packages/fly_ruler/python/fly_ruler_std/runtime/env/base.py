"""后端无关的单环境与向量环境接口。"""

from __future__ import annotations

import sys
from collections.abc import Callable
from dataclasses import dataclass
from typing import Generic, TypeVar

from fly_ruler_core.artifacts import Artifact
from fly_ruler_core.model.description import ModelDescription
from fly_ruler_core.runtime import (
    BatchModel,
    DiscreteFn,
    JaxArray,
    NumpyArray,
    RuntimeInstance,
    StepFn,
)
from fly_ruler_core.runtime.protocols import BackendRuntime

ArrayT = TypeVar("ArrayT", NumpyArray, JaxArray)
"""环境所用的具体数组类型。"""
ScalarFactory = Callable[[float | int], ArrayT]
"""把 Python 标量转换成后端数组标量的工厂。"""

_STATE_PYTREE_REGISTERED = False


def _register_state_pytree() -> None:
    """在真正使用 JAX 时注册 State，而不让标准 NumPy 环境依赖 JAX。"""
    global _STATE_PYTREE_REGISTERED
    if _STATE_PYTREE_REGISTERED:
        return
    try:
        import jax
    except ImportError as error:
        raise ImportError(
            "JAX environment support requires the 'jax' extra; "
            "install it with 'pip install fly-ruler[jax]'."
        ) from error
    jax.tree_util.register_pytree_node_class(State)
    _STATE_PYTREE_REGISTERED = True


@dataclass(frozen=True)
class State(Generic[ArrayT]):
    """一次环境采样对应的完整运行状态。

    所有数组字段均使用同一种后端数组类型。State 在首次使用 JAX 环境时注册为
    PyTree，因此可作为 `jax.jit`、`jax.vmap` 的输入和输出；标准 NumPy 环境不
    导入 JAX。`custom_data` 用于保存环境外部的附加数组状态。dataclass 冻结字段
    赋值，但不深度冻结数组或自定义数据字典，构造和 step 都保留这些对象引用。

    Attributes:
        step_count: 已完成的离散步数；向量环境共享一个标量计数。
        t: 当前仿真时间；向量环境共享一个标量时间。
        x: 连续状态，单环境形状为 `(n_x,)`，向量环境形状为 `(B, n_x)`。
        xd: 离散状态，单环境形状为 `(n_xd,)`，向量环境形状为 `(B, n_xd)`。
        p: 参数，单环境形状为 `(n_p,)`，向量环境形状为 `(B, n_p)`。
        u: 最近一次输入，单环境形状为 `(n_u,)`，向量环境形状为 `(B, n_u)`。
        y: 最近一次模型输出，单环境形状为 `(n_y,)`，向量环境形状为 `(B, n_y)`。
        effects: 最近一次模型效应，单环境形状为 `(n_e,)`，向量环境形状为 `(B, n_e)`。
        custom_data: 可选的用户数组字典，reset 时设置并在每步原样保留。
    """

    step_count: ArrayT
    """已完成的离散步数；向量环境共享该标量。"""
    t: ArrayT
    """当前仿真时间；向量环境共享该标量。"""
    x: ArrayT
    """连续状态向量，首轴仅在向量环境中表示环境批次。"""
    xd: ArrayT
    """离散状态向量，首轴仅在向量环境中表示环境批次。"""
    p: ArrayT
    """模型参数向量。"""
    u: ArrayT
    """最近一次传入的控制向量。"""
    y: ArrayT
    """最近一次模型计算的输出向量。"""
    effects: ArrayT
    """最近一次模型计算的效应向量。"""
    custom_data: dict[str, ArrayT] | None = None
    """可选的用户自定义数组状态；保留调用方提供的字典与数组对象。"""

    def __post_init__(self) -> None:
        """仅在 JAX 已加载时注册状态 PyTree，普通 NumPy 构造不引入可选后端。"""
        if "jax" in sys.modules:
            _register_state_pytree()

    def tree_flatten(
        self,
    ) -> tuple[
        tuple[
            ArrayT,
            ArrayT,
            ArrayT,
            ArrayT,
            ArrayT,
            ArrayT,
            ArrayT,
            ArrayT,
            dict[str, ArrayT],
        ],
        bool,
    ]:
        """将 State 展平为有序 PyTree 子数组与静态结构标记。

        Returns:
            `(children, has_custom_data)`。`children` 顺序固定为
            `(step_count, t, x, xd, p, u, y, effects, custom_data)`；当
            `custom_data` 为 `None` 时，相应子树用空字典占位并将静态标记设为
            `False`。
        """
        children = (
            self.step_count,
            self.t,
            self.x,
            self.xd,
            self.p,
            self.u,
            self.y,
            self.effects,
            {} if self.custom_data is None else self.custom_data,
        )
        return children, self.custom_data is not None

    @classmethod
    def tree_unflatten(
        cls,
        has_custom_data: bool,
        children: tuple[
            ArrayT,
            ArrayT,
            ArrayT,
            ArrayT,
            ArrayT,
            ArrayT,
            ArrayT,
            ArrayT,
            dict[str, ArrayT],
        ],
    ) -> State[ArrayT]:
        """按 `tree_flatten` 的顺序从子数组恢复 State。

        Args:
            has_custom_data: 配对 flatten 的静态标记；为 `False` 时恢复为
                `custom_data=None`。
            children: 依次为 step_count、t、x、xd、p、u、y、effects 和
                custom_data 的 PyTree 子数组。

        Returns:
            具有原字段布局及自定义数据存在状态的 State。
        """
        step_count, t, x, xd, p, u, y, effects, custom_data = children
        return cls(
            step_count=step_count,
            t=t,
            x=x,
            xd=xd,
            p=p,
            u=u,
            y=y,
            effects=effects,
            custom_data=custom_data if has_custom_data else None,
        )


@dataclass(frozen=True)
class EnvironmentRuntime(Generic[ArrayT]):
    """环境 wrapper 使用的后端函数、默认向量与资源所有者。"""

    description: ModelDescription
    """模型变量空间与路径描述。"""
    continuous_fn: StepFn[ArrayT]
    """计算输出和效应的连续模型函数。"""
    discrete_fn: DiscreteFn[ArrayT]
    """推进连续及离散状态的一步模型函数。"""
    backend: BackendRuntime[ArrayT]
    """构造模型数组的后端。"""
    default_parameters: Callable[[], ArrayT]
    """返回模型默认参数向量。"""
    default_state: Callable[[], ArrayT]
    """返回模型默认连续状态向量或批量矩阵。"""
    default_discrete_state: Callable[[], ArrayT]
    """返回模型默认离散状态向量或批量矩阵。"""
    scalar: ScalarFactory[ArrayT]
    """构造时间与步数使用的后端标量。"""
    dt: float
    """模型离散时间步长。"""
    batch_size: int | None = None
    """批量环境数量；标量环境为 `None`。"""
    owner: Artifact | None = None
    """保持 native 临时模块目录存活的所有者。"""

    def __post_init__(self) -> None:
        """拒绝非正批大小；None 表示标量环境，不额外创建批维度。"""
        if self.batch_size is not None and self.batch_size < 1:
            raise ValueError("EnvironmentRuntime.batch_size must be at least 1")


def _scalar_runtime[ArrayT: (NumpyArray, JaxArray)](
    model: RuntimeInstance[ArrayT],
    scalar: ScalarFactory[ArrayT],
) -> EnvironmentRuntime[ArrayT]:
    """从单模型构造标量环境运行时。"""
    return EnvironmentRuntime(
        description=model.description,
        continuous_fn=model.continuous_fn,
        discrete_fn=model.discrete_fn,
        backend=model.backend,
        default_parameters=model.p.default,
        default_state=model.x.build,
        default_discrete_state=model.xd.build,
        scalar=scalar,
        dt=model.dt,
        owner=model.artifact,
    )


def _batch_runtime[ArrayT: (NumpyArray, JaxArray)](
    model: BatchModel[ArrayT], scalar: ScalarFactory[ArrayT]
) -> EnvironmentRuntime[ArrayT]:
    """从 BatchModel 构造定长向量环境运行时。"""
    return EnvironmentRuntime(
        description=model.description,
        continuous_fn=model.continuous_fn,
        discrete_fn=model.discrete_fn,
        backend=model.backend,
        default_parameters=model.p.default,
        default_state=model.x.build,
        default_discrete_state=model.xd.build,
        scalar=scalar,
        dt=model.dt,
        batch_size=model.batch_size,
        owner=model.artifact,
    )


class FlyRulerEnv(Generic[ArrayT]):
    """基于已编译模型的单环境接口。

    子类负责把具体模型或代码生成目标封装为内部运行时，并提供对应数组类型。
    `reset` 的状态和离散状态缺省值来自编译模型；显式参数会分别覆盖对应默认值。
    """

    array_type: type[ArrayT]
    """该环境公开状态字段所使用的数组类型。"""

    def __init__(
        self, runtime: EnvironmentRuntime[ArrayT], array_type: type[ArrayT]
    ) -> None:
        """创建标量环境。

        Args:
            runtime: 单模型后端函数及默认值；不得包含 batch 维。
            array_type: 后端数组运行时类型，例如 `numpy.ndarray` 或 `jax.Array`。

        Raises:
            ValueError: `runtime` 是批量模型时抛出。
        """
        if runtime.batch_size is not None:
            raise ValueError("FlyRulerEnv requires a scalar runtime")
        self._runtime: EnvironmentRuntime[ArrayT] = runtime
        self.array_type = array_type

    def reset(
        self,
        *,
        x: ArrayT | None = None,
        xd: ArrayT | None = None,
        p: ArrayT | None = None,
        u: ArrayT | None = None,
        custom_data: dict[str, ArrayT] | None = None,
    ) -> State[ArrayT]:
        """初始化环境状态并计算初始输出。

        Args:
            x: 连续状态 `(n_x,)`；省略时用模型状态默认值。
            xd: 离散状态 `(n_xd,)`；省略时用模型离散状态默认值。
            p: 参数 `(n_p,)`；省略时用模型参数默认值。
            u: 初始输入 `(n_u,)`；省略时为零向量。
            custom_data: 用户附加数组字典，之后由 `step` 原样保留。

        Returns:
            `step_count=0`、`t=0` 且含初始输出/效应的 State。
        """
        backend = self._runtime.backend
        spaces = self._runtime.description.spaces

        if x is None:
            x = self._runtime.default_state()
        if xd is None:
            xd = self._runtime.default_discrete_state()
        if p is None:
            p = self._runtime.default_parameters()
        if u is None:
            u = backend.zeros((spaces["u"].total_size,))

        t0 = self._runtime.scalar(0.0)
        result = self._runtime.continuous_fn(t0, x, xd, u, p)

        return State(
            step_count=self._runtime.scalar(0),
            t=t0,
            x=x,
            xd=xd,
            p=p,
            u=u,
            y=result.y,
            effects=result.effects,
            custom_data=custom_data,
        )

    def step(
        self, state: State[ArrayT], u: ArrayT
    ) -> tuple[State[ArrayT], dict[str, ArrayT]]:
        """推进一个离散步并返回新状态和效应信息。

        Args:
            state: 当前环境状态。
            u: 本步输入向量 `(n_u,)`。

        Returns:
            新 State 与包含 `effects` 的信息字典。输出和效应遵循模型
            `discrete_fn` 的一步时序。
        """
        t_next = state.t + self._runtime.dt
        result = self._runtime.discrete_fn(state.t, state.x, state.xd, u, state.p)

        return State(
            step_count=state.step_count + 1,
            t=t_next,
            x=result.x_next,
            xd=result.xd_next,
            p=state.p,
            u=u,
            y=result.y,
            effects=result.effects,
            custom_data=state.custom_data,
        ), {"effects": result.effects}


class FlyRulerVectorizedEnv(Generic[ArrayT]):
    """支持定长批次的向量环境接口。"""

    array_type: type[ArrayT]
    """该环境公开状态字段所使用的数组类型。"""

    def __init__(
        self,
        runtime: EnvironmentRuntime[ArrayT],
        num_envs: int,
        array_type: type[ArrayT],
    ) -> None:
        """创建具有固定环境数量的向量环境。

        Args:
            runtime: 与 `num_envs` 同批次大小的运行时。
            num_envs: 环境数量；必须大于零，批大小为一仍保留二维数组形状。
            array_type: 后端数组运行时类型。

        Raises:
            ValueError: 环境数量无效或与运行时批次不一致时抛出。
        """
        if num_envs < 1:
            raise ValueError("num_envs must be at least 1")
        if runtime.batch_size != num_envs:
            raise ValueError(
                f"runtime batch size {runtime.batch_size} does not match "
                f"num_envs {num_envs}"
            )
        self._runtime: EnvironmentRuntime[ArrayT] = runtime
        self._num_envs = num_envs
        self.array_type = array_type

    def reset(
        self,
        *,
        x: ArrayT | None = None,
        xd: ArrayT | None = None,
        p: ArrayT | None = None,
        u: ArrayT | None = None,
        custom_data: dict[str, ArrayT] | None = None,
    ) -> State[ArrayT]:
        """初始化批量环境并计算各样本的初始输出。

        Args:
            x: 连续状态 `(B, n_x)`；省略时使用已按样本重复的默认值。
            xd: 离散状态 `(B, n_xd)`；省略时使用已按样本重复的默认值。
            p: 参数 `(B, n_p)`；省略时使用已按样本重复的模型默认值。
            u: 初始输入 `(B, n_u)`；省略时为零矩阵，显式值必须带完整批次维。
            custom_data: 用户附加数组字典，之后由 `step` 原样保留。

        Returns:
            共享标量时间/步数、批量模型向量和初始输出组成的 State。
        """
        backend = self._runtime.backend
        n = self._num_envs
        spaces = self._runtime.description.spaces

        if x is None:
            x = self._runtime.default_state()
        if xd is None:
            xd = self._runtime.default_discrete_state()
        if p is None:
            p = self._runtime.default_parameters()
        if u is None:
            u = backend.zeros((n, spaces["u"].total_size))

        t0 = self._runtime.scalar(0.0)
        result = self._runtime.continuous_fn(t0, x, xd, u, p)

        return State(
            step_count=self._runtime.scalar(0),
            t=t0,
            x=x,
            xd=xd,
            p=p,
            u=u,
            y=result.y,
            effects=result.effects,
            custom_data=custom_data,
        )

    def step(
        self, state: State[ArrayT], u: ArrayT
    ) -> tuple[State[ArrayT], dict[str, ArrayT]]:
        """同时推进各环境一个离散步。

        Args:
            state: 当前批量环境状态。
            u: 本步输入 `(B, n_u)`，每行对应一个环境。

        Returns:
            新 State 与包含批量 `effects` 的信息字典；`t` 和 `step_count`
            仍是共享标量。
        """
        t_next = state.t + self._runtime.dt
        result = self._runtime.discrete_fn(state.t, state.x, state.xd, u, state.p)

        return State(
            step_count=state.step_count + 1,
            t=t_next,
            x=result.x_next,
            xd=result.xd_next,
            p=state.p,
            u=u,
            y=result.y,
            effects=result.effects,
            custom_data=state.custom_data,
        ), {"effects": result.effects}
