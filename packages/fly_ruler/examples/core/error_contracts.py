"""真实触发错误后修复：结构检查、后端能力和用户算子提供者。

运行：python error_contracts.py [--output DIR]。仅需基础fly-ruler依赖。
预期：依次打印连接维度错误、两个稳定Python错误码及修复后的数值[2.0]。
--output为统一教学入口保留；本例使用临时编译产物，不写记录。
"""

import argparse

import fly_ruler_core as fr
import numpy as np
from fly_ruler_core import operators
from fly_ruler_core.codegen import BackendCapabilityError
from fly_ruler_core.model.operators import OperatorDefinition, OperatorError, TensorSpec
from pydantic import BaseModel


# #region connection
@fr.block
def Sink() -> None:
    """一个二维输入端口。"""
    u = fr.input("u", (2,))
    fr.output("y", u)


class _ConnectionConfig(BaseModel):
    """根输入维度，在声明前选定。"""

    input_size: int


@fr.system(config=_ConnectionConfig)
def Connected(settings: _ConnectionConfig) -> None:
    """让根输入与块输入相连；配置决定根输入维度。"""
    u = fr.input("u", (settings.input_size,))
    sink = Sink("sink")
    u >> sink.u
    fr.export(y=sink.y)


def _connection() -> None:
    """prepare失败后重新声明，修复连接两端的维度。"""
    try:
        fr.compiler.prepare(Connected.build("Root", _ConnectionConfig(input_size=3)))
    except ValueError as error:
        assert "Dim mismatch" in str(error)
        print(error)
    else:
        raise AssertionError("不匹配的连接意外通过")
    fr.compiler.prepare(Connected.build("Root", _ConnectionConfig(input_size=2)))
    print("连接维度已修复")


# #endregion connection


# #region capability
@fr.block
def Stopped() -> None:
    """前向值不变，但声明了阻断梯度的语义。"""
    u = fr.input("u", (1,))
    fr.output("y", fr.math.stop_gradient(u))


@fr.system
def Capability() -> None:
    """导出只依赖块输入的响应。"""
    u = fr.input("u", (1,))
    block = Stopped("plant")
    u >> block.u
    fr.export(y=block.y)


def _capability() -> None:
    """CasADi拒绝stop_gradient；改用支持它的NumPy目标验证前向值。"""
    program = fr.compiler.prepare(Capability.build("Root"))
    try:
        fr.compiler.compile(program, target=fr.targets.casadi)
    except BackendCapabilityError as error:
        assert error.code == "flyruler.codegen.backend_capability"
        assert error.operation == "stop_gradient"
        print(error)
    else:
        raise AssertionError("CasADi意外接受stop_gradient")
    model = fr.runtime.bind(fr.compiler.compile(program, target=fr.targets.numpy))
    result = model.continuous_fn(
        0.0,
        model.x.build(),
        model.xd.build(),
        model.u.build({"Root::u": [2.0]}),
        model.p.default(),
    )
    np.testing.assert_allclose(result.y.reshape(-1), [2.0])
    print("更换目标后的前向值：", result.y.reshape(-1).tolist())


# #endregion capability


# #region operator
_DEFINITION = OperatorDefinition(
    id="docs.error_contracts.double",
    version="1",
    inputs=(TensorSpec((1,)),),
    output=TensorSpec((1,)),
    contract="y = 2*x",
)


@fr.block
def Double() -> None:
    """声明算子数学契约，此时不需要后端提供者。"""
    u = fr.input("u", (1,))
    fr.output("y", fr.math.call(_DEFINITION, u))


@fr.system
def Custom() -> None:
    """连接使用自定义算子的块。"""
    u = fr.input("u", (1,))
    block = Double("plant")
    u >> block.u
    fr.export(y=block.y)


def _operator() -> None:
    """缺提供者时生成失败；注册后对同一模型程序再次生成并运行。"""
    program = fr.compiler.prepare(Custom.build("Root"))
    try:
        fr.compiler.compile(program, target=fr.targets.numpy)
    except OperatorError as error:
        assert error.code == "flyruler.operator.contract"
        assert error.operator_id == _DEFINITION.id
        print(error)
    else:
        raise AssertionError("缺少提供者意外通过")
    operators.register(
        _DEFINITION,
        {
            "numpy": operators.BackendImplementation(
                factory=lambda attributes: lambda x: 2.0 * x,
                revision="1",
            ),
        },
    )
    model = fr.runtime.bind(fr.compiler.compile(program, target=fr.targets.numpy))
    result = model.continuous_fn(
        0.0,
        model.x.build(),
        model.xd.build(),
        model.u.build({"Root::u": [1.0]}),
        model.p.default(),
    )
    np.testing.assert_allclose(result.y.reshape(-1), [2.0])
    print("注册提供者后的值：", result.y.reshape(-1).tolist())


# #endregion operator


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output")
    parser.parse_args()
    _connection()
    _capability()
    _operator()
