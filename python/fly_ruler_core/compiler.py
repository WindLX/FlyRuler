"""
FlyRuler 编译器模块

将 System 对象转换为可执行的数学函数（闭包）。
利用 Rust 端的拓扑分析结果构建高效的仿真执行流程。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Generic, Type, TypeAlias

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
from .core import Block, MathBackend, Symbol, SymbolGroup, System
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
    # 从平坦向量中提取切片并恢复形状
    if len(shape) > 1 or (len(shape) == 1 and shape[0] > 1):
        return backend.reshape(flat, tuple(shape))
    else:
        # 标量情况
        return flat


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

    # Rust 布局信息
    layout: PyVectorLayout

    # 执行计划
    execution_plan: PyExecutionPlan

    # 探针布局 (动态发现)
    probe_layout: PyProbeMapping

    # 执行顺序 (BlockId 列表)
    execution_order: list[BlockId]

    # BlockId -> Block 实例映射
    block_map: dict[BlockId, Block[Any, Symbol]]

    # System 引用（用于拓扑访问）
    system: System[Symbol]

    # 编译参数
    dt: float
    backend: Type[MathBackend[Symbol]]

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
            # 从平坦向量中提取切片并恢复形状
            sliced = flat[start : start + size]
            result[key] = _reshape(self.backend, sliced, shape)
        return result

    def _flatten_with_plan(
        self,
        plan: PySlicePlan,
        data: SymbolGroup[Symbol],
    ) -> Symbol:
        """使用切片计划打包为平坦向量"""
        total_size = plan.total_size
        if total_size == 0:
            return self.backend.zeros((0,))

        parts = []
        for _, size, _, key in plan:
            if key in data:
                parts.append(self.backend.flatten(data[key]))
            else:
                parts.append(self.backend.zeros((size,)))

        if not parts:
            return self.backend.zeros((total_size,))
        return self.backend.concatenate(parts, axis=0)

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
            self.execution_plan.parameters_plan, SymbolGroup(symbols, **kwargs)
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

    将 System 对象转换为可执行的数学函数。
    使用 Rust 端的拓扑分析来确定执行顺序和布局。
    """

    def __init__(self, spec: CompilerSpec[Symbol]):
        self.spec = spec

    def compile(
        self,
        system: System[Symbol],
    ) -> CompiledModel[Symbol]:
        """
        执行编译流程。

        Args:
            backend: 目标数学后端 (CasadiBackend 或 JaxBackend)
            dt: 时间步长
            method: 积分方法 ('rk4', 'euler', 'midpoint')

        Returns:
            CompiledModel: 编译产物，包含可执行的仿真函数
        """
        backend: Type[MathBackend[Symbol]] = system.backend
        topology: PyTopology = system.topology

        integrator_cls = self.spec.integrator_cls
        dt = self.spec.dt

        # 1. 调用 Rust 端的拓扑分析
        self._rust_compiler = PyCompiler(topology)
        self._rust_compiler.analyze()

        # 2. 构建 BlockId -> Block 实例映射（递归遍历所有子系统）
        self._block_map = self._build_block_map(system)

        # 3. 获取执行计划和布局
        routing = self._rust_compiler.routing
        execution_plan = self._rust_compiler.execution_plan
        layout = self._rust_compiler.layout
        execution_order = self._rust_compiler.execution_order

        # 4. Trace 探针以构建 probe layout
        probe_layout = self._trace_probes(
            backend, self._block_map, layout, execution_plan
        )

        # 5. 生成连续动力学函数
        continuous_fn = self._generate_continuous_function(
            backend, self._block_map, routing, layout, probe_layout, execution_plan
        )

        # 6. 扫描流形索引并创建积分器
        manifold_indices_dict = layout.manifold_indices_plan
        integrator = integrator_cls(backend, dt, manifold_indices_dict)

        # 7. 生成离散步进函数
        discrete_fn = self._generate_discrete_function(continuous_fn, integrator)

        return CompiledModel(
            continuous_fn=continuous_fn,
            discrete_fn=discrete_fn,
            layout=layout,
            execution_plan=execution_plan,
            probe_layout=probe_layout,
            execution_order=execution_order,
            block_map=self._block_map,
            system=system,
            dt=dt,
            backend=backend,
        )

    @staticmethod
    def _build_block_map(system: System[Symbol]) -> dict[BlockId, Block[Any, Symbol]]:
        """
        构建 BlockId -> Block 实例的映射。

        递归遍历所有子系统，收集所有 Block。
        """
        block_map: dict[BlockId, Block[Any, Symbol]] = {}

        def _collect_blocks_recursive(system: System[Symbol]) -> None:
            """递归收集系统及其子系统中的所有 Block"""
            for block in system.blocks.values():
                block_map[block.id] = block

            for subsys in system.subsystems.values():
                _collect_blocks_recursive(subsys)

        _collect_blocks_recursive(system)
        return block_map

    @staticmethod
    def _trace_probes(
        backend: Type[MathBackend[Symbol]],
        block_map: dict[BlockId, Block[Any, Symbol]],
        layout: PyVectorLayout,
        execution_plan: PyExecutionPlan,
    ) -> PyProbeMapping:
        """
        使用 Dummy 数据执行一次以探测 Probe 结构。
        """
        probe_layout = PyProbeMapping()
        dims = layout.dimensions

        # 构造 Dummy 输入 (全 0)
        t_dummy = backend.vector([0.0])
        x_dummy = backend.zeros((dims.n_continuous_states,))
        xd_dummy = backend.zeros((dims.n_discrete_states,))
        u_dummy = backend.zeros((dims.n_inputs,))
        p_dummy = backend.zeros((dims.n_parameters,))

        # 初始化信号总线，注入系统输入 - 使用带形状的迭代器恢复原始形状
        signal_bus: SignalBus[Symbol] = {}

        # 将系统输入注入信号总线 - 使用 layout 获取 PortId 和形状
        for port_id, start, size, shape in layout.inputs:
            sliced = u_dummy[start : start + size]
            signal_bus[port_id] = _reshape(backend, sliced, shape)

        # 按执行顺序处理每个 Block
        for ctx in execution_plan.contexts:
            block_id = ctx.block_id
            block = block_map[block_id]
            block.reset_probes()

            # 获取输入 (使用 BlockContext 的 input_routes)
            blk_u: SymbolGroup[Symbol] = SymbolGroup()
            for port_name, source_port_id in ctx.input_routes:
                blk_u[port_name] = signal_bus[source_port_id]

            # 获取状态 (使用 BlockContext 的切片信息，带形状)
            blk_x: SymbolGroup[Symbol] = SymbolGroup()
            for state_name, start, size, shape in ctx.state_slices:
                sliced = x_dummy[start : start + size]
                blk_x[state_name] = _reshape(backend, sliced, shape)

            # 获取离散状态（带形状）
            blk_xd: SymbolGroup[Symbol] = SymbolGroup()
            for dstate_name, start, size, shape in ctx.discrete_state_slices:
                sliced = xd_dummy[start : start + size]
                blk_xd[dstate_name] = _reshape(backend, sliced, shape)

            # 获取参数（带形状）
            blk_p: SymbolGroup[Symbol] = SymbolGroup()
            for param_name, start, size, shape in ctx.param_slices:
                sliced = p_dummy[start : start + size]
                blk_p[param_name] = _reshape(backend, sliced, shape)

            try:
                # 执行计算以探测 probe
                blk_y = block.compute_outputs(t_dummy, blk_x, blk_xd, blk_u, blk_p)
                _ = block.compute_derivatives(t_dummy, blk_x, blk_xd, blk_u, blk_p)
                _ = block.compute_next_step(t_dummy, blk_x, blk_xd, blk_u, blk_p)

            except Exception as e:
                raise RuntimeError(
                    f"Failed to trace block '{block.path}' for probes. Details: {e!s}"
                ) from e

            # 将输出添加到信号总线 (使用 BlockContext 的 output_ports)
            for port_name, port_id in ctx.output_ports:
                if port_name in blk_y:
                    signal_bus[port_id] = blk_y[port_name]
                else:
                    raise_missing_output_error(block.path, port_name)

            # 记录 Probe 结构
            for probe_name, probe_val in block.probes.items():
                full_path = f"{block.path}::{probe_name}"
                probe_shape = probe_val.shape
                probe_layout.add(full_path, list(probe_shape))

        return probe_layout

    @staticmethod
    def _generate_continuous_function(
        backend: Type[MathBackend[Symbol]],
        block_map: dict[BlockId, Block[Any, Symbol]],
        routing: PyRoutingTable,
        layout: PyVectorLayout,
        probe_layout: PyProbeMapping,
        execution_plan: PyExecutionPlan,
    ) -> StepFnType[Symbol]:
        """生成连续动力学闭包函数"""
        # 捕获必要的引用
        contexts = execution_plan.contexts

        def step(
            t: Symbol,
            x_flat: Symbol,
            xd_flat: Symbol,
            u_flat: Symbol,
            p_flat: Symbol,
        ) -> tuple[Symbol, Symbol, Symbol, Symbol]:
            # 1. 初始化信号总线，注入系统输入 - 使用带形状的迭代器恢复原始形状
            signal_bus: SignalBus[Symbol] = {}
            for port_id, start, size, shape in layout.inputs:
                sliced = u_flat[start : start + size]
                signal_bus[port_id] = _reshape(backend, sliced, shape)

            # 2. 执行各 Block
            x_dot_bus: SignalBus[Symbol] = {}
            xd_next_bus: SignalBus[Symbol] = {}
            monitor_collection: dict[str, Symbol] = {}

            for ctx in contexts:
                block_id = ctx.block_id
                block = block_map[block_id]
                block.reset_probes()

                # 2.1 收集输入 (使用 BlockContext 的 input_routes)
                blk_u: SymbolGroup[Symbol] = SymbolGroup()
                for port_name, source_port_id in ctx.input_routes:
                    blk_u[port_name] = signal_bus[source_port_id]

                # 2.2 提取状态 (使用 BlockContext 的切片信息，带形状)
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

                # 2.3 计算输出
                blk_y = block.compute_outputs(t, blk_x, blk_xd, blk_u, blk_p)
                for port_name, port_id in ctx.output_ports:
                    if port_name in blk_y:
                        signal_bus[port_id] = blk_y[port_name]
                    else:
                        raise_missing_output_error(block.path, port_name)

                # 2.4 计算导数
                blk_dx = block.compute_derivatives(t, blk_x, blk_xd, blk_u, blk_p)
                for state_name, _, _, _ in ctx.state_slices:
                    if state_name in blk_dx:
                        state_port = block.states[state_name]
                        x_dot_bus[state_port.id] = blk_dx[state_name]
                    else:
                        raise_missing_derivative_error(block.path, state_name)

                # 2.5 计算离散更新
                blk_xd_next = block.compute_next_step(t, blk_x, blk_xd, blk_u, blk_p)
                for dstate_name, _, _, _ in ctx.discrete_state_slices:
                    if dstate_name in blk_xd_next:
                        dstate_port = block.discrete_states[dstate_name]
                        xd_next_bus[dstate_port.id] = blk_xd_next[dstate_name]
                    else:
                        raise_missing_next_state_error(block.path, dstate_name)

                # 2.6 收集探针
                for probe_name, val in block.probes.items():
                    monitor_collection[f"{block.path}::{probe_name}"] = val

            # 3. 组装结果
            # x_dot
            x_dot_parts = []
            for port_id, _, _, _ in sorted(
                layout.continuous_states, key=lambda x: x[1]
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
    def _generate_discrete_function(
        continuous_fn: StepFnType[Symbol], integrator: Integrator[Symbol]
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

            # 计算输出和离散更新
            _, xd_next, y_curr, monitor_curr = continuous_fn(t, x, xd, u, p)

            return x_next, xd_next, y_curr, monitor_curr

        return discrete_step
