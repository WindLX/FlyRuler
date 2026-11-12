"""准备模型程序并生成确定目标的文件闭包。"""

from __future__ import annotations

import warnings
from pathlib import Path
from typing import TYPE_CHECKING, Literal, overload

from fly_ruler_core.compiler.options import CompileOptions
from fly_ruler_core.model.settings import ModelSettings
from fly_ruler_core.operation import OperationContext, _CompilationReporter

if TYPE_CHECKING:
    from fly_ruler_core.model.declaration import ModelDeclaration
    from fly_ruler_core.model.program import ModelProgram, TargetProgram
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


def prepare(
    definition: ModelDeclaration,
    *,
    settings: ModelSettings | None = None,
    context: OperationContext | None = None,
) -> ModelProgram:
    """将已封口声明准备为后端无关模型程序。

    Args:
        definition: SystemDefinition.build返回的独立ModelDeclaration。
        settings: 模型数值语义，省略使用ModelSettings默认值。
        context: 本次准备的存储与缓存策略，省略使用临时工作目录。

    Returns:
        包含现有Rust计划、拓扑、资源引用与数值设置的ModelProgram。

    Raises:
        TypeError: 输入不是ModelDeclaration或模型设置类型不受支持。
        ValueError: 模型存在编译诊断错误。
        FileNotFoundError: 只读缓存缺少所需计划。
    """
    from fly_ruler_core.artifacts.publication import prepare_model
    from fly_ruler_core.compiler.preparation import compile_plan
    from fly_ruler_core.model.declaration import ModelDeclaration

    if not isinstance(definition, ModelDeclaration):
        raise TypeError("prepare requires a ModelDeclaration returned by System.build")
    settings = settings or ModelSettings()
    context = context or OperationContext()
    if not isinstance(settings, ModelSettings):
        raise TypeError("settings must be ModelSettings")
    return prepare_model(definition, settings, compile_plan, context)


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
        ValueError: 计划不满足目标能力或操作符要求。
        FileNotFoundError: 只读缓存没有所需生成阶段。
    """
    from fly_ruler_core import targets
    from fly_ruler_core.artifacts.publication import publish_target
    from fly_ruler_core.artifacts.types import ArtifactDraft
    from fly_ruler_core.model.program import ModelProgram, TargetProgram

    from .generation import emit_target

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
        stage: Path, identity: str, reporter: _CompilationReporter
    ) -> ArtifactDraft:
        from fly_ruler_core.model.description import _optimization_report

        draft = emit_target(
            program, selected, options, context, stage, identity, reporter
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

    artifact, report = publish_target(program, selected, options, emit, context)
    from fly_ruler_core.artifacts.codec import target_description

    return TargetProgram(
        program,
        artifact,
        target_description(artifact.metadata, key=artifact.key),
        options,
        report,
    )


__all__ = ["prepare", "compile"]
