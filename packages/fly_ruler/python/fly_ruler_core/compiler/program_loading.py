"""缓存与 bundle 共用的后端程序恢复；不重新构造已保存的数学图。"""

from __future__ import annotations

from dataclasses import dataclass
from typing import cast

import numpy as np

from .._core import PyCompiledPlan
from ..artifacts.io import ModelArchive
from ..backend_spec import Backend
from ..backends import casadi as casadi_backend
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
    archive: ModelArchive, backend: Backend[ArrayT]
) -> RestoredProgram[ArrayT]:
    """后端只消费已准备的归档；不重复读取 plan/源码、注册资产或执行 CasADi 源码。"""
    plan = archive.inspection.raw_plan
    description = ModelDescription.from_plan(plan, name=archive.name)
    if backend is casadi_backend:
        from ..codegen.casadi.persistence import restore_casadi_function_set

        requirements = archive.inspection._operator_requirements
        _validate_requirements(requirements)
        defaults = parameter_defaults(plan, description)

        def default_p() -> CasadiDMArray:
            return casadi_backend.runtime_factory().array(
                defaults, (description.spaces["p"].total_size,)
            )

        functions = restore_casadi_function_set(archive.artifact.files, default_p)
        program = BackendProgram(
            source_code=archive.inspection.sources.get("casadi", ""),
            runtime_functions=cast(RuntimeFunctions[ArrayT], functions.numeric),
            casadi_functions=functions,
            _operator_requirements=requirements,
            _casadi_block_plan=archive.inspection._casadi_block_plan,
        )
    else:
        program = backend.create_codegen().restore(
            plan,
            description,
            archive.inspection.sources[backend.name],
            dt=archive.settings.dt,
            prune_unused=archive.settings.prune_unused,
        )
    return RestoredProgram(plan, description, program)
