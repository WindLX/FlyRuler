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
from typing import Any, Callable, Generic, Mapping, Type, TypeAlias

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


def _short_variable_name(path: str) -> str:
    """Extract short variable name from a full path."""
    if "::" in path:
        return path.rsplit("::", 1)[-1]
    return path.rsplit(".", 1)[-1]


def _qualified_variable_name(path: str) -> str:
    """Build qualified name like 'a.x' from 'Root.a::x'."""
    owner, name = path.rsplit("::", 1)
    parts = owner.split(".")
    if parts and parts[0] == "Root":
        parts = parts[1:]
    if not parts:
        return name
    return f"{'.'.join(parts)}.{name}"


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

    # Cached execution plan reference (set in __post_init__)
    _ep: Any = field(init=False, repr=False)

    # 用户变量接口
    x: VariableSpace[Symbol] = field(init=False)
    xdot: VariableSpace[Symbol] = field(init=False)
    xd: VariableSpace[Symbol] = field(init=False)
    u: VariableSpace[Symbol] = field(init=False)
    p: VariableSpace[Symbol] = field(init=False)
    y: VariableSpace[Symbol] = field(init=False)

    def __post_init__(self) -> None:
        """Build VariableSpace instances from execution plan slice plans."""
        ep = self._plan.execution_plan
        if ep is None:
            raise RuntimeError("Compiled plan has no execution plan")
        self._ep = ep
        self.x = self._make_variable_space("x", ep.continuous_states_plan)
        self.xdot = self._make_variable_space("xdot", ep.continuous_tangents_plan)
        self.xd = self._make_variable_space("xd", ep.discrete_states_plan)
        self.u = self._make_variable_space("u", ep.inputs_plan)
        self.p = self._make_variable_space("p", ep.parameters_plan)
        self.y = self._make_variable_space("y", ep.outputs_plan)

    def _make_variable_space(
        self,
        kind: str,
        plan: Any,  # PySlicePlan
    ) -> VariableSpace[Symbol]:
        """Build a VariableSpace from a SlicePlan and port metadata."""
        paths = [path for _, _, _, path in plan]
        auto_names = {path: _short_variable_name(path) for path in paths}
        counts: dict[str, int] = {}
        for name in auto_names.values():
            counts[name] = counts.get(name, 0) + 1

        refs: list[VariableRef] = []
        for _start, _size, shape, path in plan:
            meta = self._plan.port_metadata(path)
            unit = meta.unit if meta is not None else ""
            description = meta.description if meta is not None else ""
            name = auto_names[path]
            if counts[name] > 1:
                name = _qualified_variable_name(path)
            refs.append(
                VariableRef(
                    name=name,
                    path=path,
                    kind=kind,
                    dim=tuple(shape),
                    unit=unit,
                    description=description,
                    port=None,
                )
            )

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
        plan: Any,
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
        plan: Any,
        data: SymbolGroup[Symbol],
        defaults: Mapping[str, Any] | None = None,
    ) -> Symbol:
        """使用切片计划打包为平坦向量"""
        return self._flatten_plan(self.backend, plan, data, defaults)

    @staticmethod
    def _flatten_plan(
        backend: Type[MathBackend[Symbol]],
        plan: Any,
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
        return self._ep.continuous_states_plan.keys

    def build_x(
        self, symbols: dict[str, Symbol] | None = None, **kwargs: Symbol
    ) -> Symbol:
        """根据 SymbolGroup 构建连续状态扁平向量"""
        return self._flatten_with_plan(
            self._ep.continuous_states_plan, SymbolGroup(symbols, **kwargs)
        )

    def get_x(self, x_flat: Symbol) -> SymbolGroup[Symbol]:
        """根据扁平向量还原连续状态 SymbolGroup"""
        return self._unflatten_with_plan(self._ep.continuous_states_plan, x_flat)

    @property
    def xdot_keys(self) -> list[str]:
        """连续状态切空间速度变量的路径列表"""
        return self._ep.continuous_tangents_plan.keys

    def build_xdot(
        self, symbols: dict[str, Symbol] | None = None, **kwargs: Symbol
    ) -> Symbol:
        """根据 SymbolGroup 构建连续状态切空间速度扁平向量"""
        return self._flatten_with_plan(
            self._ep.continuous_tangents_plan, SymbolGroup(symbols, **kwargs)
        )

    def get_xdot(self, xdot_flat: Symbol) -> SymbolGroup[Symbol]:
        """根据扁平向量还原连续状态切空间速度 SymbolGroup"""
        return self._unflatten_with_plan(self._ep.continuous_tangents_plan, xdot_flat)

    @property
    def xd_keys(self) -> list[str]:
        """离散状态变量的路径列表"""
        return self._ep.discrete_states_plan.keys

    def build_xd(
        self, symbols: dict[str, Symbol] | None = None, **kwargs: Symbol
    ) -> Symbol:
        """根据 SymbolGroup 构建离散状态扁平向量"""
        return self._flatten_with_plan(
            self._ep.discrete_states_plan, SymbolGroup(symbols, **kwargs)
        )

    def get_xd(self, xd_flat: Symbol) -> SymbolGroup[Symbol]:
        """根据扁平向量还原离散状态 SymbolGroup"""
        return self._unflatten_with_plan(self._ep.discrete_states_plan, xd_flat)

    @property
    def u_keys(self) -> list[str]:
        """输入变量的路径列表"""
        return self._ep.inputs_plan.keys

    def build_u(
        self, symbols: dict[str, Symbol] | None = None, **kwargs: Symbol
    ) -> Symbol:
        """根据 SymbolGroup 构建输入扁平向量"""
        return self._flatten_with_plan(
            self._ep.inputs_plan, SymbolGroup(symbols, **kwargs)
        )

    def get_u(self, u_flat: Symbol) -> SymbolGroup[Symbol]:
        """根据扁平向量还原输入 SymbolGroup"""
        return self._unflatten_with_plan(self._ep.inputs_plan, u_flat)

    @property
    def p_keys(self) -> list[str]:
        """参数变量的路径列表"""
        return self._ep.parameters_plan.keys

    def build_p(
        self, symbols: dict[str, Symbol] | None = None, **kwargs: Symbol
    ) -> Symbol:
        """根据 SymbolGroup 构建参数扁平向量"""
        return self._flatten_with_plan(
            self._ep.parameters_plan,
            SymbolGroup(symbols, **kwargs),
            self._plan.param_defaults,
        )

    def get_p(self, p_flat: Symbol) -> SymbolGroup[Symbol]:
        """根据扁平向量还原参数 SymbolGroup"""
        return self._unflatten_with_plan(self._ep.parameters_plan, p_flat)

    @property
    def y_keys(self) -> list[str]:
        """输出变量的路径列表"""
        return self._ep.outputs_plan.keys

    def get_y(self, y_flat: Symbol) -> SymbolGroup[Symbol]:
        """根据扁平向量还原输出 SymbolGroup"""
        return self._unflatten_with_plan(self._ep.outputs_plan, y_flat)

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
            "execution_order": [str(bid) for bid in self._plan.execution_order],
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

        # Get block programs directly as dict[BlockId, dict] (no JSON)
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
        block_programs: dict[Any, dict[str, Any]],
    ) -> StepFnType[Symbol]:
        """生成连续动力学闭包函数（两阶段执行）"""
        contexts = plan.execution_plan.contexts
        layout = plan.layout
        routing = plan.routing
        probe_layout = plan.probe_layout
        eval_context = EvalContext()

        def step(
            t: Symbol,
            x_flat: Symbol,
            xd_flat: Symbol,
            u_flat: Symbol,
            p_flat: Symbol,
        ) -> tuple[Symbol, Symbol, Symbol, Symbol]:
            # Phase 0: 初始化信号总线，注入系统输入
            signal_bus: dict[Any, Symbol] = {}
            for port_id, start, size, shape in layout.inputs:
                sliced = u_flat[start : start + size]
                signal_bus[port_id] = _reshape(backend, sliced, shape)

            # Phase 1: 恢复所有 state-dependent 输出（任意顺序，不依赖拓扑）
            for ctx in contexts:
                block_id = ctx.block_id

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
                block_prog_p1 = block_programs.get(block_id, {})
                user_y_state = eval_outputs(backend, block_prog_p1, env, eval_context)
                for port_name, port_id in ctx.output_ports:
                    if (
                        ctx.output_sources.get(port_name) == "state"
                        and port_name in user_y_state
                    ):
                        signal_bus[port_id] = user_y_state[port_name]

            # Phase 2: 计算 input-dep 输出 + derivatives（拓扑顺序）
            x_dot_bus: dict[Any, Symbol] = {}
            xd_next_bus: dict[Any, Symbol] = {}
            monitor_collection: dict[str, Symbol] = {}

            for ctx in contexts:
                block_id = ctx.block_id

                # 2.1 收集输入（signal_bus 已包含 state_dep outputs）
                blk_u: SymbolGroup[Symbol] = SymbolGroup()
                for port_name, source_port_id in ctx.input_routes:
                    blk_u[port_name] = signal_bus[source_port_id]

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
                block_prog_p2 = block_programs.get(block_id, {})
                user_y_input = eval_outputs(backend, block_prog_p2, env, eval_context)
                for port_name, port_id in ctx.output_ports:
                    if ctx.output_sources.get(port_name) == "input":
                        if port_name not in user_y_input:
                            raise_missing_output_error(ctx.block_path, port_name)
                        signal_bus[port_id] = user_y_input[port_name]

                # 2.4 计算 derivatives
                block_prog_dyn = block_programs.get(block_id, {})
                x_dot = eval_dynamics(backend, block_prog_dyn, env, eval_context)
                for state_name, port_id in ctx.state_port_ids:
                    if state_name in x_dot:
                        x_dot_bus[port_id] = x_dot[state_name]
                    else:
                        raise_missing_derivative_error(ctx.block_path, state_name)

                # 2.5 计算离散状态下一步
                xd_next = eval_next_step(backend, block_prog_dyn, env, eval_context)
                for dstate_name, port_id in ctx.dstate_port_ids:
                    if dstate_name in xd_next:
                        xd_next_bus[port_id] = xd_next[dstate_name]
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
            for port_id, _, _, _ in sorted(
                layout.continuous_tangents, key=lambda x: x[1]
            ):
                val = x_dot_bus.get(port_id)
                if val is not None:
                    x_dot_parts.append(backend.flatten(val))
                else:
                    # get size for zeros
                    size = layout.continuous_tangents.get_size(port_id) or 0
                    x_dot_parts.append(backend.zeros((size,)))
            x_dot_flat = (
                backend.concatenate(x_dot_parts, axis=0)
                if x_dot_parts
                else backend.zeros((0,))
            )

            # xd_next
            xd_next_parts = []
            for port_id, _, _, _ in sorted(layout.discrete_states, key=lambda x: x[1]):
                xd_next_parts.append(backend.flatten(xd_next_bus[port_id]))
            xd_next_flat = (
                backend.concatenate(xd_next_parts, axis=0)
                if xd_next_parts
                else backend.zeros((0,))
            )

            # y (outputs)
            y_parts: list[Symbol] = []
            for port_id, _, _, _ in sorted(layout.outputs, key=lambda x: x[1]):
                maybe_src = routing.get_source(port_id)
                if maybe_src is None or maybe_src not in signal_bus:
                    continue
                signal_val = signal_bus[maybe_src]
                y_parts.append(backend.flatten(signal_val))
            y_flat = (
                backend.concatenate(y_parts, axis=0) if y_parts else backend.zeros((0,))
            )

            # monitor (probes)
            mon_parts = []
            for path, _, _, _ in probe_layout:
                val = monitor_collection.get(path)
                if val is not None:
                    mon_parts.append(backend.flatten(val))
                else:
                    # use size from probe_layout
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
        block_programs: dict[Any, dict[str, Any]],
    ) -> Callable[[Symbol, Symbol, Symbol, Symbol, Symbol], Symbol]:
        """生成积分后状态约束闭包函数"""
        contexts = plan.execution_plan.contexts
        layout = plan.layout
        eval_context = EvalContext()
        # 编译期预计算：系统输入 PortId -> (start, size, shape)
        input_layout_map: dict[Any, tuple[int, int, list[int]]] = {}
        for port_id, start, size, shape in layout.inputs:
            input_layout_map[port_id] = (start, size, shape)
        # 编译期预计算：每个 block 的输入名 -> u_flat 切片
        ctx_input_maps: list[dict[str, tuple[int, int, list[int]]]] = []
        for ctx in contexts:
            mapping: dict[str, tuple[int, int, list[int]]] = {}
            for port_name, source_port_id in ctx.input_routes:
                if source_port_id in input_layout_map:
                    mapping[port_name] = input_layout_map[source_port_id]
            ctx_input_maps.append(mapping)

        def constrain_fn(
            t: Symbol,
            x_flat: Symbol,
            xd_flat: Symbol,
            u_flat: Symbol,
            p_flat: Symbol,
        ) -> Symbol:
            constrained_bus: dict[Any, Symbol] = {}

            for i, ctx in enumerate(contexts):
                block_id = ctx.block_id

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
                blk_x_constrained = eval_constraints(
                    backend, block_programs.get(block_id, {}), env, blk_x, eval_context
                )
                for state_name, port_id in ctx.state_port_ids:
                    if state_name in blk_x_constrained:
                        constrained_bus[port_id] = blk_x_constrained[state_name]

            # 按 layout 组装结果：有约束用约束值，无约束保持原值
            parts: list[Symbol] = []
            for port_id, start, size, _ in sorted(
                layout.continuous_states, key=lambda x: x[1]
            ):
                if port_id in constrained_bus:
                    parts.append(backend.flatten(constrained_bus[port_id]))
                else:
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
