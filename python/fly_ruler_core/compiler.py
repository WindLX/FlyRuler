"""
FlyRuler 编译器模块
==================

将 ``SystemIR`` 编译为可执行的数学函数（闭包）。

编译流程
--------
1. ``PyCompiler.compile_from_builder()`` 在 Rust 侧完成全部分析
2. Python 端直接消费 Rust 返回的 typed plan，生成 runtime 闭包
3. 生成约束闭包 → 包裹积分器 → 生成离散步进闭包

核心类型
--------
- ``Compiler`` — 编译入口，只接受 ``PyIrBuilder``
- ``CompiledModel`` — 编译产物，包含 continuous_fn, discrete_fn, constrain_fn 和变量空间
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Callable, Generic, Mapping, Type, TypeAlias

from ._core import (
    PyCompiledPlan,
    PyCompiler,
    PyIrBuilder,
    raise_missing_derivative_error,
    raise_missing_next_state_error,
    raise_missing_output_error,
)
from .core import MathBackend, Symbol, SymbolGroup
from .core.runtime.evaluator import (
    EvalContext,
    block_env,
    eval_constraints,
    eval_dynamics,
    eval_effects,
    eval_next_step,
    eval_outputs,
)
from .core.runtime.variable import VariableRef, VariableSpace
from .integrator import Integrator

if TYPE_CHECKING:
    from ._core import (
        PyBlockContext,
        PyBlockProgram,
        PyConnectionPlan,
        PyProbeMapping,
        PySlicePlan,
        PyVariableSpacePlan,
        PyVectorLayout,
    )

# === 类型别名 ===

# 连续/离散步进函数签名: (t, x, xd, u, p) -> (x_next/dot, xd_next, y, monitor)
StepFnType: TypeAlias = Callable[
    [Symbol, Symbol, Symbol, Symbol, Symbol],
    tuple[Symbol, Symbol, Symbol, Symbol],
]


def _reshape(
    backend: Type[MathBackend[Symbol]],
    flat: Symbol,
    shape: list[int],
) -> Symbol:
    """辅助函数：将平坦向量重塑为指定形状"""
    if len(shape) > 1 or (len(shape) == 1 and shape[0] > 1):
        return backend.reshape(flat, tuple(shape))
    else:
        return flat


def _to_backend_value(
    backend: Type[MathBackend[Symbol]],
    value: Any,
) -> Symbol:
    """Convert a Python value into a backend value."""
    shape = getattr(value, "shape", None)
    if shape is not None and len(shape) > 1:
        return backend.matrix(value)
    if (
        isinstance(value, list | tuple)
        and len(value) > 0
        and isinstance(value[0], list | tuple)
    ):
        return backend.matrix(value)
    return backend.vector(value)


# =========================================================
# CompiledModel
# =========================================================


@dataclass
class CompiledModel(Generic[Symbol]):
    """
    编译产物容器。

    包含用于执行仿真的函数和用于解析数据的布局信息。
    """

    # 三个核心函数
    continuous_fn: StepFnType[Symbol]
    discrete_fn: StepFnType[Symbol]
    constrain_fn: Callable[[Symbol, Symbol, Symbol, Symbol, Symbol], Symbol]

    # 内部 Rust 编译产物引用
    _plan: PyCompiledPlan

    # 基本信息
    dt: float
    backend: Type[MathBackend[Symbol]]

    # 用户变量接口
    x: VariableSpace[Symbol] = field(init=False)
    xdot: VariableSpace[Symbol] = field(init=False)
    xd: VariableSpace[Symbol] = field(init=False)
    u: VariableSpace[Symbol] = field(init=False)
    p: VariableSpace[Symbol] = field(init=False)
    y: VariableSpace[Symbol] = field(init=False)

    def __post_init__(self) -> None:
        """Build VariableSpace instances from Rust-owned execution metadata."""
        if self._plan.continuous_states_plan is None:
            raise RuntimeError("Compiled plan has no execution plan")
        self.x = self._variable_space_from_plan("x", self._plan.x_plan)
        self.xdot = self._variable_space_from_plan("xdot", self._plan.xdot_plan)
        self.xd = self._variable_space_from_plan("xd", self._plan.xd_plan)
        self.u = self._variable_space_from_plan("u", self._plan.u_plan)
        self.p = self._variable_space_from_plan("p", self._plan.p_plan)
        self.y = self._variable_space_from_plan("y", self._plan.y_plan)

    def _variable_space_from_plan(
        self,
        kind: str,
        plan: PyVariableSpacePlan | None,
    ) -> VariableSpace[Symbol]:
        """Build a VariableSpace from a Rust-owned VariableSpacePlan."""
        if plan is None:
            raise RuntimeError(f"Compiled plan missing variable plan for '{kind}'")
        refs = [
            VariableRef(
                name=ref.name,
                path=ref.path,
                kind=ref.kind,
                dim=tuple(ref.dim),
                unit=ref.unit,
                description=ref.description,
                default_value=ref.default_value,
                port=None,
            )
            for ref in plan.refs
        ]

        build_fn = getattr(self, f"build_{kind}", None)
        read_fn = getattr(self, f"get_{kind}", None)

        return VariableSpace(
            kind=kind,
            refs=refs,
            build_fn=build_fn,
            read_fn=read_fn,
        )

    # =========================================================
    # 辅助方法: 平坦向量 <-> 结构化 SymbolGroup 转换
    # =========================================================

    def _unflatten_with_plan(
        self,
        plan: PySlicePlan,
        flat: Symbol,
    ) -> SymbolGroup[Symbol]:
        """使用切片计划解包平坦向量，恢复原始形状"""
        result: SymbolGroup[Symbol] = SymbolGroup()
        for start, size, shape, key in plan:
            sliced = flat[start : start + size]
            result[key] = _reshape(self.backend, sliced, shape)
        return result

    def _flatten_with_plan(
        self,
        plan: PySlicePlan,
        data: SymbolGroup[Symbol],
        defaults: Mapping[str, Any] | None = None,
    ) -> Symbol:
        """使用切片计划打包为平坦向量"""
        return self._flatten_plan(self.backend, plan, data, defaults)

    @staticmethod
    def _flatten_plan(
        backend: Type[MathBackend[Symbol]],
        plan: PySlicePlan,
        data: SymbolGroup[Symbol],
        defaults: Mapping[str, Any] | None = None,
    ) -> Symbol:
        """使用切片计划打包为平坦向量"""
        total_size = plan.total_size
        if total_size == 0:
            return backend.zeros((0,))

        parts = []
        for _, size, _, key in plan:
            if key in data:
                parts.append(backend.flatten(data[key]))
            elif defaults is not None and key in defaults:
                parts.append(backend.flatten(_to_backend_value(backend, defaults[key])))
            else:
                parts.append(backend.zeros((size,)))

        if not parts:
            return backend.zeros((total_size,))
        return backend.concatenate(parts, axis=0)

    @property
    def x_keys(self) -> list[str]:
        """连续状态变量的路径列表"""
        plan = self._plan.continuous_states_plan
        return [] if plan is None else plan.keys

    def build_x(
        self, symbols: dict[str, Symbol] | None = None, **kwargs: Symbol
    ) -> Symbol:
        """根据 SymbolGroup 构建连续状态扁平向量"""
        plan = self._plan.continuous_states_plan
        if plan is None:
            raise RuntimeError("Compiled plan missing continuous_states_plan")
        return self._flatten_with_plan(plan, SymbolGroup(symbols, **kwargs))

    def get_x(self, x_flat: Symbol) -> SymbolGroup[Symbol]:
        """根据扁平向量还原连续状态 SymbolGroup"""
        plan = self._plan.continuous_states_plan
        if plan is None:
            raise RuntimeError("Compiled plan missing continuous_states_plan")
        return self._unflatten_with_plan(plan, x_flat)

    @property
    def xdot_keys(self) -> list[str]:
        """连续状态切空间速度变量的路径列表"""
        plan = self._plan.continuous_tangents_plan
        return [] if plan is None else plan.keys

    def build_xdot(
        self, symbols: dict[str, Symbol] | None = None, **kwargs: Symbol
    ) -> Symbol:
        """根据 SymbolGroup 构建连续状态切空间速度扁平向量"""
        plan = self._plan.continuous_tangents_plan
        if plan is None:
            raise RuntimeError("Compiled plan missing continuous_tangents_plan")
        return self._flatten_with_plan(plan, SymbolGroup(symbols, **kwargs))

    def get_xdot(self, xdot_flat: Symbol) -> SymbolGroup[Symbol]:
        """根据扁平向量还原连续状态切空间速度 SymbolGroup"""
        plan = self._plan.continuous_tangents_plan
        if plan is None:
            raise RuntimeError("Compiled plan missing continuous_tangents_plan")
        return self._unflatten_with_plan(plan, xdot_flat)

    @property
    def xd_keys(self) -> list[str]:
        """离散状态变量的路径列表"""
        plan = self._plan.discrete_states_plan
        return [] if plan is None else plan.keys

    def build_xd(
        self, symbols: dict[str, Symbol] | None = None, **kwargs: Symbol
    ) -> Symbol:
        """根据 SymbolGroup 构建离散状态扁平向量"""
        plan = self._plan.discrete_states_plan
        if plan is None:
            raise RuntimeError("Compiled plan missing discrete_states_plan")
        return self._flatten_with_plan(plan, SymbolGroup(symbols, **kwargs))

    def get_xd(self, xd_flat: Symbol) -> SymbolGroup[Symbol]:
        """根据扁平向量还原离散状态 SymbolGroup"""
        plan = self._plan.discrete_states_plan
        if plan is None:
            raise RuntimeError("Compiled plan missing discrete_states_plan")
        return self._unflatten_with_plan(plan, xd_flat)

    @property
    def u_keys(self) -> list[str]:
        """输入变量的路径列表"""
        plan = self._plan.inputs_plan
        return [] if plan is None else plan.keys

    def build_u(
        self, symbols: dict[str, Symbol] | None = None, **kwargs: Symbol
    ) -> Symbol:
        """根据 SymbolGroup 构建输入扁平向量"""
        plan = self._plan.inputs_plan
        if plan is None:
            raise RuntimeError("Compiled plan missing inputs_plan")
        return self._flatten_with_plan(plan, SymbolGroup(symbols, **kwargs))

    def get_u(self, u_flat: Symbol) -> SymbolGroup[Symbol]:
        """根据扁平向量还原输入 SymbolGroup"""
        plan = self._plan.inputs_plan
        if plan is None:
            raise RuntimeError("Compiled plan missing inputs_plan")
        return self._unflatten_with_plan(plan, u_flat)

    @property
    def p_keys(self) -> list[str]:
        """参数变量的路径列表"""
        plan = self._plan.parameters_plan
        return [] if plan is None else plan.keys

    def build_p(
        self, symbols: dict[str, Symbol] | None = None, **kwargs: Symbol
    ) -> Symbol:
        """根据 SymbolGroup 构建参数扁平向量"""
        plan = self._plan.parameters_plan
        if plan is None:
            raise RuntimeError("Compiled plan missing parameters_plan")
        return self._flatten_with_plan(
            plan,
            SymbolGroup(symbols, **kwargs),
            self._plan.param_defaults,
        )

    def get_p(self, p_flat: Symbol) -> SymbolGroup[Symbol]:
        """根据扁平向量还原参数 SymbolGroup"""
        plan = self._plan.parameters_plan
        if plan is None:
            raise RuntimeError("Compiled plan missing parameters_plan")
        return self._unflatten_with_plan(plan, p_flat)

    @property
    def y_keys(self) -> list[str]:
        """输出变量的路径列表"""
        plan = self._plan.outputs_plan
        return [] if plan is None else plan.keys

    def get_y(self, y_flat: Symbol) -> SymbolGroup[Symbol]:
        """根据扁平向量还原输出 SymbolGroup"""
        plan = self._plan.outputs_plan
        if plan is None:
            raise RuntimeError("Compiled plan missing outputs_plan")
        return self._unflatten_with_plan(plan, y_flat)

    @property
    def probe_keys(self) -> list[str]:
        """监控探针的路径列表"""
        return self._plan.probe_layout.paths

    def get_monitor(self, mon_flat: Symbol) -> SymbolGroup[Symbol]:
        """根据扁平向量还原监控探针 SymbolGroup"""
        result: SymbolGroup[Symbol] = SymbolGroup()
        for path, start, size, shape in self._plan.probe_layout:
            sliced = mon_flat[start : start + size]
            result[path] = _reshape(self.backend, sliced, shape)
        return result

    @property
    def param_defaults(self) -> dict[str, Any]:
        """参数默认值（兼容属性）。"""
        return self._plan.param_defaults

    def dump(self) -> dict[str, Any]:
        """调试用：导出编译模型的关键信息"""
        return {
            "dt": self.dt,
            "backend": self.backend.__name__,
            "dimensions": self._plan.layout.dimensions.dump(),
            "execution_order": list(self._plan.execution_order),
            "probe_layout": self._plan.probe_layout.dump(),
        }


# =========================================================
# Compiler
# =========================================================


@dataclass
class CompilerSpec(Generic[Symbol]):
    """编译器规范"""

    integrator_cls: Type[Integrator[Symbol]]
    dt: float


class Compiler(Generic[Symbol]):
    """
    FlyRuler 编译器。

    将 ``SystemIR`` 转换为可执行的数学函数。
    使用 Rust 端的拓扑分析来确定执行顺序和布局。

    Usage::

        model = Compiler(
            CompilerSpec(integrator_cls=EulerIntegrator, dt=0.01)
        ).compile(builder)
    """

    def __init__(self, spec: CompilerSpec[Symbol]):
        self.spec = spec

    def compile(
        self,
        source: PyIrBuilder,
        backend: Type[MathBackend[Symbol]],
    ) -> CompiledModel[Symbol]:
        """
        执行编译流程。

        Parameters
        ----------
        source : PyIrBuilder
            由 ``@fr.system`` 构造的 Rust-backed builder.
        backend : Type[MathBackend[Symbol]]
            数学后端类。

        Returns
        -------
        CompiledModel
            编译产物，包含可执行的仿真函数。
        """
        plan = PyCompiler.compile_from_builder(source)
        if plan.has_errors:
            diags = plan.diagnostics_list
            raise RuntimeError(f"Compilation failed with errors: {diags}")

        # Get block programs as dict[block_path, PyBlockProgram]
        block_programs = plan.block_programs

        # Generate continuous function
        continuous_fn = self._generate_continuous_function(
            backend,
            plan,
            block_programs,
        )

        # Generate constraint function
        constrain_fn = self._generate_constraint_function(
            backend,
            plan,
            block_programs,
        )

        # Create integrator and generate discrete function
        integrator_cls = self.spec.integrator_cls
        dt = self.spec.dt
        manifold_indices_dict = plan.layout.manifold_indices_plan
        integrator = integrator_cls(backend, dt, manifold_indices_dict)

        discrete_fn = self._generate_discrete_function(
            continuous_fn, integrator, constrain_fn
        )

        return CompiledModel(
            continuous_fn=continuous_fn,
            discrete_fn=discrete_fn,
            constrain_fn=constrain_fn,
            _plan=plan,
            dt=dt,
            backend=backend,
        )

    @staticmethod
    def _generate_continuous_function(
        backend: Type[MathBackend[Symbol]],
        plan: PyCompiledPlan,
        block_programs: dict[str, PyBlockProgram],
    ) -> StepFnType[Symbol]:
        """生成连续动力学闭包函数（两阶段执行）"""
        contexts: list[PyBlockContext] = plan.contexts
        layout: PyVectorLayout | None = plan.layout
        routing: PyConnectionPlan | None = plan.routing
        probe_layout: PyProbeMapping = plan.probe_layout
        if layout is None or routing is None:
            raise RuntimeError("Compiled plan is missing layout or routing metadata")
        eval_context = EvalContext()

        def step(
            t: Symbol,
            x_flat: Symbol,
            xd_flat: Symbol,
            u_flat: Symbol,
            p_flat: Symbol,
        ) -> tuple[Symbol, Symbol, Symbol, Symbol]:
            # Phase 0: 初始化信号总线，注入系统输入（path-keyed）
            signal_bus: dict[str, Symbol] = {}
            for signal_path, start, size, shape in layout.inputs:
                sliced = u_flat[start : start + size]
                signal_bus[signal_path] = _reshape(backend, sliced, shape)

            # Phase 1: 恢复所有 state-dependent 输出（任意顺序，不依赖拓扑）
            for ctx in contexts:
                block_path = ctx.block_path

                # 解包状态
                blk_x: SymbolGroup[Symbol] = SymbolGroup()
                for state_name, start, size, shape in ctx.state_slices:
                    sliced = x_flat[start : start + size]
                    blk_x[state_name] = _reshape(backend, sliced, shape)

                blk_xd: SymbolGroup[Symbol] = SymbolGroup()
                for dstate_name, start, size, shape in ctx.discrete_state_slices:
                    sliced = xd_flat[start : start + size]
                    blk_xd[dstate_name] = _reshape(backend, sliced, shape)

                blk_p: SymbolGroup[Symbol] = SymbolGroup()
                for param_name, start, size, shape in ctx.param_slices:
                    sliced = p_flat[start : start + size]
                    blk_p[param_name] = _reshape(backend, sliced, shape)

                # 1. state_dep 输出
                env = block_env(ctx, t, x=blk_x, xd=blk_xd, p=blk_p)
                block_prog_p1 = block_programs.get(block_path)
                if block_prog_p1 is None:
                    raise RuntimeError(
                        f"Missing block program for '{ctx.block_path}' during phase 1"
                    )
                user_y_state = eval_outputs(backend, block_prog_p1, env, eval_context)
                for port_name, output_path in ctx.output_ports:
                    if (
                        ctx.output_sources.get(port_name) == "state"
                        and port_name in user_y_state
                    ):
                        signal_bus[output_path] = user_y_state[port_name]

            # Phase 2: 计算 input-dep 输出 + derivatives（拓扑顺序）
            x_dot_bus: dict[str, Symbol] = {}
            xd_next_bus: dict[str, Symbol] = {}
            monitor_collection: dict[str, Symbol] = {}

            for ctx in contexts:
                block_path = ctx.block_path

                # 2.1 收集输入（signal_bus 已包含 state_dep outputs）
                blk_u: SymbolGroup[Symbol] = SymbolGroup()
                for port_name, source_path in ctx.input_routes:
                    blk_u[port_name] = signal_bus[source_path]

                # 2.2 解包状态
                blk_x = SymbolGroup()
                for state_name, start, size, shape in ctx.state_slices:
                    sliced = x_flat[start : start + size]
                    blk_x[state_name] = _reshape(backend, sliced, shape)

                blk_xd = SymbolGroup()
                for dstate_name, start, size, shape in ctx.discrete_state_slices:
                    sliced = xd_flat[start : start + size]
                    blk_xd[dstate_name] = _reshape(backend, sliced, shape)

                blk_p = SymbolGroup()
                for param_name, start, size, shape in ctx.param_slices:
                    sliced = p_flat[start : start + size]
                    blk_p[param_name] = _reshape(backend, sliced, shape)

                env = block_env(
                    ctx,
                    t,
                    x=blk_x,
                    xd=blk_xd,
                    u=blk_u,
                    p=blk_p,
                )

                # 2.3 计算 input-dependent 输出
                block_prog_p2 = block_programs.get(block_path)
                if block_prog_p2 is None:
                    raise RuntimeError(
                        f"Missing block program for '{ctx.block_path}' during phase 2"
                    )
                user_y_input = eval_outputs(backend, block_prog_p2, env, eval_context)
                for port_name, output_path in ctx.output_ports:
                    if ctx.output_sources.get(port_name) == "input":
                        if port_name not in user_y_input:
                            raise_missing_output_error(ctx.block_path, port_name)
                        signal_bus[output_path] = user_y_input[port_name]

                # 2.4 计算 derivatives
                block_prog_dyn = block_programs.get(block_path)
                if block_prog_dyn is None:
                    raise RuntimeError(
                        f"Missing block program for '{ctx.block_path}' during dynamics"
                    )
                x_dot = eval_dynamics(backend, block_prog_dyn, env, eval_context)
                for state_name, state_path in ctx.state_port_paths:
                    if state_name in x_dot:
                        x_dot_bus[state_path] = x_dot[state_name]
                    else:
                        raise_missing_derivative_error(ctx.block_path, state_name)

                # 2.5 计算离散状态下一步
                xd_next = eval_next_step(backend, block_prog_dyn, env, eval_context)
                for dstate_name, dstate_path in ctx.dstate_port_paths:
                    if dstate_name in xd_next:
                        xd_next_bus[dstate_path] = xd_next[dstate_name]
                    else:
                        raise_missing_next_state_error(ctx.block_path, dstate_name)

                # 2.6 收集探针
                for probe_name, val in eval_effects(
                    backend, block_prog_dyn, env, eval_context
                ).items():
                    monitor_collection[f"{ctx.block_path}::{probe_name}"] = val

            # 3. 组装结果
            # x_dot
            x_dot_parts = []
            for signal_path, _start, _size, _shape in sorted(
                layout.continuous_tangents, key=lambda x: x[1]
            ):
                val = x_dot_bus.get(signal_path)
                if val is not None:
                    x_dot_parts.append(backend.flatten(val))
                else:
                    size = layout.continuous_tangents.get_size(signal_path) or 0
                    x_dot_parts.append(backend.zeros((size,)))
            x_dot_flat = (
                backend.concatenate(x_dot_parts, axis=0)
                if x_dot_parts
                else backend.zeros((0,))
            )

            # xd_next
            xd_next_parts = []
            for signal_path, _start, _size, _shape in sorted(
                layout.discrete_states, key=lambda x: x[1]
            ):
                val = xd_next_bus.get(signal_path)
                if val is not None:
                    xd_next_parts.append(backend.flatten(val))
                else:
                    size = layout.discrete_states.get_size(signal_path) or 0
                    xd_next_parts.append(backend.zeros((size,)))
            xd_next_flat = (
                backend.concatenate(xd_next_parts, axis=0)
                if xd_next_parts
                else backend.zeros((0,))
            )

            # y (outputs)
            y_parts: list[Symbol] = []
            for signal_path, _start, _size, _shape in sorted(
                layout.outputs, key=lambda x: x[1]
            ):
                maybe_src = routing.get_source(signal_path)
                if maybe_src is None or maybe_src not in signal_bus:
                    continue
                signal_val = signal_bus[maybe_src]
                y_parts.append(backend.flatten(signal_val))
            y_flat = (
                backend.concatenate(y_parts, axis=0) if y_parts else backend.zeros((0,))
            )

            # monitor (probes)
            mon_parts = []
            for path, _start, _size, _shape in probe_layout:
                val = monitor_collection.get(path)
                if val is not None:
                    mon_parts.append(backend.flatten(val))
                else:
                    start = probe_layout.get_start(path) or 0
                    size = probe_layout.get_size(path) or 0
                    mon_parts.append(backend.zeros((size,)))
            monitor_flat = (
                backend.concatenate(mon_parts, axis=0)
                if mon_parts
                else backend.zeros((0,))
            )

            return x_dot_flat, xd_next_flat, y_flat, monitor_flat

        return step

    @staticmethod
    def _generate_constraint_function(
        backend: Type[MathBackend[Symbol]],
        plan: PyCompiledPlan,
        block_programs: dict[str, PyBlockProgram],
    ) -> Callable[[Symbol, Symbol, Symbol, Symbol, Symbol], Symbol]:
        """生成积分后状态约束闭包函数"""
        contexts: list[PyBlockContext] = plan.contexts
        layout: PyVectorLayout | None = plan.layout
        if layout is None:
            raise RuntimeError("Compiled plan is missing layout metadata")
        eval_context = EvalContext()
        # 编译期预计算：系统输入 path -> (start, size, shape)
        input_layout_map: dict[str, tuple[int, int, list[int]]] = {}
        for signal_path, start, size, shape in layout.inputs:
            input_layout_map[signal_path] = (start, size, shape)
        # 编译期预计算：每个 block 的输入名 -> u_flat 切片
        ctx_input_maps: list[dict[str, tuple[int, int, list[int]]]] = []
        for ctx in contexts:
            mapping: dict[str, tuple[int, int, list[int]]] = {}
            for port_name, source_path in ctx.input_routes:
                if source_path in input_layout_map:
                    mapping[port_name] = input_layout_map[source_path]
            ctx_input_maps.append(mapping)

        def constrain_fn(
            t: Symbol,
            x_flat: Symbol,
            xd_flat: Symbol,
            u_flat: Symbol,
            p_flat: Symbol,
        ) -> Symbol:
            constrained_bus: dict[str, Symbol] = {}

            for i, ctx in enumerate(contexts):
                block_path = ctx.block_path

                # 解包系统级输入
                blk_u: SymbolGroup[Symbol] = SymbolGroup()
                input_map = ctx_input_maps[i]
                for port_name, (start, size, shape) in input_map.items():
                    sliced = u_flat[start : start + size]
                    blk_u[port_name] = _reshape(backend, sliced, shape)

                # 解包连续状态
                blk_x: SymbolGroup[Symbol] = SymbolGroup()
                for state_name, start, size, shape in ctx.state_slices:
                    sliced = x_flat[start : start + size]
                    blk_x[state_name] = _reshape(backend, sliced, shape)

                # 解包离散状态
                blk_xd: SymbolGroup[Symbol] = SymbolGroup()
                for dstate_name, start, size, shape in ctx.discrete_state_slices:
                    sliced = xd_flat[start : start + size]
                    blk_xd[dstate_name] = _reshape(backend, sliced, shape)

                # 解包参数
                blk_p: SymbolGroup[Symbol] = SymbolGroup()
                for param_name, start, size, shape in ctx.param_slices:
                    sliced = p_flat[start : start + size]
                    blk_p[param_name] = _reshape(backend, sliced, shape)

                env = block_env(
                    ctx,
                    t,
                    x=blk_x,
                    xd=blk_xd,
                    u=blk_u,
                    p=blk_p,
                )
                block_program = block_programs.get(block_path)
                if block_program is None:
                    raise RuntimeError(
                        "Missing block program for "
                        f"'{ctx.block_path}' during constraints"
                    )
                blk_x_constrained = eval_constraints(
                    backend, block_program, env, blk_x, eval_context
                )
                for state_name, state_path in ctx.state_port_paths:
                    if state_name in blk_x_constrained:
                        constrained_bus[state_path] = blk_x_constrained[state_name]

            # 按 layout 组装结果：有约束用约束值，无约束保持原值
            parts: list[Symbol] = []
            for signal_path, start, _size, _shape in sorted(
                layout.continuous_states, key=lambda x: x[1]
            ):
                if signal_path in constrained_bus:
                    parts.append(backend.flatten(constrained_bus[signal_path]))
                else:
                    size = layout.continuous_states.get_size(signal_path) or 0
                    parts.append(x_flat[start : start + size])
            if not parts:
                return backend.zeros((0,))
            return backend.concatenate(parts, axis=0)

        return constrain_fn

    @staticmethod
    def _generate_discrete_function(
        continuous_fn: StepFnType[Symbol],
        integrator: Integrator[Symbol],
        constrain_fn: Callable[[Symbol, Symbol, Symbol, Symbol, Symbol], Symbol],
    ) -> StepFnType[Symbol]:
        """基于连续函数和积分器生成离散步进函数"""

        def discrete_step(
            t: Symbol,
            x: Symbol,
            xd: Symbol,
            u: Symbol,
            p: Symbol,
        ) -> tuple[Symbol, Symbol, Symbol, Symbol]:
            # ODE 适配器
            def ode_adapter(t_inner: Symbol, x_inner: Symbol) -> Symbol:
                dx: Symbol
                dx, _, _, _ = continuous_fn(t_inner, x_inner, xd, u, p)
                return dx

            # 积分
            x_next = integrator.step(t, x, ode_adapter)

            # 积分后状态约束
            x_next = constrain_fn(t, x_next, xd, u, p)

            # 计算输出和离散更新
            _, xd_next, y_curr, monitor_curr = continuous_fn(t, x, xd, u, p)

            return x_next, xd_next, y_curr, monitor_curr

        return discrete_step
