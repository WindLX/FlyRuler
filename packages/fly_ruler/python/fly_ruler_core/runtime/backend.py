"""后端原生的扁平向量打包操作，供 `VariableView` 使用。

本模块不负责表达式求值，生成的模块内部自带 `np`/`ca`/`jnp` 表达式。
运行时后端只在用户调用 `build` 或 `read` 时，把按路径索引的值与 FlyRuler
的扁平公开 ABI 相互转换：映射到后端数组，再到行主序扁平向量，最后交给
生成函数。

NumPy 与 JAX 本身使用行主序语义；CasADi 矩阵按列主序存储，因此
`flatten` 采用 `vec(x.T)`，`reshape` 执行其精确逆运算。单独改动任意一侧
都会静默转置矩阵参数与输出，所以转换约定显式记录在这个边界上。

CasADi 与 JAX 的导入保持惰性，基础 NumPy 安装无需可选依赖即可导入本模块。
JAX 数组不可变，`np.asarray(jax_array)` 可能是只读的零拷贝视图；
`RuntimeInstance.to_numpy(copy=True)` 是需要可写宿主存储时的所有权边界。
"""

from __future__ import annotations

from types import ModuleType
from typing import TYPE_CHECKING, Any, Generic, Literal, TypeVar, cast

import numpy as np
from numpy.typing import ArrayLike, NDArray

type NumpyArray = NDArray[np.float64]

# `BuildValue` 有意比生成函数的输入更宽。
# VariableView.build() 与显式的主机传输边界都接受它，
# 标量/列表/元组这类便捷值在此一次性转换。
# 数值执行仍保持后端原生；`RuntimeInput` 则额外承认
# 一种常见且定义明确的情形：把 NumPy 工作点
# 传给 CasADi 或 JAX 生成的函数。
type BuildValue[ArrayT] = ArrayT | ArrayLike
type RuntimeInput[ArrayT] = ArrayT | NumpyArray
SymbolArrayT = TypeVar("SymbolArrayT")

if TYPE_CHECKING:
    import casadi as ca
    import jax

    type JaxArray = jax.Array
    type CasadiArray = ca.SX | ca.DM | ca.MX
    type CasadiDMArray = ca.DM
    type CasadiSXArray = ca.SX
    type CasadiMXArray = ca.MX
else:
    type JaxArray = Any
    type CasadiArray = Any
    type CasadiDMArray = Any
    type CasadiSXArray = Any
    type CasadiMXArray = Any


