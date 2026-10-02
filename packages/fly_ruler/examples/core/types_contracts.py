"""供 strict mypy 检查的公开后端、回调与返回类型契约。

本文件不构造内部编译计划。每个静态契约都由公开的 ``Backend``、
``BackendGenerator``、``RuntimeOps``、声明定义或编译器 API 表达。
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import assert_type

import fly_ruler_core as fr
import numpy as np
from fly_ruler_core._core import PyCompiledPlan
from fly_ruler_core.backend_spec import BackendGenerator, RuntimeOps
from fly_ruler_core.basic import SO3Integrator
from fly_ruler_core.codegen import BackendProgram, ResourceMap
from fly_ruler_core.runtime import (
    ContinuousResult,
    DefaultPFn,
    DiscreteFn,
    DiscreteResult,
    RuntimeFunctions,
    StepFn,
)
from fly_ruler_core.runtime.backend import BuildValue, NumpyArray, RuntimeInput
from fly_ruler_core.runtime.functions import CasadiFunctionSet
from fly_ruler_core.runtime.model import CompiledModel, ModelDescription
from numpy.typing import NDArray
from pydantic import BaseModel


def backend_protocol_contract(
    generator: BackendGenerator[NumpyArray],
    runtime: RuntimeOps[NumpyArray],
    plan: PyCompiledPlan,
    description: ModelDescription,
    resources: ResourceMap,
) -> BackendProgram[NumpyArray]:
    """BackendGenerator 方法和 BackendProgram 生成结构。"""
    integrator: SO3Integrator = "rkmk"
    program = generator.compile(plan, description, resources, so3_integrator=integrator)
    assert_type(integrator, SO3Integrator)
    restored = generator.restore(plan, description, program.source_code, resources)
    assert_type(program, BackendProgram[NumpyArray])
    assert_type(program.runtime_functions, RuntimeFunctions[NumpyArray])
    assert_type(program.casadi_functions, CasadiFunctionSet | None)
    assert_type(restored.source_code, str)
    assert_type(runtime.array([1.0, 2.0], (2,)), NumpyArray)
    assert_type(runtime.zeros((2,)), NumpyArray)
    assert_type(runtime.flatten(runtime.zeros((2, 1))), NumpyArray)
    assert_type(runtime.reshape(runtime.zeros((2,)), (1, 2)), NumpyArray)
    assert_type(runtime.slice(runtime.zeros((2,)), 0, 1), NumpyArray)
    assert_type(runtime.size(runtime.zeros((2,))), int)
    assert_type(
        runtime.concatenate([runtime.zeros((1,)), runtime.zeros((1,))]), NumpyArray
    )
    assert_type(runtime.to_numpy(runtime.zeros((1,))), NumpyArray)
    return restored


def backend_factory_contract() -> None:
    """公共 Backend 工厂保留生成器、运行操作和数组泛型。"""
    backend: fr.Backend[NumpyArray] = fr.backends.numpy
    generator = backend.create_codegen()
    assert_type(generator, BackendGenerator[NumpyArray])
    assert_type(backend.codegen_factory(), BackendGenerator[NumpyArray])
    assert_type(backend.runtime_factory(), type[RuntimeOps[NumpyArray]])
    assert_type(backend.runtime, RuntimeOps[NumpyArray])
    assert_type(backend.zeros((3,)), NumpyArray)
    assert_type(backend.to_numpy(np.zeros(3)), NumpyArray)


def artifact_file_role_contract() -> None:
    """ArtifactFile 的可请求角色保持精确枚举类型。"""
    roles: tuple[fr.ArtifactFile, ...] = (
        fr.ArtifactFile.CONTINUOUS_FUNCTION,
        fr.ArtifactFile.DISCRETE_FUNCTION,
        fr.ArtifactFile.CONSTRAIN_FUNCTION,
        fr.ArtifactFile.GENERATED_C_SOURCE,
        fr.ArtifactFile.GENERATED_C_HEADER,
        fr.ArtifactFile.README,
        fr.ArtifactFile.CONFIGURE_LOG,
        fr.ArtifactFile.BUILD_LOG,
    )
    assert_type(roles, tuple[fr.ArtifactFile, ...])


def runtime_callback_contract(model: CompiledModel[NumpyArray]) -> None:
    """真实编译模型所持有的回调 Protocol 与返回结构。"""
    functions = model.functions
    assert_type(functions, RuntimeFunctions[NumpyArray])
    assert_type(functions.continuous_fn, StepFn[NumpyArray])
    assert_type(functions.discrete_fn, DiscreteFn[NumpyArray] | None)
    assert_type(functions.default_p_fn, DefaultPFn[NumpyArray] | None)
    result = functions.continuous_fn(
        0.0,
        model.x.build(),
        model.xd.build(),
        model.u.build(),
        model.p.build(),
    )
    assert_type(result, ContinuousResult[NumpyArray])
    assert_type(result.xdot, NumpyArray)
    assert_type(result.xd_next, NumpyArray)
    assert_type(result.y, NumpyArray)
    assert_type(result.effects, NumpyArray)
    discrete_fn = functions.discrete_fn
    if discrete_fn is not None:
        discrete_result = discrete_fn(
            0.0,
            model.x.build(),
            model.xd.build(),
            model.u.build(),
            model.p.build(),
        )
        assert_type(discrete_fn, DiscreteFn[NumpyArray])
        assert_type(discrete_result, DiscreteResult[NumpyArray])
        assert_type(discrete_result.x_next, NumpyArray)
        assert_type(discrete_result.xd_next, NumpyArray)
        assert_type(discrete_result.y, NumpyArray)
        assert_type(discrete_result.effects, NumpyArray)
    default_p_fn = functions.default_p_fn
    if default_p_fn is not None:
        assert_type(default_p_fn, DefaultPFn[NumpyArray])
        assert_type(default_p_fn(), NumpyArray)


class PlantConfig(BaseModel):
    gain: float


@fr.block(config=PlantConfig)
def ConfiguredBlock(config: PlantConfig, offset: float = 0.0) -> None:
    del config, offset


@fr.system(config=PlantConfig)
def ConfiguredChild(config: PlantConfig, *, label: str) -> None:
    del config, label


@fr.system
def RootSystem(scale: float, *, label: str) -> None:
    ConfiguredBlock("block", PlantConfig(gain=scale), offset=1.0)
    ConfiguredChild("child", PlantConfig(gain=scale), label=label)


def declaration_param_spec_contract() -> None:
    """Pydantic 首参关联以及根/嵌套 ParamSpec 返回类型。"""
    assert_type(ConfiguredBlock.Config, type[PlantConfig])
    assert_type(ConfiguredChild.Config, type[PlantConfig])
    assert_type(
        ConfiguredBlock("configured", PlantConfig(gain=2.0), offset=1.0),
        fr.BlockHandle,
    )
    assert_type(
        ConfiguredChild("nested", PlantConfig(gain=2.0), label="child"),
        fr.SubsystemHandle,
    )
    assert_type(
        ConfiguredChild.build("root", PlantConfig(gain=2.0), label="root"),
        fr.PyIrBuilder,
    )
    assert_type(RootSystem.build("root", 2.0, label="aircraft"), fr.PyIrBuilder)


def compiler_return_contract(
    source: fr.PyIrBuilder,
    artifact: str,
    custom_backend: fr.Backend[NDArray[np.float64]],
) -> None:
    """不同 compile/load/convert target 的精确返回类型。"""
    compiler = fr.Compiler()
    custom_target = fr.targets.PythonTarget(custom_backend)
    assert_type(
        compiler.compile(source, target=custom_target),
        CompiledModel[NDArray[np.float64]],
    )
    assert_type(
        compiler.compile(source, target=fr.targets.numpy), CompiledModel[NumpyArray]
    )
    assert_type(
        compiler.compile(source, target=fr.targets.jax), CompiledModel[fr.JaxArray]
    )
    assert_type(compiler.compile(source, target=fr.targets.casadi), fr.CasadiModel)
    assert_type(
        compiler.compile(source, target=fr.targets.NativeTarget()), fr.NativeModel
    )
    assert_type(
        compiler.compile(source, target=fr.targets.NativeBatchTarget(batch_size=2)),
        fr.BatchModel,
    )
    assert_type(
        compiler.load(artifact, target=custom_target),
        CompiledModel[NDArray[np.float64]],
    )
    assert_type(
        compiler.load(artifact, target=fr.targets.numpy), CompiledModel[NumpyArray]
    )
    assert_type(compiler.load(artifact, target=fr.targets.casadi), fr.CasadiModel)
    assert_type(
        compiler.convert(
            compiler.load(Path(artifact), target=fr.targets.casadi),
            target=fr.targets.NativeTarget(),
        ),
        fr.NativeModel,
    )
    assert_type(
        compiler.convert(
            compiler.load(Path(artifact), target=fr.targets.casadi),
            target=fr.targets.NativeBatchTarget(batch_size=2),
        ),
        fr.BatchModel,
    )


def resource_alias_contract(
    resources: Mapping[str, Mapping[str, object]],
) -> ResourceMap:
    """ResourceMap 是公共字符串映射别名，外层与载荷层级均保留。"""
    assert_type(resources, ResourceMap)
    return resources


def public_value_alias_contract(
    build_value: BuildValue[NumpyArray], runtime_input: RuntimeInput[NumpyArray]
) -> None:
    """宿主构造值与运行输入别名保持不同的公开边界。"""
    assert_type(build_value, BuildValue[NumpyArray])
    assert_type(runtime_input, RuntimeInput[NumpyArray])
