"""低层 PyIrBuilder、Signal 和句柄契约。

常规建模优先用 ``@fr.block`` / ``@fr.system``；本例直接配对 begin/end
展示高级工具接口如何写入同一 Rust IR。

运行：``python packages/fly_ruler/examples/core/authoring.py [--output 目录]``。
预期：向 stdout 打印一行 JSON。evidence 记录 builder 的层级路径、块清单和信号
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
from fly_ruler_core._core import PyIrBuilder
from fly_ruler_core.api._assets import _collect_assets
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


# 把本轮的观察结论收进可 JSON 序列化的结构，外部脚本可直接比对字段而不必解析打印文本。
class BuilderEvidence(TypedDict):
    builder_name: str
    root_scope: str
    root_path: str
    subsystem_path: str
    subsystem_name: str
    block_path: str
    block_scope: str
    block_count: int
    blocks: list[tuple[str, str, str]]
    resource_paths: list[str]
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


def build_model() -> tuple[ModelDeclaration, BuilderEvidence]:
    """用配对的 begin/end 手工搭建三层结构，并收集接口契约证据。"""
    # PyIrBuilder 是 @fr.block / @fr.system 的底层实现；这里不用装饰器，改为手动配对。
    with _collect_assets(fr.BuildOptions().externalize_threshold) as collector:
        builder = PyIrBuilder()
        # 顶层是一个 system 作用域，作用域类型与名字由 begin_* 决定。
        builder.begin_system("AuthoringDemo")
        assert builder.scope_kind == "system"
        assert builder.name == "AuthoringDemo"
        root_path = builder.scope_path
        command = fr.input("command", (2,), unit="m/s", description="机体系速度")

        # 子系统只改变命名路径，不引入独立的求解或编译边界。
        subsystem_path = builder.begin_subsystem("plant")
        assert builder.scope_kind == "subsystem"
        assert builder.scope_path == subsystem_path
        subsystem_command = fr.input(
            "command", (2,), unit="m/s", description="子系统输入速度"
        )

        # 块是最小可复用单元，名字由块实例名与块类型名两部分组成。
        block_path = builder.begin_block("operators", "OperatorExample")
        assert builder.scope_kind == "block"
        assert builder.scope_path == block_path
        x = fr.input("x", (2,), unit="m/s", description="待演示的信号")
        fr.param("gain", default=[2.0, 3.0], unit="1", description="逐分量增益")
        # 构建作用域内的实数常量统一登记为资源；默认保留完整矩阵，sparse=True 才压紧。
        matrix = fr.math.matrix([[1.0, 2.0], [3.0, 4.0]])
        transpose = matrix.T
        # Signal 句柄携带完整元数据；这组断言固定了外部工具可以依赖的字段含义。
        assert x.kind == "input"
        assert x.name == "x"
        assert x.dim == [2]
        assert x.dtype == "Float"
        assert x.unit == "m/s"
        assert x.description == "待演示的信号"
        assert x.path == f"{block_path}::x"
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

        # end_block 返回可下标访问的句柄，键是块内输出名，值携带路径与方向。
        block = builder.end_block()
        assert block.path == block_path
        assert block["reverse_add"].kind == "output"
        assert block["reverse_add"].path == f"{block_path}::reverse_add"
        # iter_blocks 每行给出 (路径, 作用域名, 类型名)。
        # 数值矩阵和插值表都在 resource_paths 中；排序只为稳定展示，不是构建顺序。
        assert builder.block_count == 1
        block_rows = builder.iter_blocks()
        assert block_rows == [(block_path, "operators", "OperatorExample")]
        resources = sorted(builder.resource_paths)
        assert resources == [
            f"{block_path}::_matrix_0",
            f"{block_path}::_matrix_1",
            f"{block_path}::speed_factor",
        ]

        # connect 显式建立端口连接，替代 DSL 里的 >> 语法。
        fr.connect(subsystem_command, block["x"])
        # 配置式块的类属性暴露了绑定模型与类型标识，实例化时用第二个位置参数传入配置。
        assert ConfiguredScale.fn.__name__ == "ConfiguredScale"
        assert ConfiguredScale.type_id == "ConfiguredScale"
        assert ConfiguredScale.Config is ScaleConfig
        configured = ConfiguredScale("scale", ScaleConfig(factor=3.0))
        fr.connect(subsystem_command, configured.command)
        # export 把子作用域的信号提升到当前作用域，右侧仍是子作用域里的句柄。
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
        # end_subsystem 的句柄按导出名索引，路径以 :: 分隔层级。
        subsystem = builder.end_subsystem()
        assert subsystem.path == subsystem_path
        assert subsystem.name == "plant"
        assert subsystem["configured_scale"].path.endswith("::configured_scale")

        # 顶层把系统输入接到子系统输入，再把子系统输出整体提升为系统输出。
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
        # end_system 关闭作用域，finalize 把定义冻结成不可变 IR，之后才能交给编译器。
        builder.end_system()
        frozen = builder.finalize()
        assert frozen.name == "AuthoringDemo"
        # 装饰器形式与手工 builder 产出同一种 IR，build() 同样返回冻结结果。
        definition_builder = DefinitionProbe.build("DefinitionProbe")
        assert definition_builder.name == "DefinitionProbe"
        assert DefinitionProbe.fn.__name__ == "DefinitionProbe"

        # 把上面断言的结论搬进 TypedDict，main 就能直接序列化输出。
        evidence = BuilderEvidence(
            builder_name=builder.name,
            root_scope="system",
            root_path=root_path,
            subsystem_path=subsystem_path,
            subsystem_name=subsystem.name,
            block_path=block_path,
            block_scope="block",
            block_count=len(block_rows),
            blocks=block_rows,
            resource_paths=resources,
            signal_kind=x.kind,
            signal_name=x.name,
            signal_path=x.path,
            signal_dim=x.dim,
            signal_dtype=x.dtype,
            signal_unit=x.unit,
            signal_description=x.description,
            signal_transpose_op=transpose_op,
            configured_type_id=ConfiguredScale.type_id,
            system_fn_name=DefinitionProbe.fn.__name__,
        )
        return ModelDeclaration(
            frozen, collector.snapshot(frozen._artifact_schema()), builder.build_stats
        ), evidence


def run(output: Path) -> tuple[dict[str, list[float]], BuilderEvidence]:
    """把同一份 IR 编译到 CasADi 目标并执行一次，返回数值结果与证据。"""
    builder, evidence = build_model()
    # rebuild 策略不复用缓存，产物写入 output/cache，保证每次示例都真编译一遍。
    program = compiler.prepare(
        builder,
        settings=ModelSettings(),
        context=OperationContext(store=output / "cache", cache="refresh"),
    )
    model_program = compiler.compile(
        program,
        target=targets.casadi,
        options=CompileOptions(),
        context=OperationContext(store=output / "cache", cache="refresh"),
    )
    model = runtime.bind(model_program)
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
