from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Type, Generic, Literal, Any

from ..core import Mou, MathBackend, Block, System
from ..core.exceptions import (
    PortError,
    ConnectionError,
    CompilationError,
    DerivativeMissingError,
    BackendError,
)

from .layout import VectorLayout
from .graph import ExecutionGraph
from .integrator import Integrator, create_integrator, IntegratorType

InitializeFnType = Callable[[Mou], tuple[Mou, Mou]]

StepFnType = Callable[
    [Mou, Mou, Mou, Mou, Mou],
    tuple[Mou, Mou, Mou, Mou],
]


@dataclass
class CompiledModel(Generic[Mou]):
    """
    编译产物容器。
    包含用于执行仿真的函数和用于解析数据的布局信息。
    """

    # 0. 初始化函数
    # Signature: (p) -> (x_init, xd_init)
    initial_fn: InitializeFnType

    # 1. 连续动力学函数
    # Signature: (t, x, xd, u, p) -> (x_dot, xd_next, y, monitor)
    continuous_fn: StepFnType

    # 2. 离散步进函数
    # Signature: (t, x, xd, u, p) -> (x_next, xd_next, y, monitor)
    # 其中 x_next 是积分后的状态，y 是当前时刻输出
    discrete_fn: StepFnType

    # 布局管理器 (用于 flat vector <-> struct dict 转换)
    x_layout: VectorLayout
    xd_layout: VectorLayout
    u_layout: VectorLayout
    p_layout: VectorLayout
    y_layout: VectorLayout  # 系统输出布局

    # 调试探针布局 (monitor)
    monitor_layout: VectorLayout

    # 执行顺序 (用于调试)
    graph: ExecutionGraph
    execution_order: list[str]
    dt: float  # 编译时使用的时间步长
    backend: Type[MathBackend[Mou]]

    def build_x(self, x_map: dict[str, Mou]) -> Mou:
        """根据结构化字典构建连续状态扁平向量"""
        return self.x_layout.flatten_structure(self.backend, x_map)

    def get_x(self, x_flat: Mou) -> dict[str, Mou]:
        """根据扁平向量还原连续状态结构化字典"""
        return self.x_layout.unflatten_structure(self.backend, x_flat)

    def build_xd(self, xd_map: dict[str, Mou]) -> Mou:
        """根据结构化字典构建离散状态扁平向量"""
        return self.xd_layout.flatten_structure(self.backend, xd_map)

    def get_xd(self, xd_flat: Mou) -> dict[str, Mou]:
        """根据扁平向量还原离散状态结构化字典"""
        return self.xd_layout.unflatten_structure(self.backend, xd_flat)

    def build_u(self, u_map: dict[str, Mou]) -> Mou:
        """根据结构化字典构建输入扁平向量"""
        return self.u_layout.flatten_structure(self.backend, u_map)

    def get_u(self, u_flat: Mou) -> dict[str, Mou]:
        """根据扁平向量还原输入结构化字典"""
        return self.u_layout.unflatten_structure(self.backend, u_flat)

    def build_p(self, p_map: dict[str, Mou]) -> Mou:
        """根据结构化字典构建参数扁平向量"""
        return self.p_layout.flatten_structure(self.backend, p_map)

    def get_p(self, p_flat: Mou) -> dict[str, Mou]:
        """根据扁平向量还原参数结构化字典"""
        return self.p_layout.unflatten_structure(self.backend, p_flat)

    def get_y(self, y_flat: Mou) -> dict[str, Mou]:
        """根据扁平向量还原输出结构化字典"""
        return self.y_layout.unflatten_structure(self.backend, y_flat)

    def get_monitor(self, mon_flat: Mou) -> dict[str, Mou]:
        """根据扁平向量还原监控探针结构化字典"""
        return self.monitor_layout.unflatten_structure(self.backend, mon_flat)

    # =========================================================
    # CasADi 增强功能: Function & Codegen
    # =========================================================

    def export_casadi_function(
        self,
        name: str = "step_fn",
        target: Literal["discrete", "continuous", "initial"] = "discrete",
    ) -> Any:  # Returns casadi.Function
        """
        [CasADi Only] 将模型导出为 casadi.Function 对象。
        """
        if "casadi" not in self.backend.__name__.lower():
            raise BackendError(
                "CasADi Function export is only supported for CasadiBackend.",
                f"Backend: {self.backend.__name__}",
            )

        # 准备输入形状 (根据 Layout)
        # 签名: (t, x, xd, u, p)
        input_shapes = [
            (1, 1),  # t
            (self.x_layout.total_size, 1),
            (self.xd_layout.total_size, 1),
            (self.u_layout.total_size, 1),
            (self.p_layout.total_size, 1),
        ]
        input_names = ["t", "x", "xd", "u", "p"]

        # 输出名
        # 签名: (x_next/dot, xd_next, y, monitor)
        output_names = ["res_x", "res_xd", "res_y", "res_mon"]

        match target:
            case "discrete":
                fn = self.discrete_fn
                input_indexes = [0, 1, 2, 3, 4]
                output_indexes = [0, 1, 2, 3]
            case "continuous":
                fn = self.continuous_fn
                input_indexes = [0, 1, 2, 3, 4]
                output_indexes = [0, 1, 2, 3]
            case "initial":
                fn = self.initial_fn
                input_indexes = [4]
                output_indexes = [0, 1]
            case _:
                raise BackendError(
                    f"Unknown target for export_casadi_function: {target}",
                    f"Backend: {self.backend.__name__}",
                )

        input_shapes = [input_shapes[i] for i in input_indexes]
        input_names = [input_names[i] for i in input_indexes]
        output_names = [output_names[i] for i in output_indexes]

        # 调用后端辅助方法
        # 这里的 self.backend 实际上是 CasadiBackend 类
        return self.backend.to_function(  # type: ignore
            name, fn, input_shapes, input_names, output_names
        )

    def export_c_code(
        self,
        filename: str = "model_step.c",
        target: Literal["discrete", "continuous", "initial"] = "discrete",
        options: dict | None = None,
    ):
        """
        [CasADi Only] 生成包含模型逻辑的 C 代码。
        这通常用于嵌入式部署或 S-Function 生成。
        """
        # 1. 先转为 Function
        name = filename.split(".")[0]
        ca_func = self.export_casadi_function(name, target)

        # 2. 调用生成
        self.backend.generate_c_code(ca_func, filename, options)  # type: ignore
        print(f"[CasADi] C code generated at: {filename}")


