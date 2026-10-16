"""缓存与 bundle 共用的后端程序恢复；不重新构造已保存的数学图。"""

from __future__ import annotations

from dataclasses import dataclass
from typing import cast

import numpy as np

from .._core import PyCompiledPlan
from ..artifacts import Artifact, ArtifactFile
from ..backend_spec import Backend
from ..backends import casadi as casadi_backend
from ..codegen.casadi.blocks import restore_block_decisions
from ..codegen.program import BackendProgram
from ..ops import _validate_requirements
from ..payloads import PAYLOADS
from ..runtime.backend import CasadiDMArray, NumpyArray
from ..runtime.functions import RuntimeFunctions
from ..runtime.model import ModelDescription


@dataclass(frozen=True)
class RestoredProgram[ArrayT]:
    """由同一个产物身份恢复的计划、布局和执行程序。"""

    plan: PyCompiledPlan
    description: ModelDescription
    program: BackendProgram[ArrayT]


def parameter_defaults(
    plan: PyCompiledPlan, description: ModelDescription
) -> NumpyArray:
    """从原 plan/payload 直接打包默认参数，不执行后端源码。"""
    values = np.zeros(description.spaces["p"].total_size, dtype=np.float64)
    defaults = plan.param_defaults
    for info in description.spaces["p"].infos:
        if info.path in defaults:
            value = np.asarray(PAYLOADS.resolve(defaults[info.path]), dtype=np.float64)
            values[info.slice] = value.reshape(info.size)
    return values


def restore_program[ArrayT](
    artifact: Artifact,
    backend: Backend[ArrayT],
    *,
    name: str,
    dt: float,
    prune_unused: bool,
    plan: PyCompiledPlan | None = None,
) -> RestoredProgram[ArrayT]:
    """恢复唯一的后端产物；源码和函数图是两种实际表示。

    CasADi 直接恢复标准函数图及默认参数；其他后端从既有生成源码恢复。
    文件校验、缓存锁和目标选择仍由原调用方负责。传入 plan 的调用方须已通过
    read_model 恢复计划并注册资产；省略时在此一并读取，不重复解压同一资产。
    """
    if plan is None:
        plan = PyCompiledPlan.from_artifact_bytes(
            artifact.file(ArtifactFile.COMPILED_PLAN).read_bytes()
        )
        if ArtifactFile.ASSETS in artifact.files:
            PAYLOADS.load(artifact.file(ArtifactFile.ASSETS))
    description = ModelDescription.from_plan(plan, name=name)
    if backend is casadi_backend:
        from ..codegen.casadi.persistence import restore_casadi_function_set

        source_path = artifact.files.get(ArtifactFile.BACKEND_SOURCE)
        source = (
            source_path.read_text(encoding="utf-8") if source_path is not None else ""
        )
        requirements = tuple(
            cast(list[dict[str, object]], artifact.metadata.get("operators", []))
        )
        _validate_requirements(requirements)
        defaults = parameter_defaults(plan, description)

        def default_p() -> CasadiDMArray:
            return casadi_backend.runtime_factory().array(
                defaults, (description.spaces["p"].total_size,)
            )

        functions = restore_casadi_function_set(artifact.files, default_p)
        program = BackendProgram(
            source_code=source,
            runtime_functions=cast(RuntimeFunctions[ArrayT], functions.numeric),
            casadi_functions=functions,
            _operator_requirements=requirements,
            _casadi_block_plan=restore_block_decisions(
                artifact.metadata.get("casadi_blocks", [])
            ),
        )
    else:
        source = artifact.file(ArtifactFile.BACKEND_SOURCE).read_text(encoding="utf-8")
        program = backend.create_codegen().restore(
            plan, description, source, dt=dt, prune_unused=prune_unused
        )
    return RestoredProgram(plan, description, program)