class _NumPyRuntime:
    """NumPy 后端的扁平向量操作实现。

    所有方法都是静态方法，直接以 `numpy` 数组完成构造、重塑与拼接，
    不保存任何后端状态。
    """

    @staticmethod
    def array(data: BuildValue[NumpyArray], shape: tuple[int, ...]) -> NumpyArray:
        """把标量、序列或数组值构造为指定形状的 NumPy 数组。

        Args:
            data: 待转换的标量、序列或数组，元素总数必须等于形状的元素总数。
            shape: 目标形状，元素按行主序填充。

        Returns:
            形状为 `shape`、类型为 `float64` 的 NumPy 数组。

        Raises:
            ValueError: 当 `data` 的元素总数与 `shape` 的元素总数不一致时抛出。
        """
        value = np.asarray(data, dtype=np.float64)
        expected_size = int(np.prod(shape, dtype=np.int64))
        if value.size != expected_size:
            raise ValueError(
                f"expected {expected_size} values for shape {shape}, got {value.size}"
            )
        return value.reshape(shape)

    @staticmethod
    def zeros(shape: tuple[int, ...]) -> NumpyArray:
        """构造指定形状的全零 NumPy 数组。

        Args:
            shape: 目标形状。

        Returns:
            形状为 `shape`、类型为 `float64` 的全零数组。
        """
        return np.zeros(shape)

    @staticmethod
    def flatten(x: NumpyArray) -> NumpyArray:
        """把数组展平为行主序一维向量。

        Args:
            x: 待展平的 NumPy 数组。

        Returns:
            元素顺序为行主序的一维 NumPy 数组。
        """
        return np.asarray(x).flatten()

    @staticmethod
    def reshape(x: NumpyArray, shape: tuple[int, ...]) -> NumpyArray:
        """按行主序把数组重塑为指定形状。

        Args:
            x: 待重塑的 NumPy 数组。
            shape: 目标形状，元素总数必须与 `x` 一致。

        Returns:
            形状为 `shape` 的 NumPy 数组。
        """
        return np.reshape(x, shape)

    @staticmethod
    def slice(x: NumpyArray, start: int, stop: int) -> NumpyArray:
        """取数组在 `[start, stop)` 区间上的一维切片。

        Args:
            x: 待切片的 NumPy 数组。
            start: 起始下标，包含该位置。
            stop: 结束下标，不包含该位置。

        Returns:
            切片得到的 NumPy 数组视图。
        """
        return x[start:stop]

    @staticmethod
    def size(x: NumpyArray) -> int:
        """返回数组的元素总数。

        Args:
            x: 待统计的 NumPy 数组。

        Returns:
            元素总数，以 Python `int` 返回。
        """
        return int(x.size)

    @staticmethod
    def concatenate(arrays: list[NumpyArray], axis: int = 0) -> NumpyArray:
        """沿指定轴拼接多个 NumPy 数组。

        Args:
            arrays: 待拼接的数组列表，除拼接轴外形状必须一致。
            axis: 拼接轴，默认为 0。

        Returns:
            拼接后的 NumPy 数组。
        """
        return np.concatenate(arrays, axis=axis)

    @staticmethod
    def to_numpy(data: BuildValue[NumpyArray], *, copy: bool = True) -> NumpyArray:
        """把值转换为 C 连续的行主序 NumPy 数组。

        Args:
            data: 待转换的标量、序列或数组。
            copy: 是否强制复制，默认为 `True`；为 `False` 时可能返回只读或
                与原对象共享存储的视图。

        Returns:
            类型为 `float64`、按 C 顺序存储的 NumPy 数组。
        """
        if copy:
            return np.array(data, dtype=np.float64, order="C", copy=True)
        return np.asarray(data, dtype=np.float64, order="C")