class Compiler(Generic[Mou]):
    """
    FlyRuler 编译器。
    将 System 对象转换为可执行的数学函数。
    """

    def __init__(self, system: System[Mou]):
        self.system = system

        # 布局管理器
        self.x_layout = VectorLayout()  # 连续状态
        self.xd_layout = VectorLayout()  # 离散状态
        self.u_layout = VectorLayout()  # 外部输入
        self.p_layout = VectorLayout()  # 静态参数
        self.y_layout = VectorLayout()  # 系统输出

        # 内部状态
        self.blocks: dict[str, Block[Mou, Any]] = {}
        self.execution_order: list[str] = []
        # 结构: { 'target_block_name': { 'target_port_name': 'source_signal_key' } }
        self.routing_table: dict[str, dict[str, str]] = {}

    def compile(
        self,
        backend: Type[MathBackend[Mou]],
        dt: float,
        method: IntegratorType = "rk4",
    ) -> CompiledModel[Mou]:
        """
        执行编译流程。

        Args:
            backend: 目标数学后端 (CasadiBackend 或 JaxBackend)
        """
        # 1. 扁平化系统结构 (只支持单层 System)
        self.blocks = self.system.subsystems

        # 2.1 构建内存布局 (Layouts)
        self._build_layouts()
        # 2.2 构建路由表
        self._build_routing_table()

        # 3. 构建依赖图并排序
        graph = ExecutionGraph(self.system)
        self.execution_order = graph.get_execution_order()

        # 4. 模拟执行一次以构建 Monitor/Probe 布局
        #    因为 Probe 是在 compute 内部动态调用的，我们需要“假运行”一次来探测它们。
        #    这一步通常使用 backend 的符号变量进行。
        monitor_layout = self._trace_probes(backend)

        # 5. 生成初始化函数 (Closure 0)
        initial_fn = self._generate_initial_function(backend)

        # 6. 生成核心连续函数 (Closure 1)
        continuous_fn = self._generate_continuous_function(backend, monitor_layout)

        # 7. 生成离散步进函数 (Closure 2)
        #    需要先扫描流形状态
        manifold_indices = self._scan_manifolds(backend)
        integrator = create_integrator(method, backend, dt, manifold_indices)

        discrete_fn = self._generate_discrete_function(continuous_fn, integrator)

        return CompiledModel(
            initial_fn=initial_fn,
            continuous_fn=continuous_fn,
            discrete_fn=discrete_fn,
            x_layout=self.x_layout,
            xd_layout=self.xd_layout,
            u_layout=self.u_layout,
            p_layout=self.p_layout,
            y_layout=self.y_layout,
            graph=graph,
            monitor_layout=monitor_layout,
            execution_order=self.execution_order,
            dt=dt,
            backend=backend,
        )

    def _build_layouts(self):
        """扫描所有 Block，注册变量到对应的 VectorLayout"""

        # 1. 扫描子 Block 的状态和参数
        for name, block in self.blocks.items():
            # 连续状态 x
            for key, spec in block.states.items():
                path = f"{name}.{key}"
                self.x_layout.add(path, spec.shape)

            # 离散状态 x_d
            for key, spec in block.discrete_states.items():
                path = f"{name}.{key}"
                self.xd_layout.add(path, spec.shape)

            # 参数 p
            for key, spec in block.params.items():
                path = f"{name}.{key}"
                self.p_layout.add(path, spec.shape, spec.default)

        # 2. 扫描 System 自身的输入 (Inputs)
        # System 的 inputs 定义了整个模型的边界输入 u
        for key, spec in self.system.inputs.items():
            # 这里 path 直接用 key，因为是顶层输入
            self.u_layout.add(key, spec.shape)

        # 3. 扫描 System 自身的输出 (Outputs)
        # System 的 outputs 定义了整个模型的边界输出 y
        for key, spec in self.system.outputs.items():
            self.y_layout.add(key, spec.shape)

    def _build_routing_table(self):
        """预计算所有端口的数据来源"""

        # 1. 处理 System 外部输入映射 (Input Map)
        # 逻辑：外部输入 -> 内部 Block 端口
        for sys_port, (tgt_blk, tgt_port) in self.system.input_map.items():
            if tgt_blk not in self.routing_table:
                self.routing_table[tgt_blk] = {}
            # 信号总线中的 key 直接就是 sys_port (在 step 函数开头被注入)
            self.routing_table[tgt_blk][tgt_port] = sys_port

        # 2. 处理内部连接 (Connections)
        # 逻辑：Block A 输出 -> Block B 输入
        for conn in self.system.connections:
            if conn.tgt_block not in self.routing_table:
                self.routing_table[conn.tgt_block] = {}

            source_key = f"{conn.src_block}.{conn.src_port}"
            self.routing_table[conn.tgt_block][conn.tgt_port] = source_key

    def _gather_block_inputs(
        self,
        block: Block[Mou, Any],
        signal_map: dict[str, Mou],
        backend: Type[MathBackend[Mou]],
    ) -> dict[str, Mou]:
        inputs = {}
        # 直接查表，无需遍历
        block_routing = self.routing_table.get(block.name, {})

        for port_name, source_key in block_routing.items():
            if source_key in signal_map:
                inputs[port_name] = signal_map[source_key]
            else:
                # 这里的 Error 更有意义：说明路由表建立了，但信号没生成
                # 意味着拓扑排序可能错了，或者是未连接的 System Input
                raise ConnectionError(
                    f"Signal '{source_key}' missing for {block.name}.{port_name}",
                    context="Block Input Gathering",
                )

        # 检查未连接端口
        for port_name, spec in block.inputs.items():
            if port_name not in inputs:
                if spec.optional:
                    inputs[port_name] = backend.zeros(spec.shape)
                else:
                    raise PortError(
                        f"Port '{port_name}' of block '{block.name}' is NOT connected.\n"
                        f"Please connect it or mark it as optional in declaration.",
                        context="Block Input Gathering",
                    )

        return inputs

    def _trace_probes(self, backend: Type[MathBackend[Mou]]) -> VectorLayout:
        """
        使用 Dummy 数据执行一次以探测 Probe 结构。
        """
        monitor_layout = VectorLayout()

        # 1. 构造 Dummy 输入 (全 0)
        # 为什么用全 0？
        # CasADi: 0 是合法的 DM/SX，不会引入复杂表达式。
        # JAX: 0 是合法的 Array。只要代码里没有 1/x 且 x=0 的硬编码，通常能跑通 Trace。
        # 如果模型中有 log(x) 或 1/x，输入 0 会导致 NaN/Inf。
        # 对于 JAX tracing 来说，NaN 是允许的，只要不用于 bool(NaN) 判断。
        # 也可以考虑用 0.1 或 1.0 以防万一，但 0 最通用。

        t_dummy = backend.vector([0.0])
        x_dummy = backend.zeros((self.x_layout.total_size,))
        xd_dummy = backend.zeros((self.xd_layout.total_size,))
        u_dummy = backend.zeros((self.u_layout.total_size,))
        p_dummy = backend.zeros((self.p_layout.total_size,))

        # 解包
        x_map = self.x_layout.unflatten_structure(backend, x_dummy)
        xd_map = self.xd_layout.unflatten_structure(backend, xd_dummy)
        u_map = self.u_layout.unflatten_structure(backend, u_dummy)
        p_map = self.p_layout.unflatten_structure(backend, p_dummy)

        signal_map = {}
        # 注入 System Inputs
        for key, val in u_map.items():
            signal_map[key] = val

        # 2. 模拟执行
        for blk_name in self.execution_order:
            block = self.blocks[blk_name]
            block.reset_probes()

            # 使用前面实现的 routing table 机制获取输入
            # 在 Trace 阶段，如果输入缺失，我们可以宽容地补零，只为了跑通流程
            try:
                blk_u = self._gather_block_inputs(block, signal_map, backend)
            except Exception:
                # 如果 Trace 阶段 gather 失败，手动补零以继续探测
                blk_u = {k: backend.zeros(s.shape) for k, s in block.inputs.items()}

            blk_x = {k: x_map[f"{blk_name}.{k}"] for k in block.states}
            blk_xd = {k: xd_map[f"{blk_name}.{k}"] for k in block.discrete_states}
            blk_p = {k: p_map[f"{blk_name}.{k}"] for k in block.params}

            try:
                # 执行计算，捕获副作用
                # 即使计算结果是 NaN，只要结构出来了就行
                block.compute_outputs(t_dummy, blk_x, blk_xd, blk_u, blk_p)
                block.compute_derivatives(t_dummy, blk_x, blk_xd, blk_u, blk_p)
                block.compute_next_step(t_dummy, blk_x, blk_xd, blk_u, blk_p)
            except Exception as e:
                # 如果 Trace 失败，这通常意味着模型代码里有依赖数值的控制流 (JAX)
                # 或者极其严重的计算错误。
                # 我们抛出一个带有上下文的编译错误。
                raise CompilationError(
                    f"Failed to trace block '{blk_name}' for probes. \n"
                    f"Possible cause: Used Python control flow (if/else) depending on inputs/states. \n"
                    f"Details: {str(e)}",
                    context=f"Block: {blk_name}",
                ) from e

            # 3. 记录 Probe 结构
            for probe_name, probe_val in block.get_probes().items():
                full_path = f"{blk_name}.{probe_name}"
                shape = probe_val.shape
                monitor_layout.add(full_path, shape)

        return monitor_layout

    def _scan_manifolds(self, backend: Type[MathBackend[Mou]]) -> list[Mou]:
        """
        扫描 x_layout 和 Block 定义，寻找需要流形处理的状态索引。
        """
        manifold_indices = []

        for name, block in self.blocks.items():
            for state_key, state_spec in block.states.items():
                if state_spec.manifold == "quaternion":
                    # 获取该状态在全局向量中的切片
                    path = f"{name}.{state_key}"
                    sl = self.x_layout.get_slice(path)
                    # 转换为索引列表
                    indices = backend.vector(list(range(sl.start, sl.stop)))
                    manifold_indices.append(indices)

        return manifold_indices

    def _generate_initial_function(
        self, backend: Type[MathBackend[Mou]]
    ) -> InitializeFnType:
        """
        生成初始化函数。该函数负责根据参数生成初始状态。
        """

        def initial_fn(p_flat: Mou) -> tuple[Mou, Mou]:
            # 解包参数
            p_map = self.p_layout.unflatten_structure(backend, p_flat)

            x_init_parts = {}
            xd_init_parts = {}

            for blk_name in self.execution_order:
                block = self.blocks[blk_name]

                # 提取该 Block 的参数
                blk_p = {k: p_map[f"{blk_name}.{k}"] for k in block.params}
                initial_vals = block.initialize(blk_p)

                # 获取初始连续状态
                for state_key, state_spec in block.states.items():
                    path = f"{blk_name}.{state_key}"
                    x_init_parts[path] = backend.asarray(initial_vals["x"][state_key])

                # 获取初始离散状态
                for dstate_key, dstate_spec in block.discrete_states.items():
                    path = f"{blk_name}.{dstate_key}"
                    xd_init_parts[path] = backend.asarray(
                        initial_vals["xd"][dstate_key]
                    )

            # 打包为扁平向量
            x_init_flat = self.x_layout.flatten_structure(backend, x_init_parts)
            xd_init_flat = self.xd_layout.flatten_structure(backend, xd_init_parts)

            return x_init_flat, xd_init_flat

        return initial_fn

    def _generate_continuous_function(
        self, backend: Type[MathBackend[Mou]], monitor_layout: VectorLayout
    ) -> StepFnType:
        """
        生成闭包函数。该函数包含了整个系统的计算逻辑。
        """

        def step(
            t: Mou,
            x_flat: Mou,
            xd_flat: Mou,
            u_flat: Mou,
            p_flat: Mou,
        ):

            # --- 1. 解包 (Unflatten) ---
            # 将扁平向量还原为 {path: value} 字典
            x_map = self.x_layout.unflatten_structure(backend, x_flat)
            xd_map = self.xd_layout.unflatten_structure(backend, xd_flat)
            u_map = self.u_layout.unflatten_structure(backend, u_flat)
            p_map = self.p_layout.unflatten_structure(backend, p_flat)

            # --- 2. 初始化信号总线 (Signal Bus) ---
            signal_map: dict[str, Mou] = {}

            # 将外部输入 u 放入信号总线
            # System 的 Input 端口名直接作为 Key
            for key, val in u_map.items():
                signal_map[key] = val

            # --- 3. 拓扑执行 (Execution Loop) ---

            # 临时存储所有 Block 的状态导数和离散更新
            x_dot_collection = {}  # {full_path: val}
            xd_next_collection = {}  # {full_path: val}
            monitor_collection = {}  # {full_path: val}

            for blk_name in self.execution_order:
                block = self.blocks[blk_name]
                block.reset_probes()

                # 3.1 提取该 Block 所需的输入
                #     根据 System.connections 查找 signal_map
                blk_u = self._gather_block_inputs(block, signal_map, backend)

                # 3.2 提取状态和参数
                blk_x = {k: x_map[f"{blk_name}.{k}"] for k in block.states}
                blk_xd = {k: xd_map[f"{blk_name}.{k}"] for k in block.discrete_states}
                blk_p = {k: p_map[f"{blk_name}.{k}"] for k in block.params}

                # 3.3 计算输出 y = h(...)
                blk_y = block.compute_outputs(t, blk_x, blk_xd, blk_u, blk_p)

                #     将输出发布到信号总线
                for port_name, val in blk_y.items():
                    # 命名约定: "block_name.port_name"
                    signal_map[f"{blk_name}.{port_name}"] = val

                # 3.4 计算动态 dx = f(...)
                blk_dx = block.compute_derivatives(t, blk_x, blk_xd, blk_u, blk_p)

                #     收集导数 (添加前缀以匹配 layout path)
                for state_name, val in blk_dx.items():
                    x_dot_collection[f"{blk_name}.{state_name}"] = val

                # 3.5 计算离散更新 xd_next = g(...)
                blk_xd_next = block.compute_next_step(t, blk_x, blk_xd, blk_u, blk_p)

                #     收集离散状态更新
                for dstate_name, val in blk_xd_next.items():
                    xd_next_collection[f"{blk_name}.{dstate_name}"] = val

                # 3.6 收集探针 (Monitor)
                for probe_name, val in block.get_probes().items():
                    monitor_collection[f"{blk_name}.{probe_name}"] = val

            # --- 4. 组装结果 (Pack Results) ---

            # 4.1 组装状态导数 x_dot (按照 x_layout 顺序)
            #     如果某个状态没有被 compute_dynamics 更新，抛出错误
            x_dot_parts = {}
            for path, _ in self.x_layout.items():
                if path not in x_dot_collection:
                    # 解析出这是哪个 Block 的责任
                    blk_name, state_name = path.rsplit(".", 1)
                    raise DerivativeMissingError(
                        f"Derivative for state '{state_name}' in block '{blk_name}' was NOT computed.\n"
                        f"Ensure 'compute_dynamics' returns a value for every declared state.",
                        context=f"Block: {blk_name}",
                    )
                x_dot_parts[path] = x_dot_collection[path]
            x_dot_flat = self.x_layout.flatten_structure(backend, x_dot_parts)

            # 4.2 组装离散状态更新 xd_next
            #     如果没有更新，保持原值 (Hold)
            xd_next_parts = {}
            for path, _ in self.xd_layout.items():
                if path in xd_next_collection:
                    xd_next_parts[path] = xd_next_collection[path]
                else:
                    # Hold previous value
                    xd_next_parts[path] = xd_map[path]  # 复用解包后的值
            xd_next_flat = self.xd_layout.flatten_structure(backend, xd_next_parts)

            # 4.3 组装系统输出 y
            #     System 的 outputs 是对内部信号的引用
            y_parts = {}
            #     System 类需要维护 output_map: sys_port -> (blk_name, blk_port)
            #     我们在 System 类中通过 expose_output 实现了 _output_map
            for sys_port, (blk_name, blk_port) in self.system.output_map.items():
                signal_key = f"{blk_name}.{blk_port}"
                if signal_key in signal_map:
                    y_parts[sys_port] = signal_map[signal_key]
                else:
                    raise ConnectionError(
                        f"System output '{sys_port}' mapped to '{signal_key}' which was not produced.",
                        context="System Output Assembly",
                    )
            y_flat = self.y_layout.flatten_structure(backend, y_parts)

            # 4.4 组装探针 Monitor
            monitor_flat = monitor_layout.flatten_structure(backend, monitor_collection)

            return x_dot_flat, xd_next_flat, y_flat, monitor_flat

        return step

    def _generate_discrete_function(
        self, continuous_fn: StepFnType, integrator: Integrator[Mou]
    ) -> StepFnType:
        """
        基于连续函数和积分器，生成离散步进函数。
        """

        def discrete_step(
            t: Mou,
            x: Mou,
            xd: Mou,
            u: Mou,
            p: Mou,
        ):
            # --- 1. 积分连续状态 (Integrate Continuous States) ---

            # 定义适配器: Integrator 只接受 f(t, x) -> dx
            # 我们利用闭包固定住 xd, u, p
            def ode_adapter(t_inner: Mou, x_inner: Mou) -> Mou:
                # 调用连续函数获取导数
                # 注意：这里会有一定的计算浪费，因为 continuous_fn 还会计算 y 和 xd_next
                # 但在 CasADi (Symbolic) 中，未使用的输出对应的计算图分支会被剪枝 (Dead Code Elimination)。
                # 在 JAX 中，如果 jit 编译，编译器通常也能优化掉未使用的输出计算。
                # 所以这种复用是安全的且可维护的。
                dx, _, _, _ = continuous_fn(t_inner, x_inner, xd, u, p)
                return dx

            # 计算 x(t + dt)
            x_next = integrator.step(t, x, ode_adapter)

            # --- 2. 计算代数输出和离散状态更新 (Compute Outputs & Discrete Update) ---

            # 通常输出 y[k] 和离散状态更新 xd[k+1] 是基于当前状态 x[k] 的
            # 所以我们再次调用 continuous_fn (或者如果为了性能，可以拆分函数，但在 V1 保持复用)
            _, xd_next, y_curr, monitor_curr = continuous_fn(t, x, xd, u, p)

            # 返回结果: (x_new, xd_new, y_curr, monitor_curr)
            return x_next, xd_next, y_curr, monitor_curr

        return discrete_step
