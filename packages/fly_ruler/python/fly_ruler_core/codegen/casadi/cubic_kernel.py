"""C/native 的融合 cubic 降低与模板，不承担数学图的持久化。

标准 CasADi 图负责序列化和继续 AD；冷构建将同一 plan 和系数降低为
可内联 C 的 External 节点。模板直接生成值、梯度及 HVP，不存完整 Hessian。
"""

from __future__ import annotations

from collections.abc import Sequence
from math import prod
from pathlib import Path
from sys import platform
from tempfile import NamedTemporaryFile, gettempdir
from typing import TYPE_CHECKING, Literal

import casadi as ca
import numpy as np
from jinja2 import Environment, FileSystemLoader, StrictUndefined
from numpy.typing import ArrayLike

from fly_ruler_core._numeric.casadi import (
    _build_cubic_interpolant as _symbolic_interpolant,
)
from fly_ruler_core.codegen.options import CompileOptions

if TYPE_CHECKING:
    from casadi.casadi import _GenericType

    from fly_ruler_core._core import PyCompiledPlan
    from fly_ruler_core.artifacts.casadi import CasadiGraph
    from fly_ruler_core.codegen.python.analysis import _PythonPlanAnalysis
    from fly_ruler_core.model.description import ModelDescription
    from fly_ruler_core.model.settings import ModelSettings


type _KernelLoad = Literal[
    "value",
    "gradient",
    "jet",
    "hvp",
    "hvp_forward",
    "locate",
    "basis",
    "gather",
    "contract",
]


_templates = Environment(
    loader=FileSystemLoader(Path(__file__).parent / "templates" / "cubic"),
    undefined=StrictUndefined,
    trim_blocks=True,
    lstrip_blocks=True,
    keep_trailing_newline=True,
)


def _cubic_kernel_body(
    breaks: Sequence[Sequence[float]],
    basis: Sequence[ArrayLike],
    coefficients: ArrayLike,
    grid_sizes: Sequence[int],
    n_out: int,
    load: _KernelLoad,
    *,
    derivative_order: Literal[0, 1, 2] = 2,
) -> str:
    """生成定位、Horner、连续通道读取及逐轴方向收缩的 C 函数体。

    HVP 递推沿收缩方向传播 T、G、dot(T)、dot(G)，不存储完整 Hessian。
    单独阶段入口供诊断使用，其数组 I/O 成本不可简单相加为完整查询成本。
    """
    dimensions = len(grid_sizes)
    want_gradient = load not in ("value", "gather", "locate")
    want_hvp = load in ("hvp", "hvp_forward")
    if load in ("contract", "basis"):
        want_gradient = derivative_order >= 1
        want_hvp = derivative_order == 2
    block = dimensions + 1
    lanes = block if want_gradient else 1
    if want_hvp:
        lanes = (4 if load == "hvp_forward" else 2) * block
    axes = [
        {
            "index": axis,
            "nodes": ",".join(
                format(float(v), ".17g") for v in np.asarray(nodes).reshape(-1)
            ),
            "span_count": len(nodes) - 1,
            "polynomials": ",".join(
                format(float(v), ".17g") for v in np.asarray(polynomials).reshape(-1)
            ),
            "support_stride": 4 ** (dimensions - axis - 1),
            "coefficient_stride": prod(grid_sizes[axis + 1 :]) * n_out,
        }
        for axis, (nodes, polynomials) in enumerate(zip(breaks, basis, strict=True))
    ]
    return _templates.get_template("body.c.jinja2").render(
        dimensions=dimensions,
        axes=axes,
        coefficients=",".join(
            format(float(v), ".17g") for v in np.asarray(coefficients).reshape(-1)
        ),
        channels=n_out,
        support=4**dimensions,
        block=block,
        lanes=lanes,
        load=load,
        want_gradient=want_gradient,
        want_hvp=want_hvp,
        derivative_order=derivative_order,
        basis_arrays=["fr_b", "fr_db", "fr_ddb"][: derivative_order + 1],
    )


