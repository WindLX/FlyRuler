"""定义与运行工厂分离的确定目标事实。"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import asdict, dataclass, field, replace
from enum import StrEnum
from pathlib import Path
from types import MappingProxyType
from typing import TYPE_CHECKING, Generic, Literal

from typing_extensions import TypeVar

from fly_ruler_core.model.program import ModelProgram
from fly_ruler_core.operators._requirements import OperatorRequirement

from .generation import BlockRepresentation
from .optimization import OptimizationReport
from .types import Artifact

if TYPE_CHECKING:
    from fly_ruler_core.operation import CompilationReport

__all__ = [
    "TargetKind",
    "NativeOptions",
    "NativeAbi",
    "TargetDescription",
    "TargetProgram",
    "EntryContract",
    "ArgumentContract",
]


class TargetKind(StrEnum):
    """模型产物使用的运行目标类别。"""

    PYTHON = "python"
    """由 Python 后端运行。"""
    NATIVE = "native"
    """由标量 native 扩展运行。"""
    NATIVE_BATCH = "native_batch"
    """由固定批量大小的 native 扩展运行。"""


@dataclass(frozen=True)
class ArgumentContract:
    """规范调用边界上的一个参数或结果；变量布局由 space 引用，不另存变量清单。"""

    name: str
    """调用参数名或结果字段名。"""
    space: str | None
    """ModelLayout.spaces 中的键；时间参数为 None。"""
    shape: tuple[int, ...]
    """规范数组形状；时间标量为 ()，批量变量为 (B, N)。"""
    shared_shape: tuple[int, ...] | None = None
    """允许的共享输入形状；无共享广播时为 None。"""
    dtype: str = "float64"
    """数值类型；JAX 使用运行环境配置的浮点精度。"""
    unit: str | None = None
    """时间为 s，混合物理量向量的单位由变量布局给出。"""


@dataclass(frozen=True)
class EntryContract:
    """一个已生成入口的规范调用事实，不包含可调用对象。"""

    available: bool
    """生成器是否实际交付此入口。"""
    arguments: tuple[ArgumentContract, ...]
    """按调用顺序排列的输入。"""
    results: tuple[ArgumentContract, ...]
    """按返回顺序排列的输出。"""
    time_semantics: str
    """时间、固定步长、输出采样时刻和离散状态更新规则。"""
    symbol: str
    """运行适配层暴露的入口名称；源码工程为 C++ 方法名。"""
    duration_constraint: Literal["nonnegative", "none"] = "none"
    """flow 数值持续时长必须有限且非负；符号/JIT 以此为定义域。"""


@dataclass(frozen=True)
class NativeOptions:
    """已生成 native 目标的构建与运行配置；不含工具链探测历史。"""

    batch_size: int | None
    """固定批量大小；标量目标为 None。"""
    num_threads: int | None
    """批量入口的 OpenMP 线程数；None 表示使用默认设置。"""
    build_type: Literal["Debug", "Release", "RelWithDebInfo", "MinSizeRel"]
    """实际采用的 CMake 构建类型。"""
    resource_mode: Literal["external_npz", "embedded"]
    """固定资源的交付方式。"""
    denormal_mode: Literal["inherit", "flush_to_zero"]
    """数值入口的线程浮点策略。"""

    def __post_init__(self) -> None:
        """只有固定批量目标可以指定正线程数。"""
        if self.num_threads is not None and (
            self.batch_size is None or self.num_threads < 1
        ):
            raise ValueError("Invalid native num_threads")


@dataclass(frozen=True)
class NativeAbi:
    """运行该 native 扩展需要匹配的宿主身份。"""

    platform: str
    """操作系统。"""
    machine: str
    """机器架构。"""
    python_abi: str
    """Python 扩展 ABI 标识。"""


@dataclass(frozen=True)
class TargetDescription:
    """记录编译模型的目标、后端和可选缓存身份。"""

    kind: TargetKind
    """运行目标类别。"""
    backend: str
    """生成函数所用的数组 backend 名称。"""
    key: str
    """确定目标 artifact 的语义内容键。"""
    optimization: OptimizationReport
    """生成时固定的逐入口裁切事实。"""
    batch_size: int | None = None
    """批量目标的固定大小；非批量目标为 `None`。"""

    backend_options: Mapping[str, str] = field(default_factory=dict)
    """已确定的后端数值选项。"""
    native_options: NativeOptions | None = None
    """native 的构建类型、资源模式、线程等目标设置。"""
    abi: NativeAbi | None = None
    """保存的运行平台、机器架构与 Python ABI 要求。"""
    entries: Mapping[str, EntryContract] = field(default_factory=dict)
    """五类实际入口的不可变执行契约。"""
    block_decisions: tuple[BlockRepresentation, ...] = ()
    """实际生成的 Block 决策，包括被裁切项；不包含操作耗时。"""

    operator_requirements: tuple[OperatorRequirement, ...] = ()
    """目标的有序活算子契约；恢复时无需注册提供者。"""

    @property
    def observe_available(self) -> bool:
        """从实际入口契约读取观测能力，不另存一份能力真相。"""
        return self.entries["observe"].available

    @property
    def prune_unused(self) -> bool:
        """返回生成时的全局裁切选择。"""
        return self.optimization.enabled

    @property
    def block_modes(self) -> Mapping[str, Literal["mx", "sx"]]:
        """从完整决策投影实际参与执行的 Block 表示。"""
        return MappingProxyType(
            {item.path: item.mode for item in self.block_decisions if not item.pruned}
        )

    def __post_init__(self) -> None:
        """固定入口和后端选项，核对目标种类、批量设置与宿主 ABI。"""
        object.__setattr__(
            self, "backend_options", MappingProxyType(dict(self.backend_options))
        )
        object.__setattr__(self, "entries", MappingProxyType(dict(self.entries)))
        if self.kind is TargetKind.NATIVE_BATCH:
            if self.batch_size is None or self.batch_size < 1:
                raise ValueError("native batch provenance requires batch_size >= 1")
        elif self.batch_size is not None:
            raise ValueError("batch_size is only valid for batch provenance")

        if self.kind is TargetKind.PYTHON:
            if self.native_options is not None or self.abi is not None:
                raise ValueError("Python targets cannot declare native options or ABI")
        elif (
            self.native_options is None
            or self.abi is None
            or self.native_options.batch_size != self.batch_size
        ):
            raise ValueError("Native target requires matching native options and ABI")


# None 表示从路径恢复、执行类型尚未静态确定；具体生成入口保留精确类型参数。
_RuntimeT = TypeVar("_RuntimeT", covariant=True, default=None)


@dataclass(frozen=True)
class TargetProgram(Generic[_RuntimeT]):
    """将模型程序与确定目标的生成文件闭包关联。"""

    program: ModelProgram
    """生成此目标的后端无关模型程序。"""
    artifact: Artifact
    """包含生成文件完整闭包的不可变产物视图。"""
    description: TargetDescription
    """生成或恢复阶段提供的目标事实。"""
    compilation_report: CompilationReport | None = None
    """生成过程报告；从路径恢复时可为空。"""

    @property
    def path(self) -> Path:
        """返回闭合目标产物目录。"""
        return self.artifact.path


_TARGET_PROGRAM_VERSION = 5
_EXECUTION_CONTRACT_VERSION = 1


def _entry_contracts(
    program: ModelProgram,
    *,
    backend: str,
    batch_size: int | None = None,
    observe_available: bool,
    source_project: bool = False,
) -> dict[str, EntryContract]:
    """为内置生成器固定规范函数 ABI，向量引用模型空间，时间以秒计。

    标量数组后端使用 (N,)，CasADi 使用 (N, 1)。固定批量运行视图使用
    (B, N)，u/p 可共享；底层 native 扩展缓冲由运行适配器规范化。
    """
    dtype = "jax_float" if backend == "jax" else "float64"
    arguments: list[ArgumentContract] = [
        ArgumentContract(
            "t0",
            None,
            () if batch_size is None else (batch_size, 1),
            () if batch_size is not None else None,
            dtype,
            "s",
        )
    ]
    for name, space in (("x0", "x"), ("xd0", "xd"), ("u", "u"), ("p", "p")):
        size = program.layout.spaces[space].total_size
        shape = (
            (batch_size, size)
            if batch_size is not None
            else (size, 1)
            if backend == "casadi"
            else (size,)
        )
        arguments.append(
            ArgumentContract(
                name,
                space,
                shape,
                (size,) if batch_size is not None and space in ("u", "p") else None,
                dtype,
            )
        )
    entries: dict[str, EntryContract] = {}
    for name, outputs in (
        (
            "continuous",
            (("xdot", "xdot"), ("xd_next", "xd"), ("y", "y"), ("effects", "effects")),
        ),
        (
            "discrete",
            (("x_next", "x"), ("xd_next", "xd"), ("y", "y"), ("effects", "effects")),
        ),
        ("constrain", (("x", "x"),)),
        ("observe", (("y", "y"),)),
        ("flow", (("x", "x"),)),
    ):
        results = []
        for result, space in outputs:
            size = program.layout.spaces[space].total_size
            shape = (
                (batch_size, size)
                if batch_size is not None
                else (size, 1)
                if backend == "casadi"
                else (size,)
            )
            results.append(ArgumentContract(result, space, shape, dtype=dtype))
        inputs = tuple(arguments)
        if name == "flow":
            inputs += (
                ArgumentContract(
                    "duration_s",
                    None,
                    () if batch_size is None else (batch_size, 1),
                    None,
                    dtype,
                    "s",
                ),
            )
        semantics = {
            "continuous": (
                "evaluate at t0; return xdot and one discrete-state update; "
                "y/effects at t0"
            ),
            "discrete": (
                "advance by model.dt; sample updates at each rule start/end phase; "
                "y/effects at t0 + model.dt using x_next and pre-commit xd0"
            ),
            "constrain": "project x0 at t0 without advancing time",
            "observe": "evaluate y at t0 without advancing state",
            "flow": (
                "integrate x0 over [t0, t0 + duration_s]; hold xd0/u/p; "
                "no discrete-state update; finite duration_s >= 0; "
                "zero duration is identity"
            ),
        }
        available = True
        if name == "observe":
            available = observe_available
        entries[name] = EntryContract(
            available,
            inputs,
            tuple(results),
            semantics[name],
            name + "_fn",
            "nonnegative" if name == "flow" else "none",
        )
    if source_project:
        entries = {name: replace(entry, symbol=name) for name, entry in entries.items()}
    return entries


def _target_metadata(
    description: TargetDescription, *, program_key: str
) -> dict[str, object]:
    """将已校验的目标契约投影到保存格式，不混入生成请求或宿主探测。"""
    data: dict[str, object] = {
        "target_program_version": _TARGET_PROGRAM_VERSION,
        "target": description.kind.value,
        "backend": description.backend,
        "backend_options": dict(description.backend_options),
        "execution": _execution_metadata(description.entries, program_key),
        "optimization": asdict(description.optimization),
        "operators": [call._metadata() for call in description.operator_requirements],
        "block_decisions": [asdict(block) for block in description.block_decisions],
    }
    if description.native_options is not None and description.abi is not None:
        data.update(
            target_config=asdict(description.native_options),
            batch_size=description.batch_size,
            denormal_mode=description.native_options.denormal_mode,
            **asdict(description.abi),
        )
    return data


def _execution_metadata(
    entries: Mapping[str, EntryContract], program_key: str
) -> dict[str, object]:
    """投影实际交付的入口与模型身份，不重建生成决策。"""
    return {
        "version": _EXECUTION_CONTRACT_VERSION,
        "program_key": program_key,
        "entries": {name: asdict(entry) for name, entry in entries.items()},
    }
