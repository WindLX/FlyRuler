"""准备模型程序并生成确定目标的文件闭包。"""

from __future__ import annotations

import warnings
from pathlib import Path
from typing import TYPE_CHECKING, Literal, overload

from fly_ruler_core.codegen.options import CompileOptions
from fly_ruler_core.operation import OperationContext, _CompilationReporter

from ._prepare import prepare

if TYPE_CHECKING:
    from fly_ruler_core.artifacts.target import TargetProgram
    from fly_ruler_core.model.program import ModelProgram
    from fly_ruler_core.runtime.backend import JaxArray, NumpyArray
    from fly_ruler_core.runtime.batch import BatchModel
    from fly_ruler_core.runtime.instance import (
        CasadiModel,
        NativeModel,
        RuntimeInstance,
    )
    from fly_ruler_core.targets import (
        NativeBatchTarget,
        NativeTarget,
        PythonTarget,
        _BuiltinTarget,
    )

    from ._cmake import _NativeConfiguration

__all__ = ["prepare", "compile"]


@overload
def compile(
    program: ModelProgram,
    *,
    target: _BuiltinTarget[Literal["numpy"]],
    options: CompileOptions | None = None,
    context: OperationContext | None = None,
) -> TargetProgram[RuntimeInstance[NumpyArray]]: ...
@overload
def compile(
    program: ModelProgram,
    *,
    target: _BuiltinTarget[Literal["jax"]],
    options: CompileOptions | None = None,
    context: OperationContext | None = None,
) -> TargetProgram[RuntimeInstance[JaxArray]]: ...
@overload
def compile(
    program: ModelProgram,
    *,
    target: _BuiltinTarget[Literal["casadi"]] | None = None,
    options: CompileOptions | None = None,
    context: OperationContext | None = None,
) -> TargetProgram[CasadiModel]: ...
@overload
def compile[ArrayT](
    program: ModelProgram,
    *,
    target: PythonTarget[ArrayT],
    options: CompileOptions | None = None,
    context: OperationContext | None = None,
) -> TargetProgram[RuntimeInstance[ArrayT]]: ...
@overload
def compile(
    program: ModelProgram,
    *,
    target: NativeTarget,
    options: CompileOptions | None = None,
    context: OperationContext | None = None,
) -> TargetProgram[NativeModel]: ...
@overload
def compile(
    program: ModelProgram,
    *,
    target: NativeBatchTarget,
    options: CompileOptions | None = None,
    context: OperationContext | None = None,
) -> TargetProgram[BatchModel[NumpyArray]]: ...
def compile(
    program: ModelProgram,
    *,
    target: object = None,
    options: CompileOptions | None = None,
    context: OperationContext | None = None,
) -> TargetProgram[object]:
    """生成目标文件闭包，运行函数通过runtime.bind显式绑定。

    Args:
        program: prepare或artifacts.read_program产生的模型程序。
        target: 内置或显式目标；省略使用CasADi。
        options: 代码生成选择，不覆盖模型设置。
        context: 存储、缓存与报告策略。

    Returns:
        携带目标运行类型的TargetProgram；不包含已加载的运行函数。

    Raises:
        TypeError: 程序、选项或目标类型不受支持。
        ValueError: 计划不满足目标能力/操作符要求，或CMake参数非法、覆盖库自有配置。
        FileNotFoundError: 只读缓存没有所需生成阶段，或显式CMake脚本不存在。
        RuntimeError: 找不到CMake或构建没有交付有效模块。
        subprocess.CalledProcessError: 工具链探测、CMake配置或构建失败。
    """
    from fly_ruler_core import targets
    from fly_ruler_core.artifacts.target import TargetProgram
    from fly_ruler_core.artifacts.types import ArtifactDraft
    from fly_ruler_core.model.program import ModelProgram

    from ._generation import _emit_target, _publish_target

    if not isinstance(program, ModelProgram):
        raise TypeError(
            "compile requires a ModelProgram; call prepare or read_program first"
        )
    options = options or CompileOptions()
    context = context or OperationContext()
    if not isinstance(options, CompileOptions):
        raise TypeError("options must be CompileOptions")
    selected = targets.casadi if target is None else target

    def emit(
        stage: Path,
        identity: str,
        reporter: _CompilationReporter,
        configuration: _NativeConfiguration | None,
    ) -> ArtifactDraft:
        """使用本次已固定的生成输入发射草稿，并附加与裁切选择一致的优化诊断。"""
        from fly_ruler_core.model.description import _optimization_report

        draft = _emit_target(
            program,
            selected,
            options,
            context,
            stage,
            identity,
            reporter,
            configuration,
        )
        if options.prune_unused:
            pruning = _optimization_report(program.plan, enabled=True)
            removed = sum(entry.total - entry.retained for entry in pruning.entries)
            if removed:
                warnings.warn(
                    f"FlyRuler pruned {len(pruning.removed_branches)} unused branches "
                    f"and {removed} entry expression roots.",
                    RuntimeWarning,
                    stacklevel=2,
                )
        return draft

    artifact, report = _publish_target(program, selected, options, emit, context)
    from fly_ruler_core.artifacts.codec import _target_description

    return TargetProgram(
        program,
        artifact,
        _target_description(artifact.metadata, key=artifact.key, program=program),
        report,
    )
