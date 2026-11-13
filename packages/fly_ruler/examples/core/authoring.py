"""通过公开声明API演示配置式定义、Signal和层级句柄。

使用 ``@fr.block`` / ``@fr.system`` 创建独立声明；不手工管理Rust builder
或资产收集上下文。

运行：``python packages/fly_ruler/examples/core/authoring.py [--output 目录]``。
预期：向 stdout 打印一行 JSON。evidence记录声明名、层级句柄和信号
属性，values 是各输出端口在输入 [2.0, 4.0] 下的数值；断言全部通过时退出码为 0。
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TypedDict

import numpy as np
from fly_ruler_core import (
    CompileOptions,
    ModelSettings,
    OperationContext,
    compiler,
    runtime,
    targets,
)
from fly_ruler_core import api as fr
from fly_ruler_core.api.types import BlockHandle, Signal, SubsystemHandle
from fly_ruler_core.model.declaration import ModelDeclaration
from pydantic import BaseModel


# 配置式块用 Pydantic 模型声明参数，编译期即可校验取值，编辑器也能给出字段补全。
class ScaleConfig(BaseModel):
    """配置式块的类型化配置。"""

    factor: float


# config= 把配置模型绑定到块类型，实例化时传入的 settings 就是该模型的一个实例。
@fr.block(config=ScaleConfig)
def ConfiguredScale(settings: ScaleConfig) -> None:
    """对输入向量乘以显式配置的比例。"""
    command = fr.input("command", (2,), unit="m/s")
    fr.output("scaled", command * settings.factor, unit="m/s")


# 装饰后的系统仍保留原始回调，下面用 .fn 与 .build() 验证这一点。
@fr.system
def DefinitionProbe() -> None:
    """用于验证装饰后系统定义仍显式暴露回调函数。"""
    value = fr.input("value", (1,))
    fr.export(value=value)


# 将公开对象的元数据投影为JSON；不把builder或活动Signal保存到数值模型里。
class AuthoringEvidence(TypedDict):
    declaration_name: str
    subsystem_path: str
    subsystem_name: str
    block_path: str
    signal_kind: str
    signal_name: str
    signal_path: str
    signal_dim: list[int]
    signal_dtype: str
    signal_unit: str
    signal_description: str
    signal_transpose_op: str
    configured_type_id: str
    system_fn_name: str


def build_model() -> tuple[ModelDeclaration, AuthoringEvidence]:
    """用公开定义构造三层系统，收集真实句柄和Signal的声明期元数据。"""
    observed_signal: Signal | None = None
    observed_block: BlockHandle | None = None
    observed_subsystem: SubsystemHandle | None = None
    transpose_op = ""

    @fr.block
    def OperatorExample() -> None:
        """声明算术、矩阵与插值输出，所有资源由System.build封口。"""
        nonlocal observed_signal, transpose_op
        x = fr.input("x", (2,), unit="m/s", description="待演示的信号")
        fr.param("gain", default=[2.0, 3.0], unit="1", description="逐分量增益")
        # 构建作用域内的实数常量统一登记为资源；默认保留完整矩阵，sparse=True 才压紧。
        matrix = fr.math.matrix([[1.0, 2.0], [3.0, 4.0]])
        observed_signal = x
        transpose = matrix.T
        # Signal 句柄携带完整元数据；这组断言固定了外部工具可以依赖的字段含义。
        assert x.kind == "input"
        assert x.name == "x"
        assert x.dim == [2]
        assert x.dtype == "Float"
        assert x.unit == "m/s"
        assert x.description == "待演示的信号"
        assert x.path == "Root.plant.operators::x"
        # 普通输入没有替换值与流形约束，因此两项都是 None。
        assert x.default_value is None
        assert x.manifold is None
        # 导出使用局部节点表；root 指向信号包装，expr 再指向转置算子。
        graph = transpose.to_expr_dict()
        nodes = graph["nodes"]
        transpose_op = str(nodes[nodes[graph["root"]]["expr"]]["op"])
        assert transpose_op == "transpose"

        # 反向算术运算符、向量切片、比较与矩阵乘法都会生成可编译表达式。
        # 下面这批输出把运算符重载的覆盖范围固定下来，书写方式与手写数学式一致。
        fr.output("reverse_add", 1.0 + x)
        fr.output("signal_divide", x / 2.0)
        fr.output("reverse_subtract", 10.0 - x)
        fr.output("reverse_multiply", 2.0 * x)
        fr.output("reverse_divide", 12.0 / x)
        fr.output("reverse_power", 2.0**x)
        fr.output("negate", -x)
        fr.output("slice", x[1])
        # 比较运算产出布尔信号，可作为后续逻辑组合的输入。
        fr.output("greater", x > 2.5)
        fr.output("less", x < 3.5)
        fr.output("greater_equal", x >= 4.0)
        fr.output("less_equal", x <= 2.0)
        fr.output("transpose", transpose)
        fr.output("matmul", matrix @ x)
        fr.output("matrix_product", matrix @ matrix)
        # 显式执行反向矩阵运算符，模拟左侧外部矩阵委托给 Signal 的情形。
        fr.output(
            "reverse_matrix_product",
            matrix.__rmatmul__(fr.math.matrix([[0.0, 1.0], [1.0, 0.0]])),
        )
        # 插值表是随模型一起编译的资源：网格点 [0, 10] 对应输出 [1, 3]。
        table = fr.resource.interpolator(
            "speed_factor",
            [np.array([0.0, 10.0])],
            np.array([1.0, 3.0]),
        )
        # x[0] 的单位是 m/s，查表得到的 speed_factor 是无量纲倍率。
        fr.output("resource_sample", table(x[0]))

    @fr.system
    def Plant() -> None:
        """通过BlockHandle接线，配置与非配置块共用同一系统输入。"""
        nonlocal observed_block
        subsystem_command = fr.input("command", (2,), unit="m/s")
        block = OperatorExample("operators")
        observed_block = block
        assert block.path == "Root.plant.operators"
        assert block["reverse_add"].kind == "output"
        fr.connect(subsystem_command, block["x"])
        configured = ConfiguredScale("scale", ScaleConfig(factor=3.0))
        fr.connect(subsystem_command, configured.command)
        fr.export(
            reverse_add=block["reverse_add"],
            signal_divide=block["signal_divide"],
            reverse_subtract=block["reverse_subtract"],
            reverse_multiply=block["reverse_multiply"],
            reverse_divide=block["reverse_divide"],
            reverse_power=block["reverse_power"],
            negate=block["negate"],
            slice_value=block["slice"],
            greater=block["greater"],
            less=block["less"],
            greater_equal=block["greater_equal"],
            less_equal=block["less_equal"],
            transpose=block["transpose"],
            matmul=block["matmul"],
            matrix_product=block["matrix_product"],
            reverse_matrix_product=block["reverse_matrix_product"],
            resource_sample=block["resource_sample"],
            configured_scale=configured.scaled,
        )

    @fr.system
    def Root() -> None:
        """通过SubsystemHandle把子系统的具名输入输出接到根系统。"""
        nonlocal observed_subsystem
        command = fr.input("command", (2,), unit="m/s", description="机体系速度")
        subsystem = Plant("plant")
        observed_subsystem = subsystem
        fr.connect(command, subsystem["command"])
        fr.export(
            reverse_add=subsystem["reverse_add"],
            signal_divide=subsystem["signal_divide"],
            reverse_subtract=subsystem["reverse_subtract"],
            reverse_multiply=subsystem["reverse_multiply"],
            reverse_divide=subsystem["reverse_divide"],
            reverse_power=subsystem["reverse_power"],
            negate=subsystem["negate"],
            slice_value=subsystem["slice_value"],
            greater=subsystem["greater"],
            less=subsystem["less"],
            greater_equal=subsystem["greater_equal"],
            less_equal=subsystem["less_equal"],
            transpose=subsystem["transpose"],
            matmul=subsystem["matmul"],
            matrix_product=subsystem["matrix_product"],
            reverse_matrix_product=subsystem["reverse_matrix_product"],
            resource_sample=subsystem["resource_sample"],
            configured_scale=subsystem["configured_scale"],
        )

    declaration = Root.build("AuthoringDemo")
    assert observed_signal is not None
    assert observed_block is not None
    assert observed_subsystem is not None
    assert ConfiguredScale.Config is ScaleConfig
    assert ConfiguredScale.fn.__name__ == "ConfiguredScale"
    signal = observed_signal
    evidence = AuthoringEvidence(
        declaration_name=declaration.name,
        subsystem_path=observed_subsystem.path,
        subsystem_name=observed_subsystem.name,
        block_path=observed_block.path,
        signal_kind=signal.kind,
        signal_name=signal.name,
        signal_path=signal.path,
        signal_dim=signal.dim,
        signal_dtype=signal.dtype,
        signal_unit=signal.unit,
        signal_description=signal.description,
        signal_transpose_op=transpose_op,
        configured_type_id=ConfiguredScale.type_id,
        system_fn_name=DefinitionProbe.fn.__name__,
    )
    return declaration, evidence


def run(output: Path) -> tuple[dict[str, list[float]], AuthoringEvidence]:
    """把同一份 IR 编译到 CasADi 目标并执行一次，返回数值结果与证据。"""
    declaration, evidence = build_model()
    # refresh策略不复用缓存，产物写入 output/cache，保证每次示例都真编译一遍。
    program = compiler.prepare(
        declaration,
        settings=ModelSettings(),
        context=OperationContext(store=output / "cache", cache="refresh"),
    )
    target_program = compiler.compile(
        program,
        target=targets.casadi,
        options=CompileOptions(),
        context=OperationContext(store=output / "cache", cache="refresh"),
    )
    model = runtime.bind(target_program)
    # 连续函数签名固定为 (t, x, xd, u, p)；纯代数模型没有状态，因此只给输入赋值。
    result = model.continuous_fn(
        0.0,
        model.x.build(),
        model.xd.build(),
        model.u.build({"Root::command": [2.0, 4.0]}),
        model.p.build(),
    )
    # 输出按 :: 路径读取，得到 名称 → 数值 的映射。
    values = model.y.read(result.y, by="path")
    numeric = {
        name: model.to_numpy(value).reshape(-1).tolist()
        for name, value in values.items()
    }
    return numeric, evidence


def main() -> None:
    """解析参数、准备输出目录，并打印证据与数值结果。"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="产物目录；默认临时目录自动清理")
    args = parser.parse_args()
    # 省略 --output 时使用临时目录，退出即删除，保证示例可以反复干净运行。
    with TemporaryDirectory(prefix="flyruler-authoring-") as temporary:
        output = args.output or Path(temporary)
        output.mkdir(parents=True, exist_ok=True)
        values, evidence = run(output)
        print(json.dumps({"evidence": evidence, "values": values}, ensure_ascii=False))


if __name__ == "__main__":
    main()