def _build_cubic_interpolant(
    name: str,
    breaks: Sequence[Sequence[float]],
    basis: Sequence[ArrayLike],
    coefficients: ArrayLike,
    grid_sizes: Sequence[int],
    n_out: int,
) -> ca.Function:
    """构建 C 生成阶段的融合节点与精确嵌套 AD 规则。

    External 通过真实 fwd1 C 入口声明能力，有限差分关闭。预置 SX 规则
    组合 gradient/HVP 内核；HVP 的继续求导回到同一系数的符号表达式。
    CodeGenerator 内联模板体，输出不链接临时 DLL。持久化消费 canonical
    图而非这些短生命周期的编译节点，见 lower_cubic_program。
    """
    options: dict[str, _GenericType] = {
        "enable_fd": False,
        "enable_reverse": False,
        "enable_jacobian": False,
        "jac_penalty": -1,
        "max_num_dir": 1,
    }
    d = len(grid_sizes)
    q = ca.SX.sym("q", d)
    direction = ca.SX.sym("direction", d)
    q_dot = ca.SX.sym("q_dot", d)
    direction_dot = ca.SX.sym("direction_dot", d)
    symbolic = _symbolic_interpolant(
        name + "_reference", breaks, basis, coefficients, grid_sizes, n_out
    )(q)
    gradient = ca.jacobian(symbolic, q)
    hvp_reference = ca.jtimes(gradient, q, direction)
    hvp_name = name + "_hvp"
    hvp_fwd = ca.Function(
        "fwd1_" + hvp_name,
        [q, direction, ca.SX.sym("out", n_out, d), q_dot, direction_dot],
        [
            ca.jtimes(
                hvp_reference,
                ca.vertcat(q, direction),
                ca.vertcat(q_dot, direction_dot),
            )
        ],
    )
    gradient_name = name + "_gradient"
    functions = []
    specifications: tuple[
        tuple[str, _KernelLoad, list[tuple[str, int, int]], int, int, bool], ...
    ] = (
        (name, "value", [("q", d, 1)], n_out, 1, False),
        (
            "fwd1_" + name,
            "gradient",
            [("q", d, 1), ("value_out", n_out, 1), ("v", d, 1)],
            n_out,
            1,
            True,
        ),
        (gradient_name, "gradient", [("q", d, 1)], n_out, d, False),
        (
            "fwd1_" + gradient_name,
            "hvp",
            [("q", d, 1), ("gain_out", n_out, d), ("v", d, 1)],
            n_out,
            d,
            False,
        ),
        (hvp_name, "hvp", [("q", d, 1), ("v", d, 1)], n_out, d, False),
        (
            "fwd1_" + hvp_name,
            "hvp_forward",
            [
                ("q", d, 1),
                ("v", d, 1),
                ("hvp_out", n_out, d),
                ("q_dot", d, 1),
                ("v_dot", d, 1),
            ],
            n_out,
            d,
            False,
        ),
    )
    for fn_name, load, inputs, rows, columns, directional_value in specifications:
        functions.append(
            {
                "name": fn_name,
                "inputs": [
                    {
                        "name": n,
                        "sparsity": " ".join(
                            map(
                                str,
                                [r, c, *range(0, r * c + 1, r), *list(range(r)) * c],
                            )
                        ),
                    }
                    for n, r, c in inputs
                ],
                "rows": rows,
                "columns": columns,
                "sparsity": " ".join(
                    map(
                        str,
                        [
                            rows,
                            columns,
                            *range(0, rows * columns + 1, rows),
                            *list(range(rows)) * columns,
                        ],
                    )
                ),
                "directional_value": directional_value,
                "body": _cubic_kernel_body(
                    breaks, basis, coefficients, grid_sizes, n_out, load
                ),
            }
        )
    source = _templates.get_template("external.c.jinja2").render(
        functions=functions, channels=n_out, dimensions=d
    )
    with NamedTemporaryFile(
        mode="w", suffix=".c", prefix="fly_ruler_cubic_", delete=False
    ) as file:
        file.write(source)
        source_path = Path(file.name)
    try:
        importer = ca.Importer(
            str(source_path),
            "shell",
            # This library hosts codegen nodes. Final C/native is optimized by
            # its own toolchain; optimizing this temporary host duplicates work.
            {
                "flags": ["/Od"] if platform == "win32" else ["-O0"],
                "directory": gettempdir() + "/",
            },
        )
    finally:
        source_path.unlink()
    hvp = ca.external(
        hvp_name, importer, options | {"cache": {hvp_fwd.name(): hvp_fwd}}
    )
    gradient_forward = ca.Function(
        "fwd1_" + gradient_name,
        [q, ca.SX.sym("gain_out", n_out, d), direction],
        [hvp(q, direction)],
    )
    gradient_fn = ca.external(
        gradient_name,
        importer,
        options | {"cache": {gradient_forward.name(): gradient_forward}},
    )
    forward = ca.Function(
        "fwd1_" + name,
        [q, ca.SX.sym("value_out", n_out), direction],
        [gradient_fn(q) @ direction],
    )
    value = ca.external(name, importer, options | {"cache": {forward.name(): forward}})
    for function in (value, gradient_fn, hvp):
        if function.forward(1).class_name() != "SXFunction":
            raise RuntimeError("Cubic lowering requires exact symbolic forward rules")
    return value


def _lower_cubic_program(
    plan: PyCompiledPlan,
    description: ModelDescription,
    settings: ModelSettings,
    canonical: CasadiGraph,
    *,
    analysis: _PythonPlanAnalysis | None = None,
    options: CompileOptions,
) -> CasadiGraph:
    """将持久化的数学图降低为自包含的融合 C 图。

    canonical 保留可序列化的标准 CasADi 算子。仅 C/native 冷构建消费
    融合外部节点，CodeGenerator 内联其模板运算体；生成产物无 DLL 依赖。
    exact forward 规则保留任意阶符号 AD，有限差分始终关闭。
    """
    from fly_ruler_core.codegen.python.analysis import _analyze_plan
    from fly_ruler_core.codegen.python.generator import _PythonModuleGenerator

    if analysis is None:
        analysis = _analyze_plan(plan, "casadi", prune_unused=options.prune_unused)
    if not analysis.resources.has_cubic:
        return canonical
    generator: _PythonModuleGenerator = _PythonModuleGenerator(
        "casadi", cubic_implementation="fused", casadi=options.casadi
    )
    graph = generator.build_graph(
        plan,
        description,
        analysis.resources.payloads,
        dt=settings.dt,
        integrator=settings.integrator,
        so3_integrator=settings.so3_integrator,
        prune_unused=options.prune_unused,
        analysis=analysis,
    )
    return graph