class _CasADiRuntime:
    """CasADi 后端的扁平向量操作实现。

    FlyRuler 的公开 ABI 使用行主序，CasADi 矩阵使用列主序，因此扁平化与
    重塑必须成对进行。若未安装 CasADi，任何方法在首次使用时会抛出
    `ImportError`。
    """

    @staticmethod
    def _require_casadi() -> ModuleType:
        """在首次使用 CasADi 数组操作时加载可选依赖；缺失时给出安装入口。"""
        try:
            import casadi as ca
        except ImportError as exc:
            raise ImportError(
                "Backend 'casadi' is not available. "
                "Install it with 'pip install fly-ruler'."
            ) from exc
        return ca

    @staticmethod
    def array(data: BuildValue[CasadiArray], shape: tuple[int, ...]) -> CasadiArray:
        """把值构造为指定形状的 CasADi 矩阵，保持符号对象原样。

        Symbolic `SX`/`MX` 值直接透传，宿主值先转换为 `DM`；随后按 FlyRuler
        的行主序 ABI 规范化，不改变物理布局。

        Args:
            data: 宿主标量、序列、数组，或已有的 `SX`/`DM`/`MX` 值。
            shape: 目标形状，元素按行主序解释。

        Returns:
            形状为 `shape` 的 CasADi 矩阵，符号输入保持其符号类型。

        Raises:
            ValueError: 当值的元素总数与 `shape` 的元素总数不一致时抛出。
        """
        ca = _CasADiRuntime._require_casadi()
        expected_size = int(np.prod(shape, dtype=np.int64))

        # CasADi 符号矩阵不能经过 `ca.DM` 转换：
        # 那样做要么拒绝 SX/MX，要么破坏它们的符号身份。
        # 这是唯一需要显式类型检查的可选库边界。
        # 主机值会被转换为 DM，而原生的 SX/DM/MX 值
        # 原样通过。
        if isinstance(data, ca.SX | ca.DM | ca.MX):
            value = data
        else:
            value = ca.DM(np.asarray(data, dtype=np.float64))
        if int(value.numel()) != expected_size:
            raise ValueError(
                f"expected {expected_size} values for shape {shape}, "
                f"got {int(value.numel())}"
            )

        # FlyRuler 的公开平铺 ABI 是行主序。
        # 用 vec(value.T) 展平并施加逆 reshape，
        # 可把行/列向量、主机矩阵与符号矩阵统一为规范形式，
        # 同时不改变其后端类型，也不转置其物理布局。
        flat = ca.vec(value.T)
        return _CasADiRuntime.reshape(flat, shape)

    @staticmethod
    def zeros(shape: tuple[int, ...]) -> CasadiArray:
        """构造指定形状的全零 CasADi 矩阵。

        Args:
            shape: 目标形状，支持一维与二维。

        Returns:
            形状为 `shape`、元素全为 0 的 `DM` 矩阵。
        """
        ca = _CasADiRuntime._require_casadi()

        # CasADi DM.zeros 接受位置参数形式的整数，而不是元组
        if len(shape) == 1:
            return cast(CasadiArray, ca.DM.zeros(shape[0]))
        return cast(CasadiArray, ca.DM.zeros(shape[0], shape[1]))

    @staticmethod
    def flatten(x: CasadiArray) -> CasadiArray:
        """把 CasADi 矩阵展平为行主序列向量。

        Args:
            x: 待展平的 CasADi 矩阵。

        Returns:
            按行主序排列的列向量。
        """
        ca = _CasADiRuntime._require_casadi()

        # FlyRuler 向量采用与 NumPy 兼容的行主序外部布局。CasADi 的 vec
        # 是列主序，因此先转置对矩阵和列向量而言都正好是
        # 行主序展平操作。
        return cast(CasadiArray, ca.vec(x.T))

    @staticmethod
    def reshape(x: CasadiArray, shape: tuple[int, ...]) -> CasadiArray:
        """把 `vec(x.T)` 的结果还原为指定形状。

        Args:
            x: 由 `flatten` 产生的行主序列向量。
            shape: 目标形状，支持一维与二维。

        Returns:
            形状为 `shape` 的 CasADi 矩阵。
        """
        ca = _CasADiRuntime._require_casadi()

        # ca.reshape 接受拆开的位置参数
        if len(shape) == 1:
            return cast(CasadiArray, ca.reshape(x, shape[0], 1))
        # `vec(matrix.T)` 的逆操作：按列主序填充 (cols, rows) 的 CasADi 矩阵，
        # 再转置为声明的 FlyRuler 形状。
        return cast(CasadiArray, ca.reshape(x, shape[1], shape[0]).T)

    @staticmethod
    def slice(x: CasadiArray, start: int, stop: int) -> CasadiArray:
        """取 CasADi 矩阵在 `[start, stop)` 区间上的切片。

        Args:
            x: 待切片的 CasADi 矩阵。
            start: 起始下标，包含该位置。
            stop: 结束下标，不包含该位置。

        Returns:
            切片得到的 CasADi 矩阵。
        """
        return x[start:stop]

    @staticmethod
    def size(x: CasadiArray) -> int:
        """返回 CasADi 矩阵的元素总数。

        Args:
            x: 待统计的 CasADi 矩阵。

        Returns:
            元素总数，以 Python `int` 返回。
        """
        return int(x.numel())

    @staticmethod
    def concatenate(arrays: list[CasadiArray], axis: int = 0) -> CasadiArray:
        """沿指定轴拼接多个 CasADi 矩阵。

        Args:
            arrays: 待拼接的矩阵列表。
            axis: 拼接轴，`0` 表示纵向拼接，其余值表示横向拼接，默认为 0。

        Returns:
            拼接后的 CasADi 矩阵。
        """
        ca = _CasADiRuntime._require_casadi()

        if axis == 0:
            return cast(CasadiArray, ca.vertcat(*arrays))
        return cast(CasadiArray, ca.horzcat(*arrays))

    @staticmethod
    def to_numpy(data: BuildValue[CasadiArray], *, copy: bool = True) -> NumpyArray:
        """把 CasADi 值转换为宿主 NumPy 数组。

        含自由变量的 `SX`/`MX` 无法在宿主端表示，会被显式拒绝；常量符号
        表达式先经 `ca.evalf` 求值。

        Args:
            data: 待转换的 CasADi 值或宿主值。
            copy: 是否强制复制，默认为 `True`。

        Returns:
            类型为 `float64`、按 C 顺序存储的 NumPy 数组。

        Raises:
            TypeError: 当 `data` 是含自由变量的符号 `SX`/`MX` 时抛出。
        """
        ca = _CasADiRuntime._require_casadi()

        # SX/MX 可能表示常量表达式，也可能表示含自由符号的图。NumPy 无法
        # 在不破坏含义的前提下表示后者，
        # 因此在主机边界显式拒绝。
        if isinstance(data, ca.SX | ca.MX) and not bool(data.is_constant()):
            raise TypeError(
                "cannot convert a symbolic CasADi value with free variables "
                "to a NumPy array; evaluate it first"
            )
        if isinstance(data, ca.SX | ca.MX):
            data = ca.evalf(data)
        if copy:
            return np.array(data, dtype=np.float64, order="C", copy=True)
        return np.asarray(data, dtype=np.float64, order="C")


