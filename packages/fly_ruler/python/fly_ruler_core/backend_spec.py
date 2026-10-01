"""把一种代码生成方言与一种运行时数组 ABI 连接的强类型边界。

本模块刻意保持轻依赖：既不导入可选的数值库，也不导入具体的生成器实现。
`backends.py` 用两个惰性工厂构造 `Backend`，Compiler 向它索取生成器，
VariableView 把扁平向量打包委托给它的运行时代理。把两个工厂放在一起可以
避免 CasADi 生成的模块被错误地配上 NumPy 的矩阵转换规则。

当可选依赖缺失时，`MissingBackend` 仍保证公开命名空间可导入，但它不是
回退后端：任何操作都会立刻抛出安装错误，FlyRuler 不会靠静默切换后端来
改变数值语义。
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Generic, NoReturn, Protocol, TypeVar

from ._core import PyCompiledPlan
from .artifacts import GeneratedModule, ResourceMap
from .basic import SO3Integrator

ArrayT = TypeVar("ArrayT")
"""后端数组类型变量，由具体后端绑定到对应的数组实现。"""

if TYPE_CHECKING:
    from .runtime.backend import BuildValue, NumpyArray


class BackendGenerator(Protocol[ArrayT]):
    """由 Python 模块生成器实现的内部编译边界。"""

    def compile(
        self,
        plan: PyCompiledPlan,
        resource_map: ResourceMap | None = None,
        dt: float = 0.01,
        integrator: str = "euler",
        so3_integrator: SO3Integrator = "rkmk",
    ) -> GeneratedModule[ArrayT]:
        """把编译计划降级为指定后端方言的生成模块。

        Args:
            plan: Rust 产出的编译计划。
            resource_map: 资源名到实现的映射，默认 None。
            dt: 离散化步长（秒），默认 0.01。
            integrator: 连续系统积分方法，默认 "euler"。
            so3_integrator: SO(3) 流形积分方式，默认 "rkmk"。

        Returns:
            生成的后端模块，含源码与各函数句柄。
        """
        ...

    def restore(
        self,
        plan: PyCompiledPlan,
        source_code: str,
        resource_map: ResourceMap | None = None,
    ) -> GeneratedModule[ArrayT]:
        """用已有源码恢复生成模块，而不重新生成代码。

        Args:
            plan: Rust 产出的编译计划。
            source_code: 之前生成的模块源码。
            resource_map: 资源名到实现的映射，默认 None。

        Returns:
            恢复出的后端模块。
        """
        ...


class RuntimeOps(Protocol[ArrayT]):
    """编译模型运行时边界所需的数组操作。

    Note:
        多数方法保持后端原生数值；`to_numpy` 是宿主侧求解器、记录器与
        用户代码使用的所有权边界，CasADi 与 JAX 在此定义符号值拒绝与
        可写拷贝语义。
    """

    @staticmethod
    def array(data: BuildValue[ArrayT], shape: tuple[int, ...]) -> ArrayT:
        """按给定形状构造后端数组。

        Args:
            data: 数组初值，可为嵌套序列。
            shape: 目标形状。

        Returns:
            后端原生数组。
        """
        ...

    @staticmethod
    def zeros(shape: tuple[int, ...]) -> ArrayT:
        """构造全零后端数组。

        Args:
            shape: 数组形状。

        Returns:
            全零数组。
        """
        ...

    @staticmethod
    def flatten(x: ArrayT) -> ArrayT:
        """把数组展平成一维。

        Args:
            x: 输入数组。

        Returns:
            一维数组。
        """
        ...

    @staticmethod
    def reshape(x: ArrayT, shape: tuple[int, ...]) -> ArrayT:
        """在不复制数据的前提下重排数组形状。

        Args:
            x: 输入数组。
            shape: 目标形状。

        Returns:
            重排后的数组。
        """
        ...

    @staticmethod
    def slice(x: ArrayT, start: int, stop: int) -> ArrayT:
        """取数组的半开区间切片。

        Args:
            x: 输入数组。
            start: 起始下标（含）。
            stop: 结束下标（不含）。

        Returns:
            切片结果。
        """
        ...

    @staticmethod
    def size(x: ArrayT) -> int:
        """返回数组的元素总数。

        Args:
            x: 输入数组。

        Returns:
            元素个数。
        """
        ...

    @staticmethod
    def concatenate(arrays: list[ArrayT], axis: int = 0) -> ArrayT:
        """沿指定轴拼接多个数组。

        Args:
            arrays: 待拼接的数组列表。
            axis: 拼接轴，默认 0。

        Returns:
            拼接结果。
        """
        ...

    @staticmethod
    def to_numpy(data: BuildValue[ArrayT], *, copy: bool = True) -> NumpyArray:
        """把后端数组转换成宿主侧 NumPy 数组。

        Args:
            data: 待转换的值。
            copy: 是否返回可写副本，默认 True。

        Returns:
            NumPy 数组。
        """
        ...


@dataclass(frozen=True)
class Backend(Generic[ArrayT]):
    """配对好的代码生成后端与运行时后端。

    Args:
        name: 后端名称，如 "numpy"、"jax"、"casadi"。
        codegen_factory: 惰性返回模块生成器的工厂。
        runtime_factory: 惰性返回运行时操作类的工厂。
    """

    name: str
    """后端名称。"""
    codegen_factory: Callable[[], BackendGenerator[ArrayT]]
    """返回模块生成器的惰性工厂。"""
    runtime_factory: Callable[[], type[RuntimeOps[ArrayT]]]
    """返回运行时操作类的惰性工厂。"""
    _runtime: RuntimeOps[ArrayT] | None = field(default=None, init=False, repr=False)

    @property
    def runtime(self) -> RuntimeOps[ArrayT]:
        """返回运行时操作实例，首次访问时构造并缓存。

        Returns:
            运行时操作实例。
        """
        runtime = self._runtime
        if runtime is None:
            runtime = self.runtime_factory()()
            object.__setattr__(self, "_runtime", runtime)
        return runtime

    def array(self, data: BuildValue[ArrayT], shape: tuple[int, ...]) -> ArrayT:
        """按给定形状构造后端数组。

        Args:
            data: 数组初值。
            shape: 目标形状。

        Returns:
            后端原生数组。
        """
        return self.runtime.array(data, shape)

    def zeros(self, shape: tuple[int, ...]) -> ArrayT:
        """构造全零后端数组。

        Args:
            shape: 数组形状。

        Returns:
            全零数组。
        """
        return self.runtime.zeros(shape)

    def flatten(self, x: ArrayT) -> ArrayT:
        """把数组展平成一维。

        Args:
            x: 输入数组。

        Returns:
            一维数组。
        """
        return self.runtime.flatten(x)

    def reshape(self, x: ArrayT, shape: tuple[int, ...]) -> ArrayT:
        """在不复制数据的前提下重排数组形状。

        Args:
            x: 输入数组。
            shape: 目标形状。

        Returns:
            重排后的数组。
        """
        return self.runtime.reshape(x, shape)

    def slice(self, x: ArrayT, start: int, stop: int) -> ArrayT:
        """取数组的半开区间切片。

        Args:
            x: 输入数组。
            start: 起始下标（含）。
            stop: 结束下标（不含）。

        Returns:
            切片结果。
        """
        return self.runtime.slice(x, start, stop)

    def size(self, x: ArrayT) -> int:
        """返回数组的元素总数。

        Args:
            x: 输入数组。

        Returns:
            元素个数。
        """
        return self.runtime.size(x)

    def concatenate(self, arrays: list[ArrayT], axis: int = 0) -> ArrayT:
        """沿指定轴拼接多个数组。

        Args:
            arrays: 待拼接的数组列表。
            axis: 拼接轴，默认 0。

        Returns:
            拼接结果。
        """
        return self.runtime.concatenate(arrays, axis=axis)

    def to_numpy(self, data: BuildValue[ArrayT], *, copy: bool = True) -> NumpyArray:
        """把后端数组转换成宿主侧 NumPy 数组。

        Args:
            data: 待转换的值。
            copy: 是否返回可写副本，默认 True。

        Returns:
            NumPy 数组。
        """
        return self.runtime.to_numpy(data, copy=copy)

    def create_codegen(self) -> BackendGenerator[ArrayT]:
        """构造该后端的模块生成器。

        Returns:
            新的模块生成器实例。
        """
        return self.codegen_factory()


@dataclass(frozen=True)
class MissingBackend(Generic[ArrayT]):
    """可选后端未安装时代替它的占位对象。

    Args:
        name: 缺失的后端名称，如 "jax"、"casadi"。
    """

    name: str
    """缺失的后端名称。"""

    def _raise(self) -> NoReturn:
        install_target = (
            "fly-ruler" if self.name == "casadi" else f"fly-ruler[{self.name}]"
        )
        raise ImportError(
            f"Backend '{self.name}' is not available. "
            f"Install it with 'pip install {install_target}'."
        )

    @property
    def runtime(self) -> RuntimeOps[ArrayT]:
        """占位实现，访问时提示安装缺失后端。

        Returns:
            运行时操作实例，但占位实现不会正常返回。

        Raises:
            ImportError: 后端依赖未安装。
        """
        self._raise()

    def array(self, data: BuildValue[ArrayT], shape: tuple[int, ...]) -> ArrayT:
        """占位实现，提示安装缺失后端。

        Args:
            data: 数组初值。
            shape: 目标形状。

        Returns:
            后端原生数组，但占位实现不会正常返回。

        Raises:
            ImportError: 后端依赖未安装。
        """
        self._raise()

    def zeros(self, shape: tuple[int, ...]) -> ArrayT:
        """占位实现，提示安装缺失后端。

        Args:
            shape: 数组形状。

        Returns:
            全零数组，但占位实现不会正常返回。

        Raises:
            ImportError: 后端依赖未安装。
        """
        self._raise()

    def flatten(self, x: ArrayT) -> ArrayT:
        """占位实现，提示安装缺失后端。

        Args:
            x: 输入数组。

        Returns:
            一维数组，但占位实现不会正常返回。

        Raises:
            ImportError: 后端依赖未安装。
        """
        self._raise()

    def reshape(self, x: ArrayT, shape: tuple[int, ...]) -> ArrayT:
        """占位实现，提示安装缺失后端。

        Args:
            x: 输入数组。
            shape: 目标形状。

        Returns:
            重排后的数组，但占位实现不会正常返回。

        Raises:
            ImportError: 后端依赖未安装。
        """
        self._raise()

    def slice(self, x: ArrayT, start: int, stop: int) -> ArrayT:
        """占位实现，提示安装缺失后端。

        Args:
            x: 输入数组。
            start: 起始下标（含）。
            stop: 结束下标（不含）。

        Returns:
            切片结果，但占位实现不会正常返回。

        Raises:
            ImportError: 后端依赖未安装。
        """
        self._raise()

    def size(self, x: ArrayT) -> int:
        """占位实现，提示安装缺失后端。

        Args:
            x: 输入数组。

        Returns:
            元素个数，但占位实现不会正常返回。

        Raises:
            ImportError: 后端依赖未安装。
        """
        self._raise()

    def concatenate(self, arrays: list[ArrayT], axis: int = 0) -> ArrayT:
        """占位实现，提示安装缺失后端。

        Args:
            arrays: 待拼接的数组列表。
            axis: 拼接轴，默认 0。

        Returns:
            拼接结果，但占位实现不会正常返回。

        Raises:
            ImportError: 后端依赖未安装。
        """
        self._raise()

    def to_numpy(self, data: BuildValue[ArrayT], *, copy: bool = True) -> NumpyArray:
        """占位实现，提示安装缺失后端。

        Args:
            data: 待转换的值。
            copy: 是否返回可写副本，默认 True。

        Returns:
            NumPy 数组，但占位实现不会正常返回。

        Raises:
            ImportError: 后端依赖未安装。
        """
        self._raise()

    def create_codegen(self) -> BackendGenerator[ArrayT]:
        """占位实现，提示安装缺失后端。

        Returns:
            模块生成器，但占位实现不会正常返回。

        Raises:
            ImportError: 后端依赖未安装。
        """
        self._raise()


__all__ = ["Backend", "BackendGenerator", "MissingBackend", "RuntimeOps"]
