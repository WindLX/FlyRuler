"""产物与部署工程共用的完整 JSON 描述投影。"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import asdict
from math import prod
from typing import TYPE_CHECKING, Annotated, ClassVar, Literal, Self

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    TypeAdapter,
    model_validator,
)

from fly_ruler_core._document import _Fields
from fly_ruler_core.model.analysis import ExpressionRoot
from fly_ruler_core.model.layout import StatePairInfo, VariableInfo
from fly_ruler_core.model.settings import ModelSettings
from fly_ruler_core.operators._requirements import _SavedCall, _SavedSpecification

from .generation import BlockRepresentation
from .optimization import OptimizationReport
from .project import ProjectBuild, ProjectDescription
from .target import EntryContract, NativeOptions, TargetDescription

if TYPE_CHECKING:
    from fly_ruler_core.model.program import ModelProgram

from .manifest import _ModelSection, _SavedSettings

__all__ = ["DeploymentDescription"]


class _Record(BaseModel):
    """封闭的只读 JSON 记录。"""

    model_config = ConfigDict(
        strict=True, frozen=True, extra="forbid", ser_json_inf_nan="strings"
    )


class _Space(_Record):
    kind: str
    total_size: int
    variables: tuple[VariableInfo, ...]


class _Analysis(_Record):
    roots: tuple[ExpressionRoot, ...]
    entries: _Fields[tuple[ExpressionRoot, ...]]


class _Capabilities(_Record):
    continuous: bool
    discrete: bool
    observe: bool
    constrain: bool
    flow: bool


class _Execution(_Record):
    version: Literal[1]
    program_key: str
    entries: _Fields[EntryContract]


class _PlanCall(_Record):
    path: str
    derivative_order: int
    specification: _SavedSpecification


class _Generation(_Record):
    operators: tuple[_PlanCall, ...]


class _ModelOnly(_Record):
    """纯模型的空目标和空运行环境在 JSON 中均为 {}。"""

    target: ClassVar[None] = None


class _PythonEnv(_Record):
    target: Literal["python"]
    backend: str
    backend_options: _Fields[str]


class _NativeEnv(_Record):
    target: Literal["native", "native_batch"]
    backend: str
    backend_options: _Fields[str]
    batch_size: int | None
    platform: str
    machine: str
    python_abi: str


class _ProjectEnv(_Record):
    target: Literal["cpp_project", "px4_module"]


type _Environment = _PythonEnv | _NativeEnv | _ProjectEnv | _ModelOnly


class _Runtime(_Record):
    operators: tuple[_SavedCall, ...]
    environment: _Environment


class _Requirements(_Record):
    generation: _Generation
    runtime: _Runtime


# 生成策略与工具链历史可扩展；不据此推断目标的实际能力。
type _History = (
    str | bool | int | float | None | tuple[_History, ...] | _Fields[_History]
)


def _read_initial_number(value: object) -> object:
    """仅识别部署 JSON 中三种非有限浮点标记；其余值仍按严格数值类型校验。"""
    if isinstance(value, str) and value in ("NaN", "Infinity", "-Infinity"):
        return float(value)
    return value


type _InitialNumber = Annotated[float, BeforeValidator(_read_initial_number)]
type _Array = _InitialNumber | tuple[_Array, ...]


class _Generated(_Record):
    optimization: OptimizationReport
    block_decisions: tuple[BlockRepresentation, ...]
    casadi_options: _Fields[_History]


class _ProgramTarget(_Generated):
    operators: tuple[_SavedCall, ...]
    target_program_version: Literal[5]
    casadi_version: str | None = None


class _Python(_ProgramTarget, _PythonEnv):
    """由 Python 后端交付的执行目标。"""


class _Native(_ProgramTarget, _NativeEnv):
    target_config: NativeOptions
    denormal_mode: Literal["inherit", "flush_to_zero"]
    pybind11_version: str
    toolchain: _Fields[_History]
    native_build: _Fields[_History]
    module_name: str


class _Project(_Generated, _ProjectEnv):
    project: ProjectBuild
    source_project_version: Literal[4]


type _Target = _Python | _Native | _Project | _ModelOnly


def _runtime_environment(target: _Target) -> _Environment:
    """从确定目标投影运行环境；工程不携带生成机 ABI。"""
    if isinstance(target, _Native):
        return _NativeEnv(
            target=target.target,
            backend=target.backend,
            backend_options=target.backend_options,
            batch_size=target.batch_size,
            machine=target.machine,
            platform=target.platform,
            python_abi=target.python_abi,
        )
    if isinstance(target, _Python):
        return _PythonEnv(
            target="python",
            backend=target.backend,
            backend_options=target.backend_options,
        )
    if isinstance(target, _Project):
        return _ProjectEnv(target=target.target)
    return target


class DeploymentDescription(_Record):
    """无需加载执行后端即可读取的模型布局、初值、调用要求与实际交付入口。"""

    model_program_version: Literal[5]
    """部署描述所引用的模型程序格式。"""
    name: str
    """模型名称。"""
    program_key: str
    """完整模型身份。"""
    plan_key: str
    """编译计划身份。"""
    settings: _SavedSettings
    """模型步长（秒）、积分方法与 SO3 积分方式。"""
    execution_order: tuple[str, ...]
    """计划中的执行顺序。"""
    spaces: _Fields[_Space]
    """各变量空间的维度、路径、单位及扁平向量切片。"""
    state_pairs: tuple[StatePairInfo, ...]
    """状态存储坐标与切空间的配对。"""
    analysis: _Analysis
    """模型的逻辑表达式根和入口依赖。"""
    defaults: _Fields[_Fields[_Array]]
    """按空间和完整路径保存的显式默认值，保留数组维度。"""
    initial_values: _Fields[tuple[_InitialNumber, ...]]
    """x、xd、p 的完整扁平初始向量。"""
    model_capabilities: _Capabilities
    """模型的数学能力，与已经生成的入口区分。"""
    requirements: _Requirements
    """重新生成所需的计划调用与当前交付物运行所需的提供者和环境。"""
    execution: _Execution | None
    """实际入口及其 ABI；纯模型没有执行契约。"""
    target: _Target
    """实际目标、工程构建事实或纯模型的空目标段。"""

    @model_validator(mode="after")
    def _check_layout(self) -> Self:
        """检查文件自身的设置、初值尺寸及执行身份，不读取计划或目标文件。"""
        ModelSettings(
            self.settings.dt, self.settings.integrator, self.settings.so3_integrator
        )
        if self.spaces.keys() != {"x", "xd", "xdot", "u", "p", "y", "effects"}:
            raise ValueError("spaces must describe all model vectors")
        for name, space in self.spaces.items():
            offset = 0
            for variable in space.variables:
                if variable.start != offset or variable.size != prod(variable.dim):
                    raise ValueError(
                        f"spaces.{name}: invalid slice for {variable.path}"
                    )
                offset += variable.size
            if space.kind != name or space.total_size != offset:
                raise ValueError(f"spaces.{name}: inconsistent size or kind")
        if self.initial_values.keys() != {"x", "xd", "p"}:
            raise ValueError("initial_values requires x, xd and p")
        for name, values in self.initial_values.items():
            if name not in self.spaces or len(values) != self.spaces[name].total_size:
                raise ValueError(f"initial_values.{name} does not match its space")
        if (self.execution is None) != isinstance(self.target, _ModelOnly):
            raise ValueError("execution must describe exactly the generated target")
        if self.execution is not None and (
            self.execution.program_key != self.program_key
            or self.execution.entries.keys()
            != {"continuous", "discrete", "constrain", "observe", "flow"}
        ):
            raise ValueError("execution does not match model identity or entries")
        runtime = self.requirements.runtime
        if runtime.environment != _runtime_environment(self.target):
            raise ValueError("requirements.runtime.environment does not match target")
        if runtime.operators and (
            not isinstance(self.target, _Python)
            or runtime.operators != self.target.operators
        ):
            raise ValueError("requirements.runtime.operators does not match target")
        return self

    def to_json(self) -> str:
        """导出与工程 flyruler_model.json 相同的 JSON 字段，包括显式的 null。

        Returns:
            可供 CLI、HTTP 或非 Python 消费者读取的 JSON 字符串。初值中的非有限数
            编码为 "NaN"、"Infinity" 或 "-Infinity"，有限数仍为 JSON 数字。
        """
        return self.model_dump_json(exclude_unset=True)


_TARGET: TypeAdapter[_Target] = TypeAdapter(_Target)
_PLAN_CALLS = TypeAdapter(tuple[_PlanCall, ...])
_DEFAULTS: TypeAdapter[_Fields[_Fields[_Array]]] = TypeAdapter(_Fields[_Fields[_Array]])


def _describe_program(
    program: ModelProgram,
    generated: TargetDescription | ProjectDescription | None,
    target_fields: Mapping[str, object],
    *,
    binds_operators: bool,
) -> DeploymentDescription:
    """投影模型和实际生成入口；历史生成字段只进入部署目标段。"""
    target = _TARGET.validate_json(
        json.dumps(
            {
                name: value
                for name, value in target_fields.items()
                if name != "execution"
            }
        )
    )
    execution = (
        None
        if generated is None
        else _Execution(
            version=1,
            program_key=program.program_key,
            entries=generated.entries,
        )
    )
    calls = _PLAN_CALLS.validate_json(
        program.plan._operator_calls_json(
            prune_unused=generated.optimization.enabled if generated else False
        ),
        strict=True,
    )
    model = _ModelSection.from_program(program)
    layout = program.layout
    defaults = {
        kind: {
            path: value.tolist()
            for path, value in program.initialization.defaults(kind).items()
        }
        for kind in ("x", "xd", "p")
    }
    return DeploymentDescription(
        model_program_version=5,
        name=model.name,
        plan_key=model.plan_key,
        program_key=model.program_key,
        settings=model.settings,
        execution_order=layout.execution_order,
        spaces={
            name: _Space(kind=name, total_size=space.total_size, variables=space.infos)
            for name, space in layout.spaces.items()
        },
        state_pairs=layout.state_pairs,
        analysis=_Analysis(
            roots=tuple(sorted(program.analysis.roots)),
            entries={
                name: tuple(sorted(roots))
                for name, roots in program.analysis.entries.items()
            },
        ),
        defaults=_DEFAULTS.validate_python(defaults),
        initial_values={
            kind: tuple(program.initialization.vector(kind).tolist())
            for kind in ("x", "xd", "p")
        },
        model_capabilities=_Capabilities(
            continuous=True,
            discrete=True,
            flow=True,
            constrain=True,
            observe=program.plan.has_output_slice,
        ),
        requirements=_Requirements(
            generation=_Generation(operators=calls),
            runtime=_Runtime(
                environment=_runtime_environment(target),
                operators=target.operators
                if isinstance(target, _Python) and binds_operators
                else (),
            ),
        ),
        execution=execution,
        target=target,
    )


def _effects_layout(program: ModelProgram) -> list[dict[str, object]]:
    """投影规范 effects 槽位身份及存储顺序。"""
    return [
        {
            "path": info.path,
            "start": info.start,
            "size": info.size,
            "dim": list(info.dim),
        }
        for info in program.layout.spaces["effects"].infos
    ]


def _validate_effects_layout(
    program: ModelProgram, metadata: Mapping[str, object]
) -> None:
    """核对当前格式必须保存的 effects 布局身份，包括空空间。"""
    actual = _effects_layout(program)
    stored = metadata.get("effects_layout")
    if stored is None:
        raise ValueError(
            "Target effects ABI has no layout identity; read the model with "
            "artifacts.read_program() and regenerate it with compiler.compile()"
        )
    if stored != actual:
        raise ValueError("Target effects ABI layout does not match the model program")


def _model_layout(program: ModelProgram) -> dict[str, object]:
    """序列化规范空间及变量切片；保存和恢复对照同一投影。"""
    return {
        kind: {
            "kind": space.kind,
            "total_size": space.total_size,
            "variables": [
                {
                    **{
                        key: value
                        for key, value in asdict(info).items()
                        if key != "dim"
                    },
                    "shape": info.dim,
                }
                for info in space.infos
            ],
        }
        for kind, space in program.layout.spaces.items()
    }