class _CasADiDMRuntime:
    """只接受数值 DM 的数组操作，保持与符号运行时一致的行主序公开 ABI。"""

    @staticmethod
    def array(data: BuildValue[CasadiDMArray], shape: tuple[int, ...]) -> CasadiDMArray:
        """把数值初值转换为指定逻辑 shape 的 DM；矩阵按公开行主序恢复。"""
        return cast(CasadiDMArray, _CasADiRuntime.array(data, shape))

    @staticmethod
    def zeros(shape: tuple[int, ...]) -> CasadiDMArray:
        """创建指定逻辑 shape 的数值零 DM，空向量保持零元素。"""
        return cast(CasadiDMArray, _CasADiRuntime.zeros(shape))

    @staticmethod
    def flatten(x: CasadiDMArray) -> CasadiDMArray:
        """按逻辑矩阵的行主序展平 DM，不使用 CasADi 默认列主序。"""
        return cast(CasadiDMArray, _CasADiRuntime.flatten(x))

    @staticmethod
    def reshape(x: CasadiDMArray, shape: tuple[int, ...]) -> CasadiDMArray:
        """按行主序从扁平 DM 恢复向量或矩阵，与 flatten 互逆。"""
        return cast(CasadiDMArray, _CasADiRuntime.reshape(x, shape))

    @staticmethod
    def slice(x: CasadiDMArray, start: int, stop: int) -> CasadiDMArray:
        """取得扁平 DM 的半开区间 [start, stop)，不改变公开顺序。"""
        return cast(CasadiDMArray, _CasADiRuntime.slice(x, start, stop))

    @staticmethod
    def size(x: CasadiDMArray) -> int:
        """返回 DM 的元素数，而不是矩阵行数。"""
        return _CasADiRuntime.size(x)

    @staticmethod
    def concatenate(arrays: list[CasadiDMArray], axis: int = 0) -> CasadiDMArray:
        """axis 为零时纵向拼接 DM，否则横向拼接，维数检查交给 CasADi。"""
        ca = _CasADiRuntime._require_casadi()
        if axis == 0:
            return cast(CasadiDMArray, ca.vertcat(*arrays))
        return cast(CasadiDMArray, ca.horzcat(*arrays))

    @staticmethod
    def to_numpy(data: BuildValue[CasadiDMArray], *, copy: bool = True) -> NumpyArray:
        """转换成宿主数值数组；copy=True 返回可写独立副本。"""
        return _CasADiRuntime.to_numpy(data, copy=copy)


