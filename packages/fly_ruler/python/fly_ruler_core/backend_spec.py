"""定义相互独立的生成协议与执行提供者协议。"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Generic, Protocol, TypeVar

if TYPE_CHECKING:
    from fly_ruler_core.artifacts.types import ArtifactDraft
    from fly_ruler_core.compiler.options import CompileOptions
    from fly_ruler_core.model.program import ModelProgram, TargetProgram
    from fly_ruler_core.runtime.backend import BuildValue, NumpyArray
    from fly_ruler_core.runtime.bound import BoundProgram

ArrayT = TypeVar("ArrayT")


class BackendGenerator(Protocol):
    """从模型事实生成尚未提交的文件草稿。"""

    def emit(
        self, program: ModelProgram, stage: Path, *, options: CompileOptions
    ) -> ArtifactDraft:
        """在指定暂存目录中生成目标文件。

        Args:
            program: 已准备的模型事实、program.resources及其统一只读资产。
            stage: 由产物发布层提供的暂存目录。
            options: 生成选项，包含依赖裁切策略。

        Returns:
            文件角色、生成元数据和可选诊断组成的草稿。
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
class BackendRuntime(Generic[ArrayT]):
    """绑定已有目标文件并提供运行期数组操作。"""

    name: str
    """参与目标身份的稳定后端名称。"""
    runtime_factory: Callable[[], type[RuntimeOps[ArrayT]]]
    """取得用于数组构造与转换的操作类。"""
    bind: Callable[[TargetProgram[object]], BoundProgram[ArrayT]]
    """将保存文件绑定为本实例拥有的执行函数。"""
    options: Mapping[str, str] = field(default_factory=dict)
    """后端数值选项；绑定时须与保存目标一致。"""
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


@dataclass(frozen=True)
class Backend(Generic[ArrayT]):
    """将生成器工厂与同名的执行提供者工厂配对。"""

    name: str
    """参与目标身份的稳定后端名称。"""
    codegen_factory: Callable[[], BackendGenerator]
    """创建只写生成文件的新生成器。"""
    runtime_factory: Callable[[], BackendRuntime[ArrayT]]
    """取得可独立使用的执行提供者。"""
    options: Mapping[str, str] = field(default_factory=dict)
    """后端数值选项；绑定时须与保存目标一致。"""

    def create_codegen(self) -> BackendGenerator:
        """创建新的文件生成器。

        Returns:
            实现文件生成协议的后端生成器。
        """
        return self.codegen_factory()


__all__ = ["Backend", "BackendGenerator", "BackendRuntime", "RuntimeOps"]
