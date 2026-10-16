"""把一份编译后的 Rust plan 渲染为可执行的 Python 后端模块。

本模块负责 *结构性* 代码生成：向量解包、block phase 函数、系统调度、流形积分与
公开模型入口。它不知道单个表达式算子由 NumPy、JAX 或 CasADi 怎么拼写，那是相邻
lowering 模块的职责。

调试生成代码时这条分工很关键：block 顺序或切片错位属于生成器与布局问题，`solve`
或 `stack` 表达式写错属于 lowering 问题。把边界写明，后端语法就不会渗进每个结构性
模板。
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Sequence
from dataclasses import replace
from enum import StrEnum
from math import prod
from typing import TYPE_CHECKING, Literal, TypeVar, cast

from ..._core import (
    PyBlockContext,
    PyBlockExecutionSlice,
    PyCompiledPlan,
    PyJacobianPlan,
    PyManifoldSegment,
    PyVectorLayout,
)
from ...basic import SO3Integrator
from ...casadi_options import CasadiOptions
from ...ops import _bind_calls
from ...payloads import PAYLOADS
from ...runtime.backend import CasadiArray, CasadiDMArray
from ...runtime.functions import (
    ConstrainFn,
    DefaultPFn,
    DiscreteFn,
    DiscreteResult,
    FlowFn,
    RuntimeFunctions,
    StepFn,
)
from ..capabilities import PythonBackendName
from ..casadi.blocks import BlockDecision, choose_block, phase_context
from ..program import BackendProgram, ResourceMap
from ..resources import resource_map_from_plan
from .analysis import _PythonPlanAnalysis, analyze_plan
from .casadi_lowering import CasADiExpressionLowerer
from .expression_program import LoweredExpressionProgram
from .numpy_lowering import NumPyLikeExpressionLowerer
from .resources import (
    resource_template_context,
    sanitize_identifier,
)
from .templates import render

# _emit_* 方法所用的行输出回调的类型别名。
_Emitter = Callable[[str], None]
_TemplateItem = dict[str, object]
_LayoutItem = tuple[str, int, int, list[int]]
ArrayT = TypeVar("ArrayT")
if TYPE_CHECKING:
    from ...runtime.model import ModelDescription
"""生成模块的数组类型参数，随后端绑定到具体的数组类型。"""


class _PythonBackend(StrEnum):
    """一次后端产物所选用的 Python 执行方言。"""

    NUMPY = "numpy"
    """以 NumPy 数组为运行时的纯 Python 后端。"""
    CASADI = "casadi"
    """以 CasADi 符号为运行时的后端，支持自动微分。"""
    JAX = "jax"
    """以 JAX 数组为运行时的后端，支持 JIT 与自动微分。"""
    TORCH = "torch"
    """以 PyTorch 张量为运行时的后端，支持自动微分、vmap 与二阶导。"""


class _PythonModuleGenerator[ArrayT]:
    """生成并恢复一个 NumPy、CasADi、JAX 或 Torch 的 Python 模块。

    生成器用显式枚举配置，不采用子类钩子。支持的方言只有四种，穷尽分支比一棵把行为
    分散到多个 mixin 的继承树更容易审计。表达式树仍然交给专门的 lowering 器，因为源码
    表达式是整条流水线里唯一刻意基于字符串的部分；行主序展平、zeros、拼接与字面量构造
    这类结构性后端语法也归它所有，生成器不会把回调再注入回去。
    """

    _TORCH_DTYPES: dict[str, str] = {
        "float32": "torch.float32",
        "float64": "torch.float64",
    }

    def __init__(
        self,
        backend: _PythonBackend | str,
        device: str = "cpu",
        dtype: str = "float32",
        cubic_implementation: Literal["symbolic", "fused"] = "symbolic",
        casadi: CasadiOptions | None = None,
    ) -> None:
        """按所选方言配置生成器。

        Args:
            backend: 后端枚举成员或它的字符串值，取值 `numpy`、`casadi`、
                `jax` 或 `torch`。
            device: Torch 目标设备字符串，如 `"cpu"`、`"cuda"`、`"cuda:0"`；
                非 Torch 方言忽略，默认 `"cpu"`。
            dtype: Torch 目标精度 `"float32"` 或 `"float64"`；非 Torch 方言
                忽略，默认 `"float32"`。
            cubic_implementation: CasADi cubic 构图方式，默认使用可持久化的
                共享准备数学图；C/native 降低显式选用融合模块。

        Raises:
            ValueError: Torch 方言收到未知精度名时抛出。
        """
        self.backend = _PythonBackend(backend)
        """配置时选定的后端枚举成员。"""
        self.cubic_implementation = cubic_implementation
        self.casadi = CasadiOptions() if casadi is None else casadi
        self.device = device
        """Torch 目标设备字符串；非 Torch 方言不参与生成。"""
        self.dtype = dtype
        """Torch 目标精度名；非 Torch 方言不参与生成。"""
        self.lowering: CasADiExpressionLowerer | NumPyLikeExpressionLowerer
        """与所选方言匹配的表达式降低器。"""
        if self.backend is _PythonBackend.CASADI:
            self.lowering = CasADiExpressionLowerer()
        elif self.backend is _PythonBackend.TORCH:
            if dtype not in self._TORCH_DTYPES:
                raise ValueError(
                    f"torch dtype must be 'float32' or 'float64', got {dtype!r}"
                )
            self.lowering = NumPyLikeExpressionLowerer(
                "torch", device=device, dtype=dtype
            )
        else:
            alias = "np" if self.backend is _PythonBackend.NUMPY else "jnp"
            self.lowering = NumPyLikeExpressionLowerer(alias)

    @property
    def _torch_dtype_expr(self) -> str:
        """返回配置精度对应的 `torch.*` 常量源码。"""
        return self._TORCH_DTYPES.get(self.dtype, "torch.float32")

    @property
    def name(self) -> str:
        """返回后端名称。

        Returns:
            后端枚举成员的值，与模板里使用的后端名一致。
        """
        return self.backend.value

    # =========================================================================
    # 后端编译
    # =========================================================================

    def _render_source(
        self,
        plan: PyCompiledPlan,
        description: ModelDescription,
        resource_map: ResourceMap | None = None,
        dt: float = 0.01,
        integrator: str = "euler",
        so3_integrator: SO3Integrator = "rkmk",
        prune_unused: bool = True,
        *,
        analysis: _PythonPlanAnalysis | None = None,
    ) -> str:
        """生成完整的 Python 源码，但不执行。

        只返回源码文本，便于在未安装目标库的环境里检查生成结果。

        Args:
            plan: 已编译的 Rust plan，提供布局与调度信息。
            resource_map: 资源路径到载荷的映射，默认 `None` 表示从 plan 收集。
            dt: 离散步长，默认 0.01。
            integrator: 离散积分器名称，默认 `"euler"`。
            so3_integrator: SO3 流形积分方式，默认 `"rkmk"`。
            prune_unused: 是否按活根裁剪代码与资源，默认 `True`。

        Returns:
            生成模块的完整源码文本。

        Raises:
            ValueError: `so3_integrator` 不是 `"rkmk"` 或 `"projected"`。
            RuntimeError: plan 缺少布局元数据。
            BackendCapabilityError: plan 使用了所选后端不支持的能力，
                例如 NumPy 下的系统级 Jacobian。
        """

        if so3_integrator not in ("rkmk", "projected"):
            raise ValueError(
                f"so3_integrator must be 'rkmk' or 'projected', got {so3_integrator!r}."
            )

        if analysis is None:
            analysis = analyze_plan(
                plan,
                cast(PythonBackendName, self.name),
                resource_map,
                prune_unused=prune_unused,
            )
        elif (
            analysis.plan is not plan
            or analysis.backend != self.name
            or analysis.prune_unused != prune_unused
        ):
            raise ValueError("Analysis belongs to a different plan or codegen policy")
        if self.backend is _PythonBackend.CASADI:
            if analysis.casadi_options is None:
                analysis.casadi_options = self.casadi
            elif analysis.casadi_options != self.casadi:
                raise ValueError("Analysis belongs to a different CasADi Block policy")
        jacobian_plans = analysis.jacobian_plans
        operations = analysis.operations
        resource_map = analysis.resource_map

        contexts: list[PyBlockContext] = plan.contexts
        layout = plan.layout
        if layout is None:
            raise RuntimeError("Compiled plan missing layout metadata")

        so3_segments = [
            segment
            for segment in layout.manifold_segments_plan
            if segment.manifold == "SO3"
        ]
        so3_segments.sort(key=lambda segment: segment.storage_start)

        payload_arrays = PAYLOADS.collect(plan.param_defaults)
        payload_arrays.update(PAYLOADS.collect(resource_map))

        # 数值方言完全由 lowerer 负责，包括其表达式
        # 所需的导入。generator 只判断某个结构特性是否存在，
        # 并把带类型的上下文传给模板。
        index_helpers = (
            render("numpy_index_helpers.jinja2").rstrip()
            if self.name == "numpy" and operations & {"update_at", "add_at"}
            else ""
        )
        payload_loader = (
            render("payload_loader.jinja2").rstrip() if payload_arrays else ""
        )

        spaces = description.spaces
        # 对流形状态而言，存储维与切空间维不同。
        n_total_tangent = spaces["xdot"].total_size

        parameter_defaults = [
            {
                "path": repr(path),
                "expression": self.lowering.parameter_value(value),
            }
            for path, value in sorted(plan.param_defaults.items())
        ]
        parameter_parts: list[str] = []
        for path, _start, size, _shape in sorted(
            layout.parameters, key=lambda item: item[1]
        ):
            default = (
                f"_PARAM_DEFAULTS.get({path!r}, {self.lowering.zeros(f'({size},)')})"
            )
            parameter_parts.append(self.lowering.flatten_storage(default))

        # 资源插值属于结构性生成：数据表来自 ArtifactStore 的 payload，
        # 表达式节点只按稳定的资源路径
        # 调用生成的函数。
        resource_context = resource_template_context(
            resource_map,
            backend_name=self.name,
            lowering=self.lowering,
        )
        share_cubic_axes = (
            self.backend is not _PythonBackend.CASADI
            or self.cubic_implementation == "symbolic"
        )
        cubic_axes: dict[str, dict[str, object]] = {}
        if isinstance(self.lowering, CasADiExpressionLowerer):
            self.lowering.cubic_axes.clear()
            self.lowering.linear_solvers.clear()
        for resource in resource_context:
            if resource["method"] != "cubic" or not share_cubic_axes:
                continue
            groups = cast(list[str], resource["axis_groups"])
            if isinstance(self.lowering, CasADiExpressionLowerer):
                self.lowering.cubic_axes[str(resource["path"])] = (
                    str(resource["safe_name"]),
                    tuple(groups),
                )
            for group, nodes, basis in zip(
                groups,
                cast(list[str], resource["breaks"]),
                cast(list[str], resource["basis"]),
                strict=True,
            ):
                cubic_axes[group] = {
                    "group": group,
                    "breaks": nodes,
                    "basis": basis,
                }
        resources = render(
            "resource_init.jinja2",
            backend_type=self.name,
            backend_module="casadi"
            if self.backend is _PythonBackend.CASADI
            else "numpy",
            local_alias=self.lowering.alias,
            resources=resource_context,
            cubic_resource_module={
                "symbolic": "fly_ruler_core.codegen.casadi.resources",
                "fused": "fly_ruler_core.codegen.casadi.cubic_kernel",
            }[self.cubic_implementation],
            share_cubic_axes=share_cubic_axes,
            cubic_axes=list(cubic_axes.values()),
        )

        # 每个结构性 emitter 负责计划中一个完整的阶段。
        # 分别收集它们产出的文本，可让最终模块的顺序
        # 在顶层模板中一目了然，而无需引入只用一次的包装函数。
        unpack_pack_lines: list[str] = []
        self._emit_unpack_pack(unpack_pack_lines.append, plan)

        block_lines: list[str] = []
        jacobian_paths = {query.block_path for query in jacobian_plans}
        live_block_paths = {
            block.block_path
            for execution_slice in (
                plan.continuous_slice,
                plan.constraint_slice,
            )
            for block in execution_slice.blocks
        }
        for ctx in contexts:
            if prune_unused and ctx.block_path not in live_block_paths | jacobian_paths:
                continue
            if ctx.block_path not in jacobian_paths:
                self._emit_block_functions(
                    block_lines.append,
                    plan,
                    ctx,
                    analysis=analysis,
                    prune_unused=prune_unused,
                )
        if self.backend is _PythonBackend.CASADI:
            for query in jacobian_plans:
                from ..errors import BackendCapabilityError

                mode = self.casadi.overrides.get(
                    query.block_path, self.casadi.block_mode
                )
                if mode == "sx":
                    raise BackendCapabilityError(
                        backend="casadi",
                        operation="system_jacobian",
                        path=query.block_path,
                        reason="system Jacobian assembly requires an MX Block",
                    )
                analysis.casadi_blocks[query.block_path] = BlockDecision(
                    query.block_path,
                    "mx",
                    "override"
                    if query.block_path in self.casadi.overrides
                    else ("auto" if mode == "auto" else "default"),
                    "protected: system_jacobian",
                    None,
                )
            for path, mode in self.casadi.overrides.items():
                if path not in analysis.casadi_blocks:
                    analysis.casadi_blocks[path] = BlockDecision(
                        path,
                        mode,
                        "override",
                        "pruned",
                        0,
                        True,
                    )
        for query in jacobian_plans:
            self._emit_jacobian_functions(
                block_lines.append,
                plan,
                query,
                analysis=analysis,
                prune_unused=prune_unused,
            )

        so3_lines: list[str] = []
        if so3_segments:
            query_representations = {
                representation
                for query in jacobian_plans
                for representation in (
                    query.output_representation,
                    query.wrt_representation,
                )
                if representation is not None
            }
            self._emit_so3_helpers(
                so3_lines.append,
                so3_segments,
                spaces["x"].total_size,
                so3_integrator=so3_integrator,
                force_quaternion_exp="Quaternion" in query_representations,
                force_matrix_exp="RotationMatrix" in query_representations,
            )

        system_lines: list[str] = []
        self._emit_continuous_fn(
            system_lines.append, plan, contexts, layout, prune_unused=prune_unused
        )

        discrete_lines: list[str] = []
        self._emit_discrete_fn(
            discrete_lines.append,
            integrator=integrator,
            so3_segments=so3_segments,
            so3_integrator=so3_integrator,
        )

        return render(
            "module.py.jinja2",
            backend=self.name,
            operator_requirements=repr(analysis.operator_requirements),
            casadi_block_plan=repr(
                tuple(d.details() for _, d in sorted(analysis.casadi_blocks.items()))
            ),
            imports=self.lowering.imports,
            torch_device=repr(self.device),
            torch_dtype=self._torch_dtype_expr,
            index_helpers=index_helpers,
            payload_loader=payload_loader,
            n_x=spaces["x"].total_size,
            n_xdot=n_total_tangent,
            n_xd=spaces["xd"].total_size,
            n_u=spaces["u"].total_size,
            n_p=spaces["p"].total_size,
            n_y=spaces["y"].total_size,
            n_e=spaces["effects"].total_size,
            dt=repr(dt),
            parameter_defaults=parameter_defaults,
            parameter_parts=parameter_parts,
            concatenate_parameters=self.lowering.concatenate("parts"),
            empty_parameters=self.lowering.zeros("(0,)"),
            resources=resources.rstrip(),
            unpack_pack="\n".join(unpack_pack_lines).rstrip(),
            block_functions="\n".join(block_lines).rstrip(),
            so3_helpers="\n".join(so3_lines).rstrip(),
            system_functions="\n".join(system_lines).rstrip(),
            discrete_function="\n".join(discrete_lines).rstrip(),
        )

    def compile(
        self,
        plan: PyCompiledPlan,
        description: ModelDescription,
        resource_map: ResourceMap | None = None,
        dt: float = 0.01,
        integrator: str = "euler",
        so3_integrator: SO3Integrator = "rkmk",
        prune_unused: bool = True,
        *,
        analysis: _PythonPlanAnalysis | None = None,
    ) -> BackendProgram[ArrayT]:
        """由 plan 生成一个完整的 Python 模块。

        渲染与执行分开，ArtifactStore 才能在不再降低 Rust plan 的前提下恢复已持久化的
        后端。

        Args:
            plan: 已编译的 Rust plan，提供布局与调度信息。
            resource_map: 资源路径到载荷的映射，默认 `None` 表示从 plan 收集。
            dt: 离散步长，默认 0.01，写入生成模块的默认积分步长。
            integrator: 离散积分器名称，默认 `"euler"`。
            so3_integrator: SO3 流形积分方式，默认 `"rkmk"`。
            prune_unused: 是否按活根依赖裁剪生成模块，默认 `True`。

        Returns:
            含源码与各运行入口的生成模块。
        """
        if so3_integrator not in ("rkmk", "projected"):
            raise ValueError(
                f"so3_integrator must be 'rkmk' or 'projected', got {so3_integrator!r}."
            )
        if analysis is None:
            analysis = analyze_plan(
                plan,
                cast(PythonBackendName, self.name),
                resource_map,
                prune_unused=prune_unused,
            )
        source_code = self._render_source(
            plan,
            description,
            resource_map,
            dt=dt,
            integrator=integrator,
            so3_integrator=so3_integrator,
            prune_unused=prune_unused,
            analysis=analysis,
        )

        return self.restore(
            plan,
            description,
            source_code,
            resource_map,
            dt,
            prune_unused=prune_unused,
            analysis=analysis,
        )

    def restore(
        self,
        plan: PyCompiledPlan,
        description: ModelDescription,
        source_code: str,
        resource_map: ResourceMap | None = None,
        dt: float = 0.01,
        build_casadi_functions: bool = True,
        prune_unused: bool = True,
        *,
        analysis: _PythonPlanAnalysis | None = None,
    ) -> BackendProgram[ArrayT]:
        """直接执行持久化的生成源码，不再降低 plan。

        Args:
            plan: 生成该源码时使用的已编译 plan。
            source_code: 之前生成的模块源码。
            resource_map: 资源路径到载荷的映射，默认 `None` 表示从 plan 收集。
            prune_unused: 是否按已生成模块对应的活根恢复资源，默认 `True`。

        Returns:
            含源码与各运行入口的生成模块。

        Raises:
            RuntimeError: 生成代码未定义 `continuous_fn`，或 plan 缺少布局元数据。
        """

        # 执行生成的代码以取出可调用对象。
        resource_map = (
            resource_map_from_plan(plan) if resource_map is None else dict(resource_map)
        )
        payload_arrays = PAYLOADS.collect(plan.param_defaults)
        payload_arrays.update(PAYLOADS.collect(resource_map))
        namespace: dict[str, object] = {"_EXTERNAL_PAYLOADS": payload_arrays}
        exec(compile(source_code, "<generated_fly_ruler>", "exec"), namespace)

        requirements = cast(
            tuple[dict[str, object], ...], namespace.get("_OPERATOR_REQUIREMENTS", ())
        )
        namespace["_CALLS"] = _bind_calls(requirements)
        if self.backend is _PythonBackend.CASADI:
            initializers = cast(
                list[tuple[str, Callable[[], object]]],
                namespace.get("_BLOCK_INITIALIZERS", []),
            )
            kernels = cast(dict[str, object], namespace.get("_BLOCK_KERNELS", {}))
            for name, initialize in initializers:
                kernels[name] = initialize()
        continuous_fn = namespace.get("continuous_fn")
        if continuous_fn is None:
            raise RuntimeError("Generated code did not define continuous_fn")

        runtime_functions = RuntimeFunctions(
            continuous_fn=cast(StepFn[ArrayT], continuous_fn),
            discrete_fn=cast(DiscreteFn[ArrayT], namespace.get("discrete_fn")),
            constrain_fn=cast(ConstrainFn[ArrayT], namespace.get("constrain_fn")),
            default_p_fn=cast(DefaultPFn[ArrayT], namespace.get("default_p")),
            flow_fn=cast(FlowFn[ArrayT] | None, namespace.get("flow_fn")),
        )
        if self.backend is _PythonBackend.CASADI and build_casadi_functions:
            from ..casadi.functions import CasadiTraceFunctions, casadi_function_set

            casadi_functions = casadi_function_set(
                cast(RuntimeFunctions[CasadiDMArray], runtime_functions),
                description,
                dt,
                trace=CasadiTraceFunctions(
                    dynamics=cast(ConstrainFn[CasadiArray], namespace["_dynamics_fn"]),
                    integrate=cast(
                        Callable[..., CasadiArray], namespace["_flow_nonzero"]
                    ),
                    discrete=cast(
                        Callable[..., DiscreteResult[CasadiArray]],
                        namespace["discrete_fn"],
                    ),
                ),
                share_cubic_axes=any(
                    data.get("method") == "cubic" for data in resource_map.values()
                ),
            )
            casadi_functions = replace(casadi_functions, _analysis=analysis)
            runtime_functions = cast(RuntimeFunctions[ArrayT], casadi_functions.numeric)
        else:
            casadi_functions = None
        # 批量 Torch 模型对 `_flow_nonzero` 做 vmap：它没有零时长分支，
        # 因此可以按样本映射；零时长由标量 flow_fn 在前置分流。
        flow_nonzero_fn: FlowFn[ArrayT] | None = None
        if self.backend is _PythonBackend.TORCH:
            flow_nonzero_fn = cast(
                FlowFn[ArrayT] | None, namespace.get("_flow_nonzero")
            )
        return BackendProgram(
            source_code=source_code,
            runtime_functions=runtime_functions,
            casadi_functions=casadi_functions,
            flow_nonzero_fn=flow_nonzero_fn,
            _operator_requirements=requirements,
            _casadi_block_plan=cast(
                tuple[dict[str, str | int | float | bool], ...],
                namespace.get("_CASADI_BLOCK_PLAN", ()),
            ),
        )

    # =========================================================================
    # 结构性 emitter（各后端共用）
    # =========================================================================

    def _emit_unpack_pack(self, w: _Emitter, plan: PyCompiledPlan) -> None:
        """用 `unpack_pack.jinja2` 模板生成解包与打包辅助代码。

        Args:
            w: 接收每行源码的写出回调。
            plan: 已编译的 Rust plan。
        """
        layout = plan.layout
        if layout is None:
            return

        def _build_unpack_items(
            mapping: Iterable[_LayoutItem],
        ) -> list[_TemplateItem]:
            """构造解包项的模板上下文。

            Args:
                mapping: 布局项可迭代对象，每项为路径、起始位置、长度与形状。

            Returns:
                形如 `{path, start, size, needs_reshape, reshape_expr}` 的字典列表。
            """
            items: list[_TemplateItem] = []
            for path, start, size, shape in sorted(mapping, key=lambda x: x[1]):
                if shape and (len(shape) > 1 or (len(shape) == 1 and shape[0] > 1)):
                    flat_slice = f"flat[{start}:{start + size}]"
                    reshape_expr = self.lowering.reshape_storage(
                        flat_slice, repr(tuple(shape))
                    )
                    items.append(
                        {
                            "path": repr(path),
                            "start": start,
                            "size": size,
                            "needs_reshape": True,
                            "reshape_expr": reshape_expr,
                        }
                    )
                else:
                    items.append(
                        {
                            "path": repr(path),
                            "start": start,
                            "size": size,
                            "needs_reshape": False,
                            "reshape_expr": "",
                        }
                    )
            return items

        def _build_pack_items(mapping: Iterable[_LayoutItem]) -> list[_TemplateItem]:
            """构造打包项的模板上下文。

            Args:
                mapping: 布局项可迭代对象。

            Returns:
                形如 `{path, start, size, flatten_expr, zeros_expr}` 的字典列表。
            """
            items: list[_TemplateItem] = []
            for path, start, size, _shape in sorted(mapping, key=lambda x: x[1]):
                flatten_expr = self.lowering.flatten_storage(f"data[{path!r}]")
                zeros_expr = self.lowering.zeros(f"({size},)")
                items.append(
                    {
                        "path": repr(path),
                        "start": start,
                        "size": size,
                        "flatten_expr": flatten_expr,
                        "zeros_expr": zeros_expr,
                    }
                )
            return items

        # 解包分类
        unpack_categories = [
            ("x", _build_unpack_items(layout.continuous_states)),
            ("xd", _build_unpack_items(layout.discrete_states)),
            ("u", _build_unpack_items(layout.inputs)),
            ("p", _build_unpack_items(layout.parameters)),
        ]

        # 打包分类
        pack_categories = [
            ("xdot", _build_pack_items(layout.continuous_tangents)),
            ("xd", _build_pack_items(layout.discrete_states)),
        ]

        # 效应打包
        effect_layout = plan.effect_layout
        _eff = sorted(effect_layout, key=lambda x: x[1]) if effect_layout else []
        effect_items = _build_pack_items(_eff) if _eff else []

        src = render(
            "unpack_pack.jinja2",
            unpack_categories=unpack_categories,
            pack_categories=pack_categories,
            effect_items=effect_items,
            zeros0=self.lowering.zeros("(0,)"),
            concat_parts=self.lowering.concatenate("parts"),
        )
        w(src.rstrip())
        w("")
        w("")

    def _emit_block_functions(
        self,
        w: _Emitter,
        plan: PyCompiledPlan,
        ctx: PyBlockContext,
        *,
        analysis: _PythonPlanAnalysis,
        prune_unused: bool = True,
    ) -> None:
        """生成单个 block 的 phase1 与 phase2 函数。

        使用 `block_functions.jinja2` 模板。

        Args:
            w: 接收每行源码的写出回调。
            plan: 已编译的 Rust plan。
            ctx: 该 block 的上下文，含路径、phase 与执行切片。
        """
        block_path = ctx.block_path
        safe_name = sanitize_identifier(block_path)

        block_prog = plan.block_program(block_path)
        if block_prog is None:
            return

        # 构建 var_env：名称 -> 字典访问表达式
        var_env: dict[str, str] = {}
        state_slices = ctx.state_slice_paths
        dstate_slices = ctx.discrete_state_slice_paths
        param_slices = ctx.param_slice_paths
        for state_path, _start, _size, _shape in state_slices:
            var_env[state_path] = f"x[{state_path!r}]"
        for dstate_path, _start, _size, _shape in dstate_slices:
            var_env[dstate_path] = f"xd[{dstate_path!r}]"
        for param_path, _start, _size, _shape in param_slices:
            var_env[param_path] = f"p[{param_path!r}]"
        active_slices = (
            (
                plan.continuous_slice,
                plan.dynamics_slice,
                plan.constraint_slice,
                plan.transition_slice,
                plan.observation_slice,
            )
            if prune_unused
            else ()
        )
        active_blocks = [
            block
            for execution_slice in active_slices
            for block in execution_slice.blocks
            if block.block_path == block_path
        ]
        live_input_routes = (
            {name for block in active_blocks for name in block.input_routes}
            if prune_unused
            else {name for name, _source_path in ctx.input_routes}
        )
        for port_name, _source_path in ctx.input_routes:
            if port_name in live_input_routes:
                var_env[port_name] = f"u[{port_name!r}]"
        var_env["t"] = "t"

        # 无后缀变体是公开的连续内核。
        # 内部变体只保留 Rust 依赖分析选中的根。
        # 把变体构造放在这里，使模板成为透明的渲染层，
        # 而不是执行语义的第二个来源。
        continuous_selected = (
            [
                block
                for block in plan.continuous_slice.blocks
                if block.block_path == block_path
            ]
            if prune_unused
            else None
        )
        variants: list[tuple[str, list[PyBlockExecutionSlice] | None]] = [
            ("", continuous_selected)
        ]
        for suffix, execution_slices in (
            ("_dynamics", (plan.dynamics_slice,)),
            ("_constraint", (plan.constraint_slice,)),
            ("_start", (plan.start_transition_slice,)),
            ("_final", (plan.end_transition_slice, plan.observation_slice)),
        ):
            selected_suffix_blocks = [
                block
                for execution_slice in execution_slices
                for block in execution_slice.blocks
                if block.block_path == block_path
            ]
            if selected_suffix_blocks and (
                prune_unused or suffix in ("_start", "_final")
            ):
                variants.append((suffix, selected_suffix_blocks))

        rendered_variants: list[_TemplateItem] = []
        block_programs = []
        kernel_names: dict[
            tuple[LoweredExpressionProgram, tuple[tuple[str, int], ...]], str
        ] = {}
        for suffix, selected in variants:
            if selected is not None and not any(
                block.state_outputs
                or block.input_outputs
                or block.dynamics
                or block.next_step
                or block.constraints
                or block.effects
                for block in selected
            ):
                continue
            state_names = (
                set(block_prog.state_outputs)
                if selected is None
                else {name for block in selected for name in block.state_outputs}
            )
            input_names = (
                set(block_prog.input_outputs)
                if selected is None
                else {name for block in selected for name in block.input_outputs}
            )
            dynamics_names = (
                {entry.name for entry in block_prog.dynamics_entries}
                if selected is None
                else {name for block in selected for name in block.dynamics}
            )
            next_names = (
                {entry.name for entry in block_prog.next_step_entries}
                if selected is None
                else {name for block in selected for name in block.next_step}
            )
            constraint_names = (
                {entry.name for entry in block_prog.constraint_entries}
                if selected is None
                else {name for block in selected for name in block.constraints}
            )
            effect_names = (
                set(block_prog.effects)
                if selected is None
                else {name for block in selected for name in block.effects}
            )
            phase1_roots = [
                (name, expression)
                for name, expression in sorted(block_prog.state_outputs.items())
                if name in state_names
            ]
            phase1_program = self.lowering.lower_program(
                phase1_roots,
                var_env,
                program=analysis.expression_program(
                    (block_path, suffix, "phase1"), phase1_roots
                ),
            )
            phase2_roots = [
                (name, expression)
                for name, expression in sorted(block_prog.input_outputs.items())
                if name in input_names
            ]
            phase2_roots.extend(
                (entry.name, entry.expr)
                for entry in block_prog.dynamics_entries
                if entry.name in dynamics_names
            )
            phase2_roots.extend(
                (f"_constrain::{entry.name}", entry.expr)
                for entry in block_prog.constraint_entries
                if entry.name in constraint_names
            )
            phase2_roots.extend(
                (entry.name, entry.expr)
                for entry in block_prog.next_step_entries
                if entry.name in next_names
            )
            phase2_roots.extend(
                (name, expression)
                for name, expression in sorted(block_prog.effects.items())
                if name in effect_names
            )
            phase2_program = self.lowering.lower_program(
                phase2_roots,
                var_env,
                program=analysis.expression_program(
                    (block_path, suffix, "phase2"), phase2_roots
                ),
            )
            for phase, roots in (("phase1", phase1_roots), ("phase2", phase2_roots)):
                if roots:
                    block_programs.append(
                        analysis.expression_program((block_path, suffix, phase), roots)
                    )
            phase_contexts: dict[str, dict[str, object]] = {}
            if self.backend is _PythonBackend.CASADI:
                for phase, roots, lowered in (
                    ("phase1", phase1_roots, phase1_program),
                    ("phase2", phase2_roots, phase2_program),
                ):
                    context = phase_context(roots, var_env)
                    arguments = cast(list[dict[str, object]], context["arguments"])
                    key = (
                        lowered,
                        tuple(
                            (cast(str, a["access"]), cast(int, a["size"]))
                            for a in arguments
                        ),
                    )
                    own_name = f"_block_{safe_name}{suffix}__{phase}"
                    context["initialize"] = key not in kernel_names
                    context["kernel_name"] = kernel_names.setdefault(key, own_name)
                    phase_contexts[phase] = context
            rendered_variants.append(
                {
                    "suffix": suffix,
                    "phase1_program": phase1_program,
                    "phase2_program": phase2_program,
                    "has_phase2": bool(phase2_roots),
                    "phase1_context": phase_contexts.get("phase1", {}),
                    "phase2_context": phase_contexts.get("phase2", {}),
                }
            )

        decision = None
        if self.backend is _PythonBackend.CASADI:
            decision = analysis.casadi_blocks.get(block_path)
            if decision is None:
                decision = choose_block(block_path, block_programs, self.casadi)
                analysis.casadi_blocks[block_path] = decision
        src = render(
            "block_functions.jinja2",
            casadi_mode=None if decision is None else decision.mode,
            block_inline=(
                decision is None
                or decision.mode == "mx"
                or decision.cost is None
                or decision.cost <= 32
            ),
            block_path=block_path,
            safe_name=safe_name,
            function_prefix="block_" + re.sub(r"_+", "_", safe_name).strip("_"),
            variants=rendered_variants,
        )
        w(src.rstrip())
        w("")

    def _emit_jacobian_functions(
        self,
        w: _Emitter,
        plan: PyCompiledPlan,
        query: PyJacobianPlan,
        *,
        analysis: _PythonPlanAnalysis,
        prune_unused: bool = True,
    ) -> None:
        """为每个需要的执行切片生成一个系统导数内核。

        Rust 编译器已经把目标表达式展开到 Block 与子系统边界之外；这里只建立独立的
        微分变量、把该表达式降低为一段局部 SSA 程序，并把结果矩阵作为合成的 Block
        输出暴露出去。

        Args:
            w: 接收每行源码的写出回调。
            plan: 已编译的 Rust plan。
            query: 该 Jacobian 查询，含目标 Block 路径与输入输出表示。
        """
        if self.backend is _PythonBackend.NUMPY:
            return
        selected_suffixes = (
            [""]
            if not prune_unused
            or any(
                block.block_path == query.block_path and "value" in block.input_outputs
                for block in plan.continuous_slice.blocks
            )
            else []
        )
        for suffix, execution_slices in (
            ("_dynamics", (plan.dynamics_slice,)),
            ("_constraint", (plan.constraint_slice,)),
            ("_start", (plan.start_transition_slice,)),
            ("_final", (plan.end_transition_slice, plan.observation_slice)),
        ):
            if (prune_unused or suffix in ("_start", "_final")) and any(
                block.block_path == query.block_path
                for execution_slice in execution_slices
                for block in execution_slice.blocks
            ):
                selected_suffixes.append(suffix)

        wrt_storage_size = prod(query.wrt_shape) if query.wrt_shape else 1
        output_storage_size = prod(query.output_shape) if query.output_shape else 1
        wrt_storage_shape = tuple(query.wrt_shape) if query.wrt_shape else (1,)
        wrt_tangent_size = 3 if query.wrt_manifold == "SO3" else wrt_storage_size
        output_tangent_size = (
            3 if query.output_manifold == "SO3" else output_storage_size
        )
        layout = plan.layout
        if layout is None:
            raise RuntimeError("Compiled plan missing layout metadata")
        state_paths = {path for path, *_rest in layout.continuous_states}
        dstate_paths = {path for path, *_rest in layout.discrete_states}
        parameter_paths = {path for path, *_rest in layout.parameters}
        var_env: dict[str, str] = {}
        for path, local_name in query.leaf_inputs:
            if local_name:
                var_env[path] = f"u[{local_name!r}]"
            elif path in state_paths:
                var_env[path] = f"x[{path!r}]"
            elif path in dstate_paths:
                var_env[path] = f"xd[{path!r}]"
            elif path in parameter_paths:
                var_env[path] = f"p[{path!r}]"
            else:
                raise RuntimeError(
                    f"Jacobian leaf {path!r} has neither a routed input "
                    "nor a vector layout"
                )
        actual_wrt = var_env[query.wrt_path]
        if query.wrt_manifold == "SO3":
            if query.wrt_representation == "Quaternion":
                var_env[query.wrt_path] = (
                    f"_so3_quat_normalize(_so3_quat_multiply({actual_wrt}, "
                    "_so3_quat_exp(_delta)))"
                )
            elif query.wrt_representation == "RotationMatrix":
                var_env[query.wrt_path] = (
                    f"({actual_wrt} @ _so3_matrix_exp(_delta))"
                    if self.backend is not _PythonBackend.CASADI
                    else f"ca.mtimes({actual_wrt}, _so3_matrix_exp(_delta))"
                )
            else:
                raise RuntimeError(
                    f"SO3 query {query.block_path} has no storage representation"
                )
        elif self.backend is _PythonBackend.CASADI:
            var_env[query.wrt_path] = self.lowering.reshape_storage(
                "_diff_flat", repr(wrt_storage_shape)
            )
        else:
            var_env[query.wrt_path] = "_wrt"
        roots = [("target", query.expression)]
        program = self.lowering.lower_program(
            roots,
            var_env,
            program=analysis.expression_program((query.block_path, "", "query"), roots),
        )
        src = render(
            "jacobian_functions.jinja2",
            backend=self.name,
            safe_name=sanitize_identifier(query.block_path),
            block_path=query.block_path,
            suffixes=selected_suffixes,
            assignments=program.assignments,
            target=program.results[0].code,
            actual_wrt=actual_wrt,
            wrt_shape=repr(wrt_storage_shape),
            wrt_storage_size=wrt_storage_size,
            wrt_tangent_size=wrt_tangent_size,
            output_storage_size=output_storage_size,
            output_tangent_size=output_tangent_size,
            output_manifold=query.output_manifold,
            wrt_manifold=query.wrt_manifold,
            output_representation=query.output_representation,
            wrt_representation=query.wrt_representation,
            flatten_target=self.lowering.flatten_storage(program.results[0].code),
            flatten_actual_wrt=self.lowering.flatten_storage(actual_wrt),
            reshape_wrt=self.lowering.reshape_storage(
                "_diff_flat", repr(wrt_storage_shape)
            ),
        )
        w(src.rstrip())
        w("")
        w("")
        w("")

    def _emit_continuous_fn(
        self,
        w: _Emitter,
        plan: PyCompiledPlan,
        contexts: list[PyBlockContext],
        layout: PyVectorLayout,
        *,
        prune_unused: bool = True,
    ) -> None:
        """生成系统级的 continuous_fn 与 constrain_fn。

        两者共用 `system_functions.jinja2`：模板一次输出两个函数，省去把紧密耦合的
        上下文构造拆成两处。

        Args:
            w: 接收每行源码的写出回调。
            plan: 已编译的 Rust plan。
            contexts: 参与系统级调度的全部 block 上下文。
            layout: 编译后的向量布局。
        """
        routing = plan.routing
        if routing is None:
            raise RuntimeError("Compiled plan missing routing metadata")

        continuous_slice = plan.continuous_slice if prune_unused else plan.full_slice
        dynamics_slice = plan.dynamics_slice if prune_unused else plan.full_slice
        start_transition_slice = plan.start_transition_slice
        transition_slice = plan.end_transition_slice
        constraint_slice = plan.constraint_slice if prune_unused else plan.full_slice
        observation_slice = plan.observation_slice
        continuous_by_path = {
            block.block_path: block for block in continuous_slice.blocks
        }
        active_block_paths = {
            block.block_path
            for execution_slice in (
                continuous_slice,
                dynamics_slice,
                transition_slice,
                start_transition_slice,
                constraint_slice,
                observation_slice,
            )
            for block in execution_slice.blocks
        }

        output_routes = list(layout.outputs) if layout else []
        output_route_items = []
        for signal_path, _start, size, shape in sorted(
            output_routes, key=lambda x: x[1]
        ):
            src_path = routing.get_source(signal_path)
            source = f"signal_bus[{src_path!r}]"
            flatten_expr = self.lowering.flatten_output(source, size, list(shape))
            output_route_items.append(
                {
                    "sink": repr(signal_path),
                    "src": repr(src_path),
                    "start": _start,
                    "size": size,
                    "flatten_expr": flatten_expr,
                }
            )

        # 阶段 0：系统输入
        live_input_sources: set[str] = set()
        for ctx in contexts:
            selected = continuous_by_path.get(ctx.block_path)
            if selected is None:
                continue
            live_input_sources.update(
                source_path
                for name, source_path in ctx.input_routes
                if name in selected.input_routes
            )
        layout_input_paths = {path for path, _start, _size, _shape in layout.inputs}
        live_input_sources.update(
            source_path
            for signal_path, _start, _size, _shape in layout.outputs
            if (source_path := routing.get_source(signal_path)) in layout_input_paths
        )
        if prune_unused:
            for execution_slice in (
                constraint_slice,
                transition_slice,
                start_transition_slice,
                observation_slice,
            ):
                for block_slice in execution_slice.blocks:
                    ctx = next(
                        context
                        for context in contexts
                        if context.block_path == block_slice.block_path
                    )
                    live_input_sources.update(
                        source_path
                        for name, source_path in ctx.input_routes
                        if name in block_slice.input_routes
                    )
        else:
            live_input_sources = {
                source_path
                for ctx in contexts
                for _name, source_path in ctx.input_routes
            }
        system_inputs: list[_TemplateItem] = []
        for signal_path, _start, size, _shape in sorted(
            layout.inputs, key=lambda x: x[1]
        ):
            if prune_unused and signal_path not in live_input_sources:
                continue
            system_inputs.append(
                {
                    "path": repr(signal_path),
                    "local": repr(signal_path.rsplit("::", 1)[-1]),
                    "zeros": self.lowering.zeros(f"({size},)"),
                }
            )

        # 阶段 1：block
        phase1_blocks: list[_TemplateItem] = []
        for ctx in contexts:
            selected_continuous = continuous_by_path.get(ctx.block_path)
            if prune_unused and selected_continuous is None:
                continue
            selected_state_names = (
                set(selected_continuous.state_outputs)
                if selected_continuous is not None
                else None
            )
            state_output_items: list[_TemplateItem] = []
            for port_name, output_path in ctx.output_ports:
                if ctx.output_sources.get(port_name) == "state" and (
                    selected_state_names is None or port_name in selected_state_names
                ):
                    state_output_items.append(
                        {
                            "port": repr(port_name),
                            "output_path": repr(output_path),
                        }
                    )
            if state_output_items:
                phase1_blocks.append(
                    {
                        "safe_name": sanitize_identifier(ctx.block_path),
                        "state_outputs": state_output_items,
                    }
                )

        # 内部切片沿用同一调度，但只暴露选定的输出根。
        # 这些映射以路径为键，因为 Rust 已经
        # 解析了子系统代理与依赖闭包。
        dynamics_by_path = {block.block_path: block for block in dynamics_slice.blocks}
        constraint_by_path = {
            block.block_path: block for block in constraint_slice.blocks
        }
        transition_by_path = {
            block.block_path: block for block in transition_slice.blocks
        }
        start_by_path = {
            block.block_path: block for block in start_transition_slice.blocks
        }
        observation_by_path = {
            block.block_path: block for block in observation_slice.blocks
        }
        dynamics_phase1_blocks: list[_TemplateItem] = []
        constraint_phase1_blocks: list[_TemplateItem] = []
        final_phase1_blocks: list[_TemplateItem] = []
        start_phase1_blocks: list[_TemplateItem] = []
        for ctx in contexts:
            for selected_blocks, target in (
                ([start_by_path.get(ctx.block_path)], start_phase1_blocks),
                ([dynamics_by_path.get(ctx.block_path)], dynamics_phase1_blocks),
                ([constraint_by_path.get(ctx.block_path)], constraint_phase1_blocks),
                (
                    [
                        transition_by_path.get(ctx.block_path),
                        observation_by_path.get(ctx.block_path),
                    ],
                    final_phase1_blocks,
                ),
            ):
                selected_names = {
                    name
                    for selected in selected_blocks
                    if selected is not None
                    for name in selected.state_outputs
                }
                if not selected_names:
                    continue
                target.append(
                    {
                        "safe_name": sanitize_identifier(ctx.block_path),
                        "state_outputs": [
                            {"port": repr(name), "output_path": repr(path)}
                            for name, path in ctx.output_ports
                            if name in selected_names
                        ],
                    }
                )

        # 阶段 2：block
        phase2_blocks: list[_TemplateItem] = []
        dynamics_blocks: list[_TemplateItem] = []
        constrain_blocks: list[_TemplateItem] = []
        final_blocks: list[_TemplateItem] = []
        start_blocks: list[_TemplateItem] = []
        input_layout_map: dict[str, tuple[int, int, Sequence[int]]] = {}
        for signal_path, start, size, shape in layout.inputs:
            input_layout_map[signal_path] = (start, size, shape)

        for ctx in contexts:
            block_path = ctx.block_path
            selected_continuous = continuous_by_path.get(block_path)
            if prune_unused and block_path not in active_block_paths:
                continue
            safe_name = sanitize_identifier(block_path)
            all_input_route_items: list[_TemplateItem] = []
            for port_name, source_path in ctx.input_routes:
                src_info = input_layout_map.get(source_path)
                src_size = src_info[1] if src_info else 1
                all_input_route_items.append(
                    {
                        "port": repr(port_name),
                        "source_path": repr(source_path),
                        "zeros": self.lowering.zeros(f"({src_size},)"),
                    }
                )
            input_route_items = (
                [
                    item
                    for item in all_input_route_items
                    if item["port"]
                    in {repr(name) for name in selected_continuous.input_routes}
                ]
                if selected_continuous is not None
                else all_input_route_items
            )
            if prune_unused and selected_continuous is None:
                input_route_items = []

            def routes_for(
                selected_blocks: Sequence[PyBlockExecutionSlice | None],
                *,
                input_routes: list[tuple[str, str]] = ctx.input_routes,
                route_items: list[_TemplateItem] = all_input_route_items,
            ) -> list[_TemplateItem]:
                selected_names = {
                    name
                    for selected in selected_blocks
                    if selected is not None
                    for name in selected.input_routes
                }
                return [
                    item
                    for (name, _source_path), item in zip(
                        input_routes, route_items, strict=True
                    )
                    if name in selected_names
                ]

            all_input_output_items: list[_TemplateItem] = []
            all_input_output_names: list[str] = []
            selected_input_names = (
                set(selected_continuous.input_outputs)
                if selected_continuous is not None
                else (set() if prune_unused else None)
            )
            for port_name, output_path in ctx.output_ports:
                if ctx.output_sources.get(port_name) == "input":
                    all_input_output_names.append(port_name)
                    all_input_output_items.append(
                        {
                            "port": repr(port_name),
                            "output_path": repr(output_path),
                        }
                    )
            input_output_items = [
                item
                for name, item in zip(
                    all_input_output_names, all_input_output_items, strict=True
                )
                if selected_input_names is None or name in selected_input_names
            ]
            selected_dynamics_names = (
                set(selected_continuous.dynamics)
                if selected_continuous is not None
                else (set() if prune_unused else None)
            )
            all_state_port_items = [
                {
                    "port": repr(state_name),
                    "state_path": repr(state_path),
                }
                for state_name, state_path in ctx.state_port_paths
            ]
            state_port_items = [
                item
                for item, (name, _path) in zip(
                    all_state_port_items, ctx.state_port_paths, strict=True
                )
                if selected_dynamics_names is None or name in selected_dynamics_names
            ]
            selected_next_names = (
                set(selected_continuous.next_step)
                if selected_continuous is not None
                else (set() if prune_unused else None)
            )
            all_dstate_port_items = [
                {
                    "port": repr(dstate_name),
                    "dstate_path": repr(dstate_path),
                }
                for dstate_name, dstate_path in ctx.dstate_port_paths
            ]
            dstate_port_items = [
                item
                for item, (name, _path) in zip(
                    all_dstate_port_items, ctx.dstate_port_paths, strict=True
                )
                if selected_next_names is None or name in selected_next_names
            ]
            block_program = plan.block_program(block_path)
            if block_program is None:
                raise RuntimeError(
                    f"Compiled plan is missing block program: {block_path}"
                )
            selected_effect_names = (
                set(selected_continuous.effects)
                if selected_continuous is not None
                else (set() if prune_unused else None)
            )
            effect_named_items = [
                (
                    effect_name,
                    {
                        "name": repr(effect_name),
                        "eff_path": repr(
                            block_program.effect_output_paths[effect_name]
                        ),
                    },
                )
                for effect_name in block_program.effects
                if selected_effect_names is None or effect_name in selected_effect_names
            ]
            effect_items = [item for _name, item in effect_named_items]
            dynamics = block_program.dynamics_entries
            next_step = block_program.next_step_entries
            if (
                input_output_items
                or (selected_dynamics_names is None and dynamics)
                or (selected_next_names is None and next_step)
                or effect_items
                or selected_dynamics_names
                or selected_next_names
            ):
                phase2_blocks.append(
                    {
                        "block_path": block_path,
                        "safe_name": safe_name,
                        "input_routes": input_route_items,
                        "input_outputs": input_output_items,
                        "state_ports": state_port_items,
                        "dstate_ports": dstate_port_items,
                        "effects": effect_items,
                    }
                )

            selected_dynamics = dynamics_by_path.get(block_path)
            if selected_dynamics is not None and (
                selected_dynamics.input_outputs or selected_dynamics.dynamics
            ):
                selected_outputs = set(selected_dynamics.input_outputs)
                selected_states = set(selected_dynamics.dynamics)
                dynamics_blocks.append(
                    {
                        "block_path": block_path,
                        "safe_name": safe_name,
                        "input_routes": routes_for([selected_dynamics]),
                        "input_outputs": [
                            item
                            for name, item in zip(
                                all_input_output_names,
                                all_input_output_items,
                                strict=True,
                            )
                            if name in selected_outputs
                        ],
                        "state_ports": [
                            item
                            for item, (name, _path) in zip(
                                all_state_port_items,
                                ctx.state_port_paths,
                                strict=True,
                            )
                            if name in selected_states
                        ],
                    }
                )

            selected_constraint = constraint_by_path.get(block_path)
            if selected_constraint is not None and (
                selected_constraint.input_outputs or selected_constraint.constraints
            ):
                selected_outputs = set(selected_constraint.input_outputs)
                constrained_names = set(selected_constraint.constraints)
                constrain_blocks.append(
                    {
                        "block_path": block_path,
                        "safe_name": safe_name,
                        # 约束求值按调度顺序重放每个依赖输入的
                        # 输出生产者。这里沿用完整的路由，
                        # 对嵌套子系统内部的来源是必需的；
                        # 它们并不是根 u 布局中的条目。
                        "input_routes": routes_for([selected_constraint]),
                        "input_outputs": [
                            item
                            for name, item in zip(
                                all_input_output_names,
                                all_input_output_items,
                                strict=True,
                            )
                            if name in selected_outputs
                        ],
                        "state_ports": [
                            {
                                "port": repr(f"_constrain::{state_name}"),
                                "state_path": repr(state_path),
                            }
                            for state_name, state_path in ctx.state_port_paths
                            if state_name in constrained_names
                        ],
                        "has_constraints": bool(constrained_names),
                    }
                )

            for selected_group, target in (
                ([start_by_path.get(block_path)], start_blocks),
                (
                    [
                        transition_by_path.get(block_path),
                        observation_by_path.get(block_path),
                    ],
                    final_blocks,
                ),
            ):
                selected_final = [
                    selected for selected in selected_group if selected is not None
                ]
                final_outputs = {
                    name
                    for selected in selected_final
                    for name in selected.input_outputs
                }
                final_next = {
                    name for selected in selected_final for name in selected.next_step
                }
                final_effects = {
                    name for selected in selected_final for name in selected.effects
                }
                if final_outputs or final_next or final_effects:
                    target.append(
                        {
                            "block_path": block_path,
                            "safe_name": safe_name,
                            "input_routes": routes_for(selected_final),
                            "input_outputs": [
                                item
                                for name, item in zip(
                                    all_input_output_names,
                                    all_input_output_items,
                                    strict=True,
                                )
                                if name in final_outputs
                            ],
                            "dstate_ports": [
                                item
                                for item, (name, _path) in zip(
                                    all_dstate_port_items,
                                    ctx.dstate_port_paths,
                                    strict=True,
                                )
                                if name in final_next
                            ],
                            "effects": [
                                item
                                for name, item in effect_named_items
                                if name in final_effects
                            ],
                        }
                    )

        # 用于 constrain 组装的连续状态
        continuous_states: list[_TemplateItem] = []
        constrain_parts: list[str] = []
        for path, start, size, _shape in sorted(
            layout.continuous_states, key=lambda x: x[1]
        ):
            constrain_parts.append(
                self.lowering.flatten_storage(
                    f"constrained_bus.get({path!r}, x_flat[{start}:{start + size}])"
                )
            )
            continuous_states.append(
                {
                    "path": repr(path),
                    "start": start,
                    "size": size,
                }
            )
        constrain_concat_expr = (
            self.lowering.concatenate(f"[{', '.join(constrain_parts)}]")
            if constrain_parts
            else self.lowering.zeros("(0,)")
        )

        src = render(
            "system_functions.jinja2",
            backend=self.name,
            system_inputs=system_inputs,
            phase1_blocks=phase1_blocks,
            dynamics_phase1_blocks=dynamics_phase1_blocks,
            constraint_phase1_blocks=constraint_phase1_blocks,
            final_phase1_blocks=final_phase1_blocks,
            start_phase1_blocks=start_phase1_blocks,
            start_blocks=start_blocks,
            phase2_blocks=phase2_blocks,
            dynamics_blocks=dynamics_blocks,
            constrain_blocks=constrain_blocks,
            final_blocks=final_blocks,
            continuous_states=continuous_states,
            output_routes=output_route_items,
            dynamics_suffix="_dynamics" if prune_unused else "",
            constraint_suffix="_constraint" if prune_unused else "",
            final_suffix="_final",
            zeros_fn=self.lowering.zeros("(size,)"),
            zeros0_fn=self.lowering.zeros("(0,)"),
            cat_fn=self.lowering.concatenate("y_parts"),
            const_cat_fn=constrain_concat_expr,
        )
        w(src.rstrip())
        w("")
        w("")

        w("")

    # =========================================================================
    # discrete_fn emitter（离散函数）
    # =========================================================================

    def _emit_discrete_fn(
        self,
        w: _Emitter,
        integrator: str = "euler",
        so3_segments: list[PyManifoldSegment] | None = None,
        so3_integrator: SO3Integrator = "rkmk",
    ) -> None:
        """生成内联 Butcher 表积分器的 discrete_fn。

        SO3 状态使用所选的几何积分策略，而不在四元数存储与切向量之间做逐元素相加。

        Args:
            w: 接收每行源码的写出回调。
            integrator: 离散积分器名称，默认 `"euler"`。
            so3_segments: SO3 流形段列表，默认 `None` 表示没有。
            so3_integrator: SO3 流形积分方式，默认 `"rkmk"`。
        """
        from ...integrator.tableau import get_tableau

        tableau = get_tableau(integrator)
        if tableau is None:
            raise ValueError(
                f"Unknown integrator '{integrator}'. "
                f"Available: euler, midpoint, heun, rk4, bogacki-shampine, "
                f"dormand-prince_5, dormand-prince_8"
            )

        so3 = so3_segments or []

        # 构建模板上下文：各级 stages
        stages = []
        for i, c_i in enumerate(tableau.c):
            active = tableau.active_weights[i]
            if active:
                deps = [j for j, _ in active]
                stages.append(
                    {
                        "index": i,
                        "c": c_i,
                        "active_weights": active,
                        "deps": deps,
                    }
                )
            else:
                stages.append(
                    {
                        "index": i,
                        "c": c_i,
                        "active_weights": [],
                        "deps": [],
                    }
                )

        # 构建模板上下文：active_b
        active_b = list(tableau.active_b)

        src = render(
            "discrete_fn.jinja2",
            integrator_name=tableau.name,
            stages=stages,
            active_b=active_b,
            has_so3=bool(so3),
            so3_integrator=so3_integrator,
            backend=self.name,
            alias=self.lowering.alias,
            norm_fn=self.lowering.norm_function,
            array_fn=self.lowering.array_function,
            concat_fn=self.lowering.concatenate_function,
            where_fn=self.lowering.where_function,
            cross_fn="cross",
            sin_fn="sin",
            cos_fn="cos",
        )

        # 去掉行尾空白并补一个空行
        w(src.rstrip())
        w("")

    # =========================================================================
    # SO3 辅助函数（内联进生成的模块）
    # =========================================================================

    def _emit_so3_helpers(
        self,
        w: _Emitter,
        so3_segments: list[PyManifoldSegment],
        total_nx: int = 0,
        *,
        so3_integrator: SO3Integrator = "rkmk",
        force_quaternion_exp: bool = False,
        force_matrix_exp: bool = False,
    ) -> None:
        """用 Jinja2 模板生成模块级 SO3 数学辅助函数。

        后端 API 差异（`norm_2` 与 `linalg.norm`、行主序 reshape、符号条件）来自
        所选的降低器。该函数还会为含四元数或旋转矩阵存储的扁平状态向量生成所选的
        分段 SO3 求和辅助函数。

        Args:
            w: 接收每行源码的写出回调。
            so3_segments: 布局中的 SO3 流形段。
            total_nx: 连续状态总数，默认 0。
            so3_integrator: SO3 流形积分方式，默认 `"rkmk"`。
            force_quaternion_exp: 是否强制使用四元数指数映射，默认 `False`。
            force_matrix_exp: 是否强制使用旋转矩阵指数映射，默认 `False`。
        """
        # SO3 数学辅助函数（quat_normalize、quat_multiply、exp、dexp_inv）
        quat_multiply_expr = self.lowering.array_from_scalars(
            [
                "w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2",
                "w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2",
                "w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2",
                "w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2",
            ]
        )
        so3_exp_expr = self.lowering.array_from_scalars(
            [
                "cos_half",
                "sinc_half * phi[0]",
                "sinc_half * phi[1]",
                "sinc_half * phi[2]",
            ]
        )
        tangent_quat_expr = self.lowering.array_from_scalars(
            ["0.0", "phi[0]", "phi[1]", "phi[2]"]
        )
        has_quaternion = any(
            segment.representation == "Quaternion" for segment in so3_segments
        )
        has_rotation_matrix = any(
            segment.representation == "RotationMatrix" for segment in so3_segments
        )
        skew_expr = self.lowering.reshape_storage(
            self.lowering.array_from_scalars(
                [
                    "0.0",
                    "-phi[2]",
                    "phi[1]",
                    "phi[2]",
                    "0.0",
                    "-phi[0]",
                    "-phi[1]",
                    "phi[0]",
                    "0.0",
                ]
            ),
            "(3, 3)",
        )
        matrix_identity_expr = self.lowering.literal(
            [
                [1.0, 0.0, 0.0],
                [0.0, 1.0, 0.0],
                [0.0, 0.0, 1.0],
            ]
        )
        matrix_columns_expr = self.lowering.concatenate(
            "["
            + ", ".join(
                self.lowering.reshape_storage(column, "(3, 1)")
                for column in ("c0", "c1", "c2")
            )
            + "]",
            axis=1,
        )
        src = render(
            "so3_helpers.jinja2",
            alias=self.lowering.alias,
            norm_fn=self.lowering.norm_function,
            where_fn=self.lowering.where_function,
            cross_fn="cross",
            sin_fn="sin",
            cos_fn="cos",
            quat_multiply_expr=quat_multiply_expr,
            tangent_quat_expr=tangent_quat_expr,
            so3_exp_expr=so3_exp_expr,
            skew_expr=skew_expr,
            matrix_identity_expr=matrix_identity_expr,
            matrix_columns_expr=matrix_columns_expr,
            has_quaternion=has_quaternion,
            has_rotation_matrix=has_rotation_matrix,
            emit_quaternion_tangent=has_quaternion and so3_integrator == "projected",
            emit_quaternion_exp=(has_quaternion and so3_integrator == "rkmk")
            or force_quaternion_exp,
            emit_matrix_exp=(has_rotation_matrix and so3_integrator == "rkmk")
            or force_matrix_exp,
            emit_matrix_projection=has_rotation_matrix
            and so3_integrator == "projected",
            emit_skew=force_quaternion_exp,
        )
        w(src)

        w("")

        # 为感知 SO3 的 x + k*dt 辅助函数构建共用的分段。
        if so3_segments:
            sorted_segments = sorted(
                so3_segments, key=lambda segment: segment.storage_start
            )

            # 构建覆盖整个 x 向量 [0, total_nx) 的分段。
            # 每个分段同时携带 x 区间与 k_dt 区间；对欧氏尾部两者并不同步：
            # x 游标 ≠ k_dt 游标，因为 SO3 存储占用 4 或 9 个 x 元素，
            # 却只对应 3 个切空间元素。
            segments = []
            x_cursor = 0
            kdt_cursor = 0
            for i, segment in enumerate(sorted_segments):
                ss = segment.storage_start
                se = segment.storage_end
                ts = segment.tangent_start
                te = segment.tangent_end
                # SO3 之前的欧氏分段：x 与 k_dt 偏移相同
                if x_cursor < ss:
                    size = ss - x_cursor
                    segments.append(
                        {
                            "kind": "euclidean",
                            "x_start": x_cursor,
                            "x_end": ss,
                            "kdt_start": kdt_cursor,
                            "kdt_end": kdt_cursor + size,
                        }
                    )
                    kdt_cursor += size
                # SO3 分段：存储取决于具体表示，切空间元素为 3 个
                segments.append(
                    {
                        "kind": "so3",
                        "index": i,
                        "ss": ss,
                        "se": se,
                        "ts": ts,
                        "te": te,
                        "representation": segment.representation,
                        "matrix_reshape_expr": self.lowering.reshape_storage(
                            f"x[{ss}:{se}]", "(3, 3)"
                        ),
                        "matrix_flatten_expr": self.lowering.flatten_storage(
                            f"R_new_{i}"
                        ),
                    }
                )
                x_cursor = se
                kdt_cursor = te
            # 最后一个 SO3 之后的欧氏尾部：x_cursor ≠ kdt_cursor
            if x_cursor < total_nx:
                size = total_nx - x_cursor
                segments.append(
                    {
                        "kind": "euclidean",
                        "x_start": x_cursor,
                        "x_end": total_nx,
                        "kdt_start": kdt_cursor,
                        "kdt_end": kdt_cursor + size,
                    }
                )
            if so3_integrator == "projected":
                projected_src = render(
                    "so3_projected_sum.jinja2",
                    segments=segments,
                    concat_fn=self.lowering.concatenate("parts"),
                )
                w(projected_src)
            else:
                rkmk_src = render(
                    "so3_rkmk_sum.jinja2",
                    segments=segments,
                    concat_fn=self.lowering.concatenate("parts"),
                )
                w(rkmk_src)
            w("")


__all__: list[str] = []