class _CasADiSymbolicRuntime(Generic[SymbolArrayT]):
    """保持 SX 或 MX 种类的数组操作；不通过数值求值丢弃符号依赖。"""

    symbol_kind: Literal["SX", "MX"]

    @classmethod
    def array(
        cls, data: BuildValue[SymbolArrayT], shape: tuple[int, ...]
    ) -> SymbolArrayT:
        """保持本种类符号值；允许数值提升，按给定逻辑 shape 重排。"""
        ca = _CasADiRuntime._require_casadi()
        target = ca.SX if cls.symbol_kind == "SX" else ca.MX
        if isinstance(data, target):
            value = data
        elif isinstance(data, ca.DM):
            value = target(data)
        else:
            value = target(ca.DM(np.asarray(data, dtype=np.float64)))
        expected_size = int(np.prod(shape, dtype=np.int64))
        if int(value.numel()) != expected_size:
            raise ValueError(
                f"expected {expected_size} values for shape {shape}, "
                f"got {int(value.numel())}"
            )
        return cast(SymbolArrayT, _casadi_reshape(ca.vec(value.T), shape))

    @classmethod
    def zeros(cls, shape: tuple[int, ...]) -> SymbolArrayT:
        """创建本种类的符号零向量或矩阵，向量采用列向量 ABI。"""
        ca = _CasADiRuntime._require_casadi()
        target = ca.SX if cls.symbol_kind == "SX" else ca.MX
        if len(shape) == 1:
            return cast(SymbolArrayT, target.zeros(shape[0], 1))
        return cast(SymbolArrayT, target.zeros(shape[0], shape[1]))

    @classmethod
    def flatten(cls, x: SymbolArrayT) -> SymbolArrayT:
        """通过转置再 vec 实现行主序展平，保留原符号依赖。"""
        ca = _CasADiRuntime._require_casadi()
        symbolic = cast(CasadiSXArray | CasadiMXArray, x)
        return cast(SymbolArrayT, ca.vec(symbolic.T))

    @classmethod
    def reshape(cls, x: SymbolArrayT, shape: tuple[int, ...]) -> SymbolArrayT:
        """按行主序恢复逻辑 shape，与符号 flatten 互逆。"""
        return cast(SymbolArrayT, _casadi_reshape(x, shape))

    @classmethod
    def slice(cls, x: SymbolArrayT, start: int, stop: int) -> SymbolArrayT:
        """取得扁平符号向量的半开切片，不进行数值求值。"""
        symbolic = cast(CasadiSXArray | CasadiMXArray, x)
        return cast(SymbolArrayT, symbolic[start:stop])

    @classmethod
    def size(cls, x: SymbolArrayT) -> int:
        """返回符号矩阵的元素数；该维数在构图时已确定。"""
        symbolic = cast(CasadiSXArray | CasadiMXArray, x)
        return int(symbolic.numel())

    @classmethod
    def concatenate(cls, arrays: list[SymbolArrayT], axis: int = 0) -> SymbolArrayT:
        """沿指定轴拼接同种类符号数组，保持原表达式依赖。"""
        ca = _CasADiRuntime._require_casadi()
        if axis == 0:
            return cast(SymbolArrayT, ca.vertcat(*arrays))
        return cast(SymbolArrayT, ca.horzcat(*arrays))

    @classmethod
    def to_numpy(
        cls, data: BuildValue[SymbolArrayT], *, copy: bool = True
    ) -> NumpyArray:
        """在宿主边界转换可数值化对象；自由符号按 CasADiRuntime 规则拒绝。"""
        symbolic = cast(BuildValue[CasadiArray], data)
        return _CasADiRuntime.to_numpy(symbolic, copy=copy)


def _casadi_reshape(value: object, shape: tuple[int, ...]) -> object:
    """把行主序数据恢复为 CasADi 向量或矩阵，不使用默认列主序解释矩阵。"""
    ca = _CasADiRuntime._require_casadi()
    if len(shape) == 1:
        return ca.reshape(value, shape[0], 1)
    return ca.reshape(value, shape[1], shape[0]).T


class _CasADiSXRuntime(_CasADiSymbolicRuntime[CasadiSXArray]):
    """固定采用 SX 的符号数组操作，继承共同的行主序打包规则。"""

    symbol_kind: Literal["SX"] = "SX"


class _CasADiMXRuntime(_CasADiSymbolicRuntime[CasadiMXArray]):
    """固定采用 MX 的符号数组操作，继承共同的行主序打包规则。"""

    symbol_kind: Literal["MX"] = "MX"


