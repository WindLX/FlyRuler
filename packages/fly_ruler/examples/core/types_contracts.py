"""供 strict mypy 检查的公开后端、回调与返回类型契约。

本文件不构造内部编译计划。每个静态契约都由公开的 ``Backend``、
``BackendGenerator``、``RuntimeOps``、声明定义或编译器 API 表达。

运行：``python types_contracts.py``；它只做声明与类型断言，直接执行即成功退出。
真正的检查入口是 ``mypy``（``assert_type`` 会被运行时求值，但其类型含义由 mypy 判定），
因此本文件没有 ``main``，也不会打印业务结果。
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

# assert_type 在运行时是恒等函数，在 mypy 下才承担类型断言的作用。
from typing import assert_type

import fly_ruler_core as fr
import numpy as np
from fly_ruler_core._core import PyCompiledPlan
from fly_ruler_core.backend_spec import BackendGenerator, RuntimeOps
from fly_ruler_core.basic import SO3Integrator
from fly_ruler_core.codegen import BackendProgram, ResourceMap

# 这些回调协议定义运行时函数的精确签名，下面逐项断言。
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
    # so3_integrator 只接受 SO3Integrator 字面量，断言固定这个收窄结果。
    integrator: SO3Integrator = "rkmk"
    program = generator.compile(plan, description, resources, so3_integrator=integrator)
    assert_type(integrator, SO3Integrator)
    # restore 从源码文本重建程序，返回结构应与 compile 一致。
    restored = generator.restore(plan, description, program.source_code, resources)
    assert_type(program, BackendProgram[NumpyArray])
    assert_type(program.runtime_functions, RuntimeFunctions[NumpyArray])
    assert_type(program.casadi_functions, CasadiFunctionSet | None)
    assert_type(restored.source_code, str)
    # 下面断言 RuntimeOps 每个方法的返回类型，包括标量参数与形状参数两种入口。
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
    # fr.backends.numpy 是公开单例，泛型参数决定其数组类型。
    backend: fr.Backend[NumpyArray] = fr.backends.numpy
    generator = backend.create_codegen()
    assert_type(generator, BackendGenerator[NumpyArray])
    assert_type(backend.codegen_factory(), BackendGenerator[NumpyArray])
    # runtime_factory 返回类对象，runtime 返回实例，两者类型形态不同。
    assert_type(backend.runtime_factory(), type[RuntimeOps[NumpyArray]])
    assert_type(backend.runtime, RuntimeOps[NumpyArray])
    assert_type(backend.zeros((3,)), NumpyArray)
    assert_type(backend.to_numpy(np.zeros(3)), NumpyArray)


def artifact_file_role_contract() -> None:
    """ArtifactFile 的可请求角色保持精确枚举类型。"""
    # 元组元素类型必须收窄到 fr.ArtifactFile，而不是泛化的 Enum。
    roles: tuple[fr.ArtifactFile, ...] = (
        fr.ArtifactFile.CONTINUOUS_FUNCTION,
        fr.ArtifactFile.DISCRETE_FUNCTION,
        fr.ArtifactFile.CONSTRAIN_FUNCTION,
        fr.ArtifactFile.GENERATED_C_SOURCE,
        fr.ArtifactFile.GENERATED_C_HEADER,
        fr.ArtifactFile.NATIVE_RESOURCES,
        fr.ArtifactFile.NATIVE_RESOURCE_DESCRIPTION,
        fr.ArtifactFile.NATIVE_RESOURCE_BUILD,
        fr.ArtifactFile.README,
        fr.ArtifactFile.CONFIGURE_LOG,
        fr.ArtifactFile.BUILD_LOG,
    )
    assert_type(roles, tuple[fr.ArtifactFile, ...])


def runtime_callback_contract(model: CompiledModel[NumpyArray]) -> None:
    """真实编译模型所持有的回调 Protocol 与返回结构。"""
    # 连续函数必定存在；离散函数与默认参数函数是可选的，所以要判空。
    functions = model.functions
    assert_type(functions, RuntimeFunctions[NumpyArray])
    assert_type(functions.continuous_fn, StepFn[NumpyArray])
    assert_type(functions.discrete_fn, DiscreteFn[NumpyArray] | None)
    assert_type(functions.default_p_fn, DefaultPFn[NumpyArray] | None)
    # 空赋值即可调用；返回结构按字段逐项断言。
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
    # 判空之后的调用结果同样要满足 DiscreteResult 的字段类型。
    discrete_fn = functions.discrete_fn
    if discrete_fn is not None:
        discrete_result = discrete_fn(
            0.0,
            # #region 06-extend-1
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
    # 默认参数函数不接受实参，只返回打包好的默认值。
    default_p_fn = functions.default_p_fn
    if default_p_fn is not None:
        assert_type(default_p_fn, DefaultPFn[NumpyArray])
        assert_type(default_p_fn(), NumpyArray)


class PlantConfig(BaseModel):
    """声明配置基类，参数校验由 Pydantic 负责。"""

    gain: float


# #endregion 06-extend-1


# config 关联把 Pydantic 模型挂在声明上，Config 属性因此带上精确类型。
@fr.block(config=PlantConfig)
def ConfiguredBlock(config: PlantConfig, offset: float = 0.0) -> None:
    del config, offset


@fr.system(config=PlantConfig)
def ConfiguredChild(config: PlantConfig, *, label: str) -> None:
    del config, label


@fr.system
def RootSystem(scale: float, *, label: str) -> None:
    # 根系统把位置参数与关键字参数继续传给子声明。
    ConfiguredBlock("block", PlantConfig(gain=scale), offset=1.0)
    ConfiguredChild("child", PlantConfig(gain=scale), label=label)


def declaration_param_spec_contract() -> None:
    """Pydantic 首参关联以及根/嵌套 ParamSpec 返回类型。"""
    # Config 属性暴露原配置类型，实例化则返回句柄，build 返回 IR 构造器。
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
    # 关键契约：target 的数组类型决定返回模型的泛型参数。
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
    # CasADi 与 native 目标返回各自的具体模型类型，而不是通用 CompiledModel。
    assert_type(compiler.compile(source, target=fr.targets.casadi), fr.CasadiModel)
    assert_type(
        compiler.compile(source, target=fr.targets.NativeTarget()), fr.NativeModel
    )
    assert_type(
        compiler.compile(source, target=fr.targets.NativeBatchTarget(batch_size=2)),
        fr.BatchModel[fr.NumpyArray],
    )
    assert_type(
        compiler.load(artifact, target=custom_target),
        CompiledModel[NDArray[np.float64]],
    )
    assert_type(
        compiler.load(artifact, target=fr.targets.numpy), CompiledModel[NumpyArray]
    )
    assert_type(compiler.load(artifact, target=fr.targets.casadi), fr.CasadiModel)
    # convert 只接受 CasADi 模型作为起点，因此这里显式 load 出 CasADi 再转换。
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
        fr.BatchModel[fr.NumpyArray],
    )


def resource_alias_contract(
    resources: Mapping[str, Mapping[str, object]],
) -> ResourceMap:
    """ResourceMap 是公共字符串映射别名，外层与载荷层级均保留。"""
    # 入参的嵌套 Mapping 结构必须能原样当成 ResourceMap 使用。
    assert_type(resources, ResourceMap)
    return resources


def public_value_alias_contract(
    build_value: BuildValue[NumpyArray], runtime_input: RuntimeInput[NumpyArray]
) -> None:
    """宿主构造值与运行输入别名保持不同的公开边界。"""
    # 两个别名都基于同一数组类型，但语义边界不同：一个是构造输入，一个是运行输入。
    assert_type(build_value, BuildValue[NumpyArray])
    assert_type(runtime_input, RuntimeInput[NumpyArray])
