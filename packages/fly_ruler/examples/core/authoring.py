"""低层 PyIrBuilder、Signal 和句柄契约。

常规建模优先用 ``@fr.block`` / ``@fr.system``；本例直接配对 begin/end
展示高级工具接口如何写入同一 Rust IR。运行后会编译并执行，默认产物临时清理。
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TypedDict

import fly_ruler_core as fr
import numpy as np
from pydantic import BaseModel


class ScaleConfig(BaseModel):
    """配置式块的类型化配置。"""

    factor: float


@fr.block(config=ScaleConfig)
def ConfiguredScale(settings: ScaleConfig) -> None:
    """对输入向量乘以显式配置的比例。"""
    command = fr.input("command", (2,), unit="m/s")
    fr.output("scaled", command * settings.factor, unit="m/s")


@fr.system
def DefinitionProbe() -> None:
    """用于验证装饰后系统定义仍显式暴露回调函数。"""
    value = fr.input("value", (1,))
    fr.export(value=value)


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


def build_model() -> tuple[fr.PyIrBuilder, BuilderEvidence]:
    builder = fr.PyIrBuilder()
    builder.begin_system("AuthoringDemo")
    assert builder.scope_kind == "system"
    assert builder.name == "AuthoringDemo"
    root_path = builder.scope_path
    command = fr.input("command", (2,), unit="m/s", description="机体系速度")

    subsystem_path = builder.begin_subsystem("plant")
    assert builder.scope_kind == "subsystem"
    assert builder.scope_path == subsystem_path
    subsystem_command = fr.input(
        "command", (2,), unit="m/s", description="子系统输入速度"
    )

    block_path = builder.begin_block("operators", "OperatorExample")
    assert builder.scope_kind == "block"
    assert builder.scope_path == block_path
    x = fr.input("x", (2,), unit="m/s", description="待演示的信号")
    fr.param("gain", default=[2.0, 3.0], unit="1", description="逐分量增益")
    matrix = fr.math.matrix([[1.0, 2.0], [3.0, 4.0]])
    transpose = matrix.T
    assert x.kind == "input"
    assert x.name == "x"
    assert x.dim == [2]
    assert x.dtype == "Float"
    assert x.unit == "m/s"
    assert x.description == "待演示的信号"
    assert x.path == f"{block_path}::x"
    assert x.default_value is None
    assert x.manifold is None
    assert transpose.to_expr_dict()["expr"]["op"] == "transpose"

    # 反向算术运算符、向量切片、比较与矩阵乘法都会生成可编译表达式。
    fr.output("reverse_add", 1.0 + x)
    fr.output("signal_divide", x / 2.0)
    fr.output("reverse_subtract", 10.0 - x)
    fr.output("reverse_multiply", 2.0 * x)
    fr.output("reverse_divide", 12.0 / x)
    fr.output("reverse_power", 2.0**x)
    fr.output("negate", -x)
    fr.output("slice", x[1])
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
    table = fr.resource.interpolator(
        "speed_factor",
        [np.array([0.0, 10.0])],
        np.array([1.0, 3.0]),
    )
    fr.output("resource_sample", table(x[0]))

    block = builder.end_block()
    assert block.path == block_path
    assert block["reverse_add"].kind == "output"
    assert block["reverse_add"].path == f"{block_path}::reverse_add"
    assert builder.block_count == 1
    block_rows = builder.iter_blocks()
    assert block_rows == [(block_path, "operators", "OperatorExample")]
    resources = builder.resource_paths
    assert resources == [f"{block_path}::speed_factor"]

    fr.connect(subsystem_command, block["x"])
    assert ConfiguredScale.fn.__name__ == "ConfiguredScale"
    assert ConfiguredScale.type_id == "ConfiguredScale"
    assert ConfiguredScale.Config is ScaleConfig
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
    subsystem = builder.end_subsystem()
    assert subsystem.path == subsystem_path
    assert subsystem.name == "plant"
    assert subsystem["configured_scale"].path.endswith("::configured_scale")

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
    builder.end_system()
    frozen = builder.finalize()
    assert frozen.name == "AuthoringDemo"
    definition_builder = DefinitionProbe.build("DefinitionProbe")
    assert definition_builder.name == "DefinitionProbe"
    assert DefinitionProbe.fn.__name__ == "DefinitionProbe"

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
        signal_transpose_op=str(transpose.to_expr_dict()["expr"]["op"]),
        configured_type_id=ConfiguredScale.type_id,
        system_fn_name=DefinitionProbe.fn.__name__,
    )
    return builder, evidence


def run(output: Path) -> tuple[dict[str, list[float]], BuilderEvidence]:
    builder, evidence = build_model()
    model = fr.Compiler(
        fr.CompilerSpec(artifact_dir=output / "cache", cache_policy="rebuild")
    ).compile(builder, target=fr.targets.numpy)
    result = model.continuous_fn(
        0.0,
        model.x.build(),
        model.xd.build(),
        model.u.build({"Root::command": [2.0, 4.0]}),
        model.p.build(),
    )
    values = model.y.read(result.y, by="path")
    numeric = {
        name: model.to_numpy(value).reshape(-1).tolist()
        for name, value in values.items()
    }
    return numeric, evidence


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="产物目录；默认临时目录自动清理")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="flyruler-authoring-") as temporary:
        output = args.output or Path(temporary)
        output.mkdir(parents=True, exist_ok=True)
        values, evidence = run(output)
        print(json.dumps({"evidence": evidence, "values": values}, ensure_ascii=False))


if __name__ == "__main__":
    main()