class _JAXRuntime:
    """JAX 后端的扁平向量操作实现。

    JAX 数组不可变，所有返回值都可能是对设备存储的零拷贝视图；
    `to_numpy` 通过 `jax.device_get` 同步到宿主。若未安装 JAX，任何方法在
    首次使用时会抛出 `ImportError`。设备计算默认采用 JAX 的 float32；
    用户显式开启 x64 后采用 float64，FlyRuler 不自动修改精度配置。
    `to_numpy` 的 float64 宿主转换不会恢复 float32 计算已经损失的精度。
    """

    @staticmethod
    def _require_jax() -> ModuleType:
        """在首次使用 JAX 数组操作时加载 jax.numpy，缺失时报告可选安装要求。"""
        try:
            import jax.numpy as jnp
        except ImportError as exc:
            raise ImportError(
                "Backend 'jax' is not available. "
                "Install it with 'pip install fly-ruler[jax]'."
            ) from exc
        return jnp

    @staticmethod
    def array(data: BuildValue[JaxArray], shape: tuple[int, ...]) -> JaxArray:
        """把值构造为指定形状的 JAX 数组。

        Args:
            data: 待转换的标量、序列或数组。
            shape: 目标形状，元素按行主序填充。

        Returns:
            形状为 `shape` 的 JAX 数组。

        Raises:
            ValueError: 当 `data` 的元素总数与 `shape` 的元素总数不一致时抛出。
        """
        jnp = _JAXRuntime._require_jax()
        value = jnp.asarray(data, dtype=float)
        expected_size = int(np.prod(shape, dtype=np.int64))
        if int(value.size) != expected_size:
            raise ValueError(
                f"expected {expected_size} values for shape {shape}, "
                f"got {int(value.size)}"
            )
        return cast(JaxArray, jnp.reshape(value, shape))

    @staticmethod
    def zeros(shape: tuple[int, ...]) -> JaxArray:
        """构造指定形状的全零 JAX 数组。

        Args:
            shape: 目标形状。

        Returns:
            形状为 `shape` 的全零 JAX 数组。
        """
        jnp = _JAXRuntime._require_jax()

        return cast(JaxArray, jnp.zeros(shape))

    @staticmethod
    def flatten(x: JaxArray) -> JaxArray:
        """把 JAX 数组展平为行主序一维向量。

        Args:
            x: 待展平的 JAX 数组。

        Returns:
            元素顺序为行主序的一维 JAX 数组。
        """
        jnp = _JAXRuntime._require_jax()

        return cast(JaxArray, jnp.asarray(x).flatten())

    @staticmethod
    def reshape(x: JaxArray, shape: tuple[int, ...]) -> JaxArray:
        """按行主序把 JAX 数组重塑为指定形状。

        Args:
            x: 待重塑的 JAX 数组。
            shape: 目标形状，元素总数必须与 `x` 一致。

        Returns:
            形状为 `shape` 的 JAX 数组。
        """
        jnp = _JAXRuntime._require_jax()

        return cast(JaxArray, jnp.reshape(x, shape))

    @staticmethod
    def slice(x: JaxArray, start: int, stop: int) -> JaxArray:
        """取 JAX 数组在 `[start, stop)` 区间上的一维切片。

        Args:
            x: 待切片的 JAX 数组。
            start: 起始下标，包含该位置。
            stop: 结束下标，不包含该位置。

        Returns:
            切片得到的 JAX 数组。
        """
        return x[start:stop]

    @staticmethod
    def size(x: JaxArray) -> int:
        """返回 JAX 数组的元素总数。

        Args:
            x: 待统计的 JAX 数组。

        Returns:
            元素总数，以 Python `int` 返回。
        """
        return int(x.size)

    @staticmethod
    def concatenate(arrays: list[JaxArray], axis: int = 0) -> JaxArray:
        """沿指定轴拼接多个 JAX 数组。

        Args:
            arrays: 待拼接的数组列表，除拼接轴外形状必须一致。
            axis: 拼接轴，默认为 0。

        Returns:
            拼接后的 JAX 数组。
        """
        jnp = _JAXRuntime._require_jax()

        return cast(JaxArray, jnp.concatenate(arrays, axis=axis))

    @staticmethod
    def to_numpy(data: BuildValue[JaxArray], *, copy: bool = True) -> NumpyArray:
        """把 JAX 数组同步到宿主并转换为 NumPy 数组。

        Args:
            data: 待转换的 JAX 值或宿主值。
            copy: 是否强制复制，默认为 `True`；为 `False` 时返回值可能只读
                并共享 JAX 存储。

        Returns:
            类型为 `float64`、按 C 顺序存储的 NumPy 数组。
        """
        _JAXRuntime._require_jax()
        import jax

        # device_get 会同步到主机。它返回的 NumPy 视图仍可能别名到
        # 不可变的 JAX 存储，因此 copy=True 执行
        # 公开运行时 API 所承诺的所有权转移。
        host_value = jax.device_get(data)
        if copy:
            return np.array(host_value, dtype=np.float64, order="C", copy=True)
        return np.asarray(host_value, dtype=np.float64, order="C")
