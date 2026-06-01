"""
FlyRuler 编译器模块
==================

将 ``SystemIR`` 编译为可执行的数学函数（闭包）。

编译流程
--------
1. ``TopologyMaterializer`` 将 ``SystemIR`` 直接转换为 ``PyTopology`` + ``BlockIR`` 映射
2. Rust 分析管线（PyCompiler.analyze）执行路由/调度/布局分析
3. Python 端生成连续动力学闭包（两阶段执行）
4. 生成约束闭包 → 包裹积分器 → 生成离散步进闭包

核心类型
--------
- ``Compiler`` — 编译入口，只接受 ``SystemIR``
- ``CompiledModel`` — 编译产物，包含 continuous_fn, discrete_fn, constrain_fn 和变量空间
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Generic, Mapping, Type, TypeAlias

from ._core import (
    BlockId,
    PortId,
    PyCompiler,
    PyExecutionPlan,
    PyProbeMapping,
    PyRoutingTable,
    PySlicePlan,
    PyTopology,
    PyVectorLayout,
    raise_missing_derivative_error,
    raise_missing_next_state_error,
    raise_missing_output_error,
)
from .core import MathBackend, Signal, Symbol, SymbolGroup, SystemIR
from .core.ir.metadata import BlockInterface
from .core.ir.model import BlockIR
from .core.lowering.topology_materializer import TopologyMaterializer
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

# 信号总线类型别名
SignalBus = dict[PortId, Symbol]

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
    return path.rsplit("::", 1)[-1]


def _qualified_variable_name(path: str) -> str:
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

    # 连续动力学函数: (t, x, xd, u, p) -> (x_dot, xd_next, y, monitor)
    continuous_fn: StepFnType[Symbol]

    # 离散步进函数: (t, x, xd, u, p) -> (x_next, xd_next, y, monitor)
    discrete_fn: StepFnType[Symbol]

    # 状态约束函数: (t, x, xd, u, p) -> x_constrained
    constrain_fn: Callable[[Symbol, Symbol, Symbol, Symbol, Symbol], Symbol]

    # Rust 路由表
    routing: PyRoutingTable

    # Rust 布局信息
    layout: PyVectorLayout

    # 执行计划
    execution_plan: PyExecutionPlan

    # 探针布局 (动态发现)
    probe_layout: PyProbeMapping

    # 执行顺序 (BlockId 列表)
    execution_order: list[BlockId]

    # BlockId → BlockIR block mapping
    block_map: dict[BlockId, BlockIR]

    # BlockId → interface metadata mapping
    block_interfaces: dict[BlockId, BlockInterface]

    # Signal object id → Rust PortId mapping
    signal_to_port: dict[int, PortId]

    # 系统 IR（建模端信息）
    system_ir: SystemIR

    # 端口元数据路径 → Signal（用于 VariableSpace 构建）
    port_metadata: dict[str, Signal]

    # 参数默认值，key 为参数路径
    param_defaults: dict[str, Any]

    # 编译参数
    dt: float
    backend: Type[MathBackend[Symbol]]

    # Topology — 通过此属性访问底层拓扑（兼容 fly_ruler_std codegen）
    topology: PyTopology = field(repr=False)

    # User-facing variable spaces, built from compiled vector layouts.
    x: VariableSpace[Symbol] = field(init=False)
    xdot: VariableSpace[Symbol] = field(init=False)
    xd: VariableSpace[Symbol] = field(init=False)
    u: VariableSpace[Symbol] = field(init=False)
    p: VariableSpace[Symbol] = field(init=False)
    y: VariableSpace[Symbol] = field(init=False)

    def __post_init__(self) -> None:
        """Build VariableSpace instances from port metadata and execution plan."""
        alias_groups: dict[
            str, list[str]
        ] = {}  # SystemInterface aliases not present in SystemIR

        self.x = self._make_variable_space(
            "x",
            self.execution_plan.continuous_states_plan,
            alias_groups,
            self.build_x,
            self.get_x,
        )
        self.xdot = self._make_variable_space(
            "xdot",
            self.execution_plan.continuous_tangents_plan,
            alias_groups,
            self.build_xdot,
            self.get_xdot,
        )
        self.xd = self._make_variable_space(
            "xd",
            self.execution_plan.discrete_states_plan,
            alias_groups,
            self.build_xd,
            self.get_xd,
        )
        self.u = self._make_variable_space(
            "u",
            self.execution_plan.inputs_plan,
            alias_groups,
            self.build_u,
            self.get_u,
        )
        self.p = self._make_variable_space(
            "p",
            self.execution_plan.parameters_plan,
            alias_groups,
            self.build_p,
            self.get_p,
        )
        self.y = self._make_variable_space(
            "y",
            self.execution_plan.outputs_plan,
            alias_groups,
            None,
            self.get_y,
        )

    def _make_variable_space(
        self,
        kind: str,
        plan: PySlicePlan,
        alias_groups: dict[str, list[str]],
        build_fn: Callable[[dict[str, Symbol]], Symbol] | None,
        read_fn: Callable[[Symbol], Mapping[str, Symbol]] | None,
    ) -> VariableSpace[Symbol]:
        """Build a VariableSpace from a SlicePlan and port metadata."""
        paths = list(plan.keys)
        aliases_by_path: dict[str, str] = {}
        for alias, alias_paths in alias_groups.items():
            matched = [path for path in alias_paths if path in paths]
            if matched:
                for path in matched:
                    aliases_by_path[path] = alias

        auto_names = {
            path: aliases_by_path.get(path, _short_variable_name(path))
            for path in paths
        }
        counts: dict[str, int] = {}
        for name in auto_names.values():
            counts[name] = counts.get(name, 0) + 1

        refs: list[VariableRef] = []
        for _start, _size, shape, path in plan:
            sig = self.port_metadata.get(path)
            name = auto_names[path]
            if counts[name] > 1 and path not in aliases_by_path:
                name = _qualified_variable_name(path)
            refs.append(
                VariableRef(
                    name=name,
                    path=path,
                    kind=kind,
                    dim=tuple(shape),
                    unit=sig.unit if sig is not None else "",
                    description=sig.description if sig is not None else "",
                    port=None,  # Port objects not available in SystemIR path
                )
            )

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
        return self.execution_plan.continuous_states_plan.keys

    def build_x(
        self, symbols: dict[str, Symbol] | None = None, **kwargs: Symbol
    ) -> Symbol:
        """根据 SymbolGroup 构建连续状态扁平向量"""
        return self._flatten_with_plan(
            self.execution_plan.continuous_states_plan, SymbolGroup(symbols, **kwargs)
        )

    def get_x(self, x_flat: Symbol) -> SymbolGroup[Symbol]:
        """根据扁平向量还原连续状态 SymbolGroup"""
        return self._unflatten_with_plan(
            self.execution_plan.continuous_states_plan, x_flat
        )

    @property
    def xdot_keys(self) -> list[str]:
        """连续状态切空间速度变量的路径列表"""
        return self.execution_plan.continuous_tangents_plan.keys

    def build_xdot(
        self, symbols: dict[str, Symbol] | None = None, **kwargs: Symbol
    ) -> Symbol:
        """根据 SymbolGroup 构建连续状态切空间速度扁平向量"""
        return self._flatten_with_plan(
            self.execution_plan.continuous_tangents_plan, SymbolGroup(symbols, **kwargs)
        )

    def get_xdot(self, xdot_flat: Symbol) -> SymbolGroup[Symbol]:
        """根据扁平向量还原连续状态切空间速度 SymbolGroup"""
        return self._unflatten_with_plan(
            self.execution_plan.continuous_tangents_plan, xdot_flat
        )

    @property
    def xd_keys(self) -> list[str]:
        """离散状态变量的路径列表"""
        return self.execution_plan.discrete_states_plan.keys

    def build_xd(
        self, symbols: dict[str, Symbol] | None = None, **kwargs: Symbol
    ) -> Symbol:
        """根据 SymbolGroup 构建离散状态扁平向量"""
        return self._flatten_with_plan(
            self.execution_plan.discrete_states_plan, SymbolGroup(symbols, **kwargs)
        )

    def get_xd(self, xd_flat: Symbol) -> SymbolGroup[Symbol]:
        """根据扁平向量还原离散状态 SymbolGroup"""
        return self._unflatten_with_plan(
            self.execution_plan.discrete_states_plan, xd_flat
        )

    @property
    def u_keys(self) -> list[str]:
        """输入变量的路径列表"""
        return self.execution_plan.inputs_plan.keys

    def build_u(
        self, symbols: dict[str, Symbol] | None = None, **kwargs: Symbol
    ) -> Symbol:
        """根据 SymbolGroup 构建输入扁平向量"""
        return self._flatten_with_plan(
            self.execution_plan.inputs_plan, SymbolGroup(symbols, **kwargs)
        )

    def get_u(self, u_flat: Symbol) -> SymbolGroup[Symbol]:
        """根据扁平向量还原输入 SymbolGroup"""
        return self._unflatten_with_plan(self.execution_plan.inputs_plan, u_flat)

    @property
    def p_keys(self) -> list[str]:
        """参数变量的路径列表"""
        return self.execution_plan.parameters_plan.keys

    def build_p(
        self, symbols: dict[str, Symbol] | None = None, **kwargs: Symbol
    ) -> Symbol:
        """根据 SymbolGroup 构建参数扁平向量"""
        return self._flatten_with_plan(
            self.execution_plan.parameters_plan,
            SymbolGroup(symbols, **kwargs),
            self.param_defaults,
        )

    def get_p(self, p_flat: Symbol) -> SymbolGroup[Symbol]:
        """根据扁平向量还原参数 SymbolGroup"""
        return self._unflatten_with_plan(self.execution_plan.parameters_plan, p_flat)

    @property
    def y_keys(self) -> list[str]:
        """输出变量的路径列表"""
        return self.execution_plan.outputs_plan.keys

    def get_y(self, y_flat: Symbol) -> SymbolGroup[Symbol]:
        """根据扁平向量还原输出 SymbolGroup"""
        return self._unflatten_with_plan(self.execution_plan.outputs_plan, y_flat)

    @property
    def probe_keys(self) -> list[str]:
        """监控探针的路径列表"""
        return self.probe_layout.paths

    def get_monitor(self, mon_flat: Symbol) -> SymbolGroup[Symbol]:
        """根据扁平向量还原监控探针 SymbolGroup"""
        result: SymbolGroup[Symbol] = SymbolGroup()
        for path, start, size, shape in self.probe_layout:
            sliced = mon_flat[start : start + size]
            result[path] = _reshape(self.backend, sliced, shape)
        return result

    def dump(self) -> dict[str, Any]:
        """调试用：导出编译模型的关键信息"""
        return {
            "dt": self.dt,
            "backend": self.backend.__name__,
            "routing": self.routing.dump(),
            "dimensions": self.layout.dimensions.dump(),
            "continuous_states_layout": self.layout.continuous_states.dump(),
            "continuous_tangents_layout": self.layout.continuous_tangents.dump(),
            "discrete_states_layout": self.layout.discrete_states.dump(),
            "parameters_layout": self.layout.parameters.dump(),
            "inputs_layout": self.layout.inputs.dump(),
            "outputs_layout": self.layout.outputs.dump(),
            "probe_layout": self.probe_layout.dump(),
            "continuous_manifolds": self.layout.continuous_manifolds.dump(),
            "manifold_indices_plan": self.layout.manifold_indices_plan,
            "execution_order": [str(bid) for bid in self.execution_order],
            "block_map": {
                str(bid): block.path for bid, block in self.block_map.items()
            },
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
        ).compile(system_ir)
    """

    def __init__(self, spec: CompilerSpec[Symbol]):
        self.spec = spec

    def compile(self, system_ir: SystemIR) -> CompiledModel[Symbol]:
        """
        执行编译流程。

        Parameters
        ----------
        system_ir : SystemIR
            由 ``@fr.system`` 构造的系统 IR。

        Returns
        -------
        CompiledModel
            编译产物，包含可执行的仿真函数。
        """
        backend: Type[MathBackend[Symbol]] = system_ir.backend

        # 1. TopologyMaterializer：SystemIR → PyTopology + BlockIR map
        bundle = TopologyMaterializer(system_ir).materialize()
        topology = bundle.topology
        block_map = bundle.block_map
        block_interfaces = bundle.block_interfaces
        signal_to_port = bundle.signal_to_port

        # 2. 调用 Rust 端的拓扑分析
        self._rust_compiler = PyCompiler(topology)
        self._rust_compiler.analyze()

        # 3. 获取执行计划和布局
        routing = self._rust_compiler.routing
        execution_plan = self._rust_compiler.execution_plan
        layout = self._rust_compiler.layout
        execution_order = self._rust_compiler.execution_order
        param_defaults = bundle.param_defaults

        # 4. Trace 探针以构建 probe layout
        probe_layout = self._trace_probes(
            backend,
            block_map,
            block_interfaces,
            layout,
            execution_plan,
            param_defaults,
        )

        # 5. 生成连续动力学函数
        continuous_fn = self._generate_continuous_function(
            backend,
            block_map,
            block_interfaces,
            signal_to_port,
            routing,
            layout,
            probe_layout,
            execution_plan,
        )

        # 6. 生成约束函数
        constrain_fn = self._generate_constraint_function(
            backend,
            block_map,
            signal_to_port,
            layout,
            execution_plan,
        )

        # 7. 扫描流形索引并创建积分器
        integrator_cls = self.spec.integrator_cls
        dt = self.spec.dt
        manifold_indices_dict = layout.manifold_indices_plan
        integrator = integrator_cls(backend, dt, manifold_indices_dict)

        # 8. 生成离散步进函数
        discrete_fn = self._generate_discrete_function(
            continuous_fn, integrator, constrain_fn
        )

        return CompiledModel(
            continuous_fn=continuous_fn,
            discrete_fn=discrete_fn,
            constrain_fn=constrain_fn,
            routing=routing,
            layout=layout,
            execution_plan=execution_plan,
            probe_layout=probe_layout,
            execution_order=execution_order,
            block_map=block_map,
            block_interfaces=block_interfaces,
            signal_to_port=signal_to_port,
            system_ir=system_ir,
            port_metadata=bundle.port_metadata,
            param_defaults=param_defaults,
            dt=dt,
            backend=backend,
            topology=topology,
        )

    @staticmethod
    def _trace_probes(
        backend: Type[MathBackend[Symbol]],
        block_map: dict[BlockId, BlockIR],
        block_interfaces: dict[BlockId, BlockInterface],
        layout: PyVectorLayout,
        execution_plan: PyExecutionPlan,
        param_defaults: Mapping[str, Any] | None = None,
    ) -> PyProbeMapping:
        """
        使用 Dummy 数据执行一次以探测 Probe 结构（两阶段执行）。
        """
        probe_layout = PyProbeMapping()
        dims = layout.dimensions

        # 构造 Dummy 输入 (全 0)
        t_dummy = backend.vector([0.0])
        x_dummy = backend.zeros((dims.n_continuous_states,))
        xd_dummy = backend.zeros((dims.n_discrete_states,))
        u_dummy = backend.zeros((dims.n_inputs,))
        p_dummy = CompiledModel._flatten_plan(
            backend,
            execution_plan.parameters_plan,
            SymbolGroup(),
            param_defaults,
        )

        signal_bus: SignalBus[Symbol] = {}
        eval_context = EvalContext()

        # Phase 0: 注入系统输入
        for port_id, start, size, shape in layout.inputs:
            sliced = u_dummy[start : start + size]
            signal_bus[port_id] = _reshape(backend, sliced, shape)

        # Phase 1: 恢复 state-dependent 输出（探测 probe）
        for ctx in execution_plan.contexts:
            block_id = ctx.block_id
            block = block_map[block_id]
            interface = block_interfaces[block_id]

            blk_x: SymbolGroup[Symbol] = SymbolGroup()
            for state_name, start, size, shape in ctx.state_slices:
                sliced = x_dummy[start : start + size]
                blk_x[state_name] = _reshape(backend, sliced, shape)

            blk_xd: SymbolGroup[Symbol] = SymbolGroup()
            for dstate_name, start, size, shape in ctx.discrete_state_slices:
                sliced = xd_dummy[start : start + size]
                blk_xd[dstate_name] = _reshape(backend, sliced, shape)

            blk_p: SymbolGroup[Symbol] = SymbolGroup()
            for param_name, start, size, shape in ctx.param_slices:
                sliced = p_dummy[start : start + size]
                blk_p[param_name] = _reshape(backend, sliced, shape)

            # 自动透传
            for port_name, port_id in ctx.output_ports:
                spec = interface.outputs[port_name]
                if spec.source == "state":
                    auto_name = port_name.removesuffix("_out")
                    if auto_name in block.states:
                        signal_bus[port_id] = blk_x[auto_name]

            # 用户自定义 state_dep 输出（探测 probe）
            env = block_env(block, t_dummy, x=blk_x, xd=blk_xd, p=blk_p)
            user_y_state = eval_outputs(
                backend, block, interface, "state", env, eval_context
            )
            for port_name, port_id in ctx.output_ports:
                spec = interface.outputs[port_name]
                if spec.source == "state" and port_name in user_y_state:
                    signal_bus[port_id] = user_y_state[port_name]

        # Phase 2: 计算 input-dep 输出 + derivatives（探测 probe）
        for ctx in execution_plan.contexts:
            block_id = ctx.block_id
            block = block_map[block_id]
            interface = block_interfaces[block_id]

            blk_u: SymbolGroup[Symbol] = SymbolGroup()
            for port_name, source_port_id in ctx.input_routes:
                blk_u[port_name] = signal_bus[source_port_id]

            blk_x = SymbolGroup()
            for state_name, start, size, shape in ctx.state_slices:
                sliced = x_dummy[start : start + size]
                blk_x[state_name] = _reshape(backend, sliced, shape)

            blk_xd = SymbolGroup()
            for dstate_name, start, size, shape in ctx.discrete_state_slices:
                sliced = xd_dummy[start : start + size]
                blk_xd[dstate_name] = _reshape(backend, sliced, shape)

            blk_p = SymbolGroup()
            for param_name, start, size, shape in ctx.param_slices:
                sliced = p_dummy[start : start + size]
                blk_p[param_name] = _reshape(backend, sliced, shape)

            try:
                env = block_env(
                    block,
                    t_dummy,
                    x=blk_x,
                    xd=blk_xd,
                    u=blk_u,
                    p=blk_p,
                )
                # input-dep 输出
                user_y_input = eval_outputs(
                    backend, block, interface, "input", env, eval_context
                )
                for port_name, port_id in ctx.output_ports:
                    spec = interface.outputs[port_name]
                    if spec.source == "input":
                        if port_name in user_y_input:
                            signal_bus[port_id] = user_y_input[port_name]
                        else:
                            raise_missing_output_error(block.path, port_name)

                # derivatives（用于探测 probe）
                _x_dot = eval_dynamics(backend, block, env, eval_context)
                _xd_next = eval_next_step(backend, block, env, eval_context)
                effects = eval_effects(backend, block, env, eval_context)

            except Exception as e:
                raise RuntimeError(
                    f"Failed to trace block '{block.path}' for probes. Details: {e!s}"
                ) from e

            # 记录 Probe 结构
            for probe_name, probe_val in effects.items():
                full_path = f"{block.path}::{probe_name}"
                probe_shape = probe_val.shape
                probe_layout.add(full_path, list(probe_shape))

        return probe_layout

    @staticmethod
    def _generate_continuous_function(
        backend: Type[MathBackend[Symbol]],
        block_map: dict[BlockId, BlockIR],
        block_interfaces: dict[BlockId, BlockInterface],
        signal_to_port: dict[int, PortId],
        routing: PyRoutingTable,
        layout: PyVectorLayout,
        probe_layout: PyProbeMapping,
        execution_plan: PyExecutionPlan,
    ) -> StepFnType[Symbol]:
        """生成连续动力学闭包函数（两阶段执行）"""
        contexts = execution_plan.contexts
        eval_context = EvalContext()

        def step(
            t: Symbol,
            x_flat: Symbol,
            xd_flat: Symbol,
            u_flat: Symbol,
            p_flat: Symbol,
        ) -> tuple[Symbol, Symbol, Symbol, Symbol]:
            # Phase 0: 初始化信号总线，注入系统输入
            signal_bus: SignalBus[Symbol] = {}
            for port_id, start, size, shape in layout.inputs:
                sliced = u_flat[start : start + size]
                signal_bus[port_id] = _reshape(backend, sliced, shape)

            # Phase 1: 恢复所有 state-dependent 输出（任意顺序，不依赖拓扑）
            for ctx in contexts:
                block_id = ctx.block_id
                block = block_map[block_id]
                interface = block_interfaces[block_id]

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

                # 1a. 自动透传: 以 _out 结尾且对应 state 存在的 output
                for port_name, port_id in ctx.output_ports:
                    spec = interface.outputs[port_name]
                    if spec.source == "state":
                        auto_name = port_name.removesuffix("_out")
                        if auto_name in block.states:
                            signal_bus[port_id] = blk_x[auto_name]

                # 1b. 用户自定义 state_dep 输出
                env = block_env(block, t, x=blk_x, xd=blk_xd, p=blk_p)
                user_y_state = eval_outputs(
                    backend, block, interface, "state", env, eval_context
                )
                for port_name, port_id in ctx.output_ports:
                    spec = interface.outputs[port_name]
                    if spec.source == "state" and port_name in user_y_state:
                        signal_bus[port_id] = user_y_state[port_name]

            # Phase 2: 计算 input-dep 输出 + derivatives（拓扑顺序）
            x_dot_bus: SignalBus[Symbol] = {}
            xd_next_bus: SignalBus[Symbol] = {}
            monitor_collection: dict[str, Symbol] = {}

            for ctx in contexts:
                block_id = ctx.block_id
                block = block_map[block_id]
                interface = block_interfaces[block_id]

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
                    block,
                    t,
                    x=blk_x,
                    xd=blk_xd,
                    u=blk_u,
                    p=blk_p,
                )

                # 2.3 计算 input-dependent 输出
                user_y_input = eval_outputs(
                    backend, block, interface, "input", env, eval_context
                )
                for port_name, port_id in ctx.output_ports:
                    spec = interface.outputs[port_name]
                    if spec.source == "input":
                        if port_name not in user_y_input:
                            raise_missing_output_error(block.path, port_name)
                        signal_bus[port_id] = user_y_input[port_name]

                # 2.4 计算 derivatives
                x_dot = eval_dynamics(backend, block, env, eval_context)
                for state_name, _, _, _ in ctx.state_slices:
                    if state_name in x_dot:
                        state_sig = block.states[state_name]
                        x_dot_bus[signal_to_port[id(state_sig)]] = x_dot[state_name]
                    else:
                        raise_missing_derivative_error(block.path, state_name)

                # 2.5 计算离散状态下一步
                xd_next = eval_next_step(backend, block, env, eval_context)
                for dstate_name, _, _, _ in ctx.discrete_state_slices:
                    if dstate_name in xd_next:
                        dstate_sig = block.discrete_states[dstate_name]
                        xd_next_bus[signal_to_port[id(dstate_sig)]] = xd_next[
                            dstate_name
                        ]
                    else:
                        raise_missing_next_state_error(block.path, dstate_name)

                # 2.6 收集探针
                for probe_name, val in eval_effects(
                    backend, block, env, eval_context
                ).items():
                    monitor_collection[f"{block.path}::{probe_name}"] = val

            # 3. 组装结果
            # x_dot
            x_dot_parts = []
            for port_id, _, _, _ in sorted(
                layout.continuous_tangents, key=lambda x: x[1]
            ):
                x_dot_parts.append(backend.flatten(x_dot_bus[port_id]))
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
                maybe_src: PortId | None = routing.get_source(port_id)
                assert maybe_src is not None
                signal_val = signal_bus[maybe_src]
                y_parts.append(backend.flatten(signal_val))
            y_flat = (
                backend.concatenate(y_parts, axis=0) if y_parts else backend.zeros((0,))
            )

            # monitor (probes)
            mon_parts = []
            for path, _, _, _ in probe_layout:
                mon_parts.append(backend.flatten(monitor_collection[path]))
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
        block_map: dict[BlockId, BlockIR],
        signal_to_port: dict[int, PortId],
        layout: PyVectorLayout,
        execution_plan: PyExecutionPlan,
    ) -> Callable[[Symbol, Symbol, Symbol, Symbol, Symbol], Symbol]:
        """生成积分后状态约束闭包函数"""
        contexts = execution_plan.contexts
        eval_context = EvalContext()
        # 编译期预计算：系统输入 PortId -> (start, size, shape)
        input_layout_map: dict[PortId, tuple[int, int, list[int]]] = {}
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
            constrained_bus: SignalBus[Symbol] = {}

            for i, ctx in enumerate(contexts):
                block_id = ctx.block_id
                block = block_map[block_id]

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
                    block,
                    t,
                    x=blk_x,
                    xd=blk_xd,
                    u=blk_u,
                    p=blk_p,
                )
                blk_x_constrained = eval_constraints(
                    backend, block, env, blk_x, eval_context
                )
                for state_name, _, _, _ in ctx.state_slices:
                    if state_name in blk_x_constrained:
                        state_sig = block.states[state_name]
                        constrained_bus[signal_to_port[id(state_sig)]] = (
                            blk_x_constrained[state_name]
                        )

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
