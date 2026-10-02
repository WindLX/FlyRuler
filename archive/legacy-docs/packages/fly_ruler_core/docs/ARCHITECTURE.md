# FlyRuler Core Architecture

本文档描述 `fly_ruler_core` 的设计目标、模块边界、核心数据流、Python↔Rust FFI 交互边界与扩展约束，用于支持内核开发与架构讨论。

> 更新日期: 2026-07-21 | 状态: typed IR metadata + persistent artifacts + two-stage codegen

## 1. 设计目标

`fly_ruler_core` 的职责不是直接提供完整的仿真工作流，而是提供一个稳定、可分析、可绑定的建模核心。设计目标包括：

- 使用显式拓扑表达系统结构（层级化 System/Block/Port 图）
- 将分析、布局、调度从运行时逻辑中解耦到 Rust 编译管线
- Rust 负责正确性与性能；Python 负责用户 API 体验与后端适配
- 编译产物为 path-keyed 只读元数据，Python 运行时闭包直接消费

## 2. 分层结构

```text
User Code / fly_ruler_std（Python）
        │
        ▼
Python 声明层（@fr.system / @fr.block 装饰器 + 表达式构造）
        │  写入 PyIrBuilder
        ▼
═══════════════════ FFI 边界 ════════════════════
        │
        ▼
Rust 内核
  ├── model/      # 基础类型 + 拓扑图（DType, Dimension, Manifold, Topology）
  ├── ir/         # 中间表示（SystemIr, BlockIr, ExprNode, OpRegistry）
  ├── compiler/   # 编译管线（Check → Materialize → Route → Layout → Schedule → Plan → Artifact）
  ├── error.rs    # 统一错误类型
  └── ffi/        # PyO3 薄封装（PyIrBuilder, PyCompiler, PyCompiledPlan, ...）
        │
        ▼
═══════════════════ FFI 边界 ════════════════════
        │  返回 PyCompiledPlan（path-keyed 只读元数据）
        ▼
Python backend 编译层（compiler.py → PythonModuleGenerator → CompiledModel）
  ├── 结构生成（layout/Block/system/integrator/SO3 Jinja2 模板）
  ├── 显式表达式 lowering（NumPy/JAX 或 CasADi）
  ├── 生成的纯 Python 源码（unpack/pack helpers, block functions, system orchestration）
  ├── 平坦向量 ↔ 结构化 SymbolGroup 转换
  └── 内联 Butcher tableau 积分器（discrete_fn 返回单步积分）
        │
        └── CasADi CompiledModel 可继续生成 native Python / C++ / PX4 project
```

## 3. FFI 交互边界详解

这是本文档最重要的部分。FFI 边界将系统切分为两个明确的阶段，每个阶段有清晰的数据所有权和流向。

### 3.1 声明/Tracing 阶段（Python → Rust 写入）

用户通过 `@fr.system` / `@fr.block` 装饰器声明模型拓扑。所有声明调用都直接写入 Rust 侧的 `PyIrBuilder`，Python 侧不保存任何 IR 状态。

```
Python 用户代码                     Rust PyIrBuilder 方法
─────────────────────────────────  ──────────────────────────────
fr.input("u", (3,))             →  builder.add_input("u", [3])
fr.state("x", (6,))             →  builder.add_state("x", [6])
fr.param("K", (2,2))            →  builder.add_param("K", [2,2])
fr.output("y", x + u)           →  builder.add_output("y", expr_signal)
fr.dynamics({x: -x + u})        →  builder.add_dynamics(dict)
fr.connect(src, dst)             →  builder.add_connection(src, dst)
src >> dst                      →  builder._fr_rshift_connect(src, dst)
fr.export(pos=x, vel=v)        →  builder.add_system_output(...) × N
fr.math.sin(x)                   →  Rust expr("sin", x) → PySignal
x @ y                            →  PySignal.__matmul__ → Rust expr("matmul", ...)
fr.resource.interpolator(...)   →  builder.add_resource(...) → PyResource
```

**关键设计决策**：
- Python 侧 `PySignal` 是 Rust 表达式树的句柄，不是 Python 数据对象。所有算术操作（`+`, `-`, `*`, `@`, `T`, `[idx]`）直接在 Rust 侧构造 `ExprNode` 树。
- `BlockDefinition.__call__` 创建新的 tracing scope，`begin_block`/`end_block` 管理 Rust builder 状态。
- 复杂表达式（非简单 identity signal）自动触发 `auto_expr_block()`，在 Rust 侧合成匿名 Expr Block。
- `SystemIr::signal_index()` 递归索引根系统、Block 和任意层级 subsystem 的全部物理信号；绝对 path 是查询和连接的唯一身份，表达式节点携带的 dim/dtype 只用于一致性校验。
- **零 JSON 往返**：声明期间 IR 通过 PyO3 方法调用直接累积在 `PyIrBuilder.ir: SystemIr` 中，不经过序列化。
- **`>>` 操作符**（`PySignal::__rshift__`）是 `fr.connect()` 的语法糖，返回目标 signal 自身以支持链式连接。

### 3.2 编译阶段（Python → Rust → Python）

编译是单向的：Python 将 `PyIrBuilder` 传递给 Rust，Rust 返回 `PyCompiledPlan`。

```
Python                             Rust 编译管线
─────────────────────────────────  ──────────────────────────────────────
Compiler.compile(builder)
  │
  └─ PyCompiler.compile_from_builder(builder)
       │                               ┌─ [1] check::validate(&ir, &ops)
       │                               ├─ [2] materialize::materialize(&ir)
       │                               ├─ [3] RoutingTable::from_topology()
       │                               ├─ [4] VectorLayout::from_topology()
       │                               ├─ [5] ExecutionSchedule::from_topology()
       │                               ├─ [6] ExecutionPlan::from_analysis()
       │                               └─ [7] build_block_programs() + aggregate
       │                                      │
       └─ PyCompiledPlan ◄────────────────────┘
              │
              ├─ .routing          → PyConnectionPlan (sink_path → source_path)
              ├─ .layout           → PyVectorLayout (6 × SignalMapping + manifold_segments)
              ├─ .contexts         → [PyBlockContext] (按执行序)
              ├─ .*_plan           → PySlicePlan / PyVariableSpacePlan
              ├─ .block_programs   → {block_path: PyBlockProgram}
              ├─ .diagnostics_list → [PyDiagnostic]
              └─ .param_defaults   → {path: value}
```

**关键设计决策**：
- 所有编译产物使用 **path-keyed 字符串**（如 `"Root.block::port"`）而非 Rust 内部 slotmap ID。Python 不感知 `BlockId`/`PortId`。
- `PyBlockContext` 中的 slice（`(start, size, shape, name)` 元组）直接用于 Python 闭包中的平坦向量切片，无需额外查找。
- `PyExprNode` 表达式树是只读的——Python 求值器按照 kind 分发（`signal` / `expr` / `literal` / `list` / `resource`），通过 `get_op_spec()` 查找后端方法名。
- 编译产物是**不可变快照**：`PyCompiledPlan` 持有 `CompiledPlan`，Python 只读取，不修改。

### 3.3 执行阶段（纯 Python，CodeGen 生成，Rust 元数据只读）

执行阶段完全在 Python 侧。CodeGen 后端将 `PyCompiledPlan` 编译为纯 Python 源码，
通过 `exec()` 提取 callable，**无数值数据跨越 FFI 边界**：

```python
# CodeGen 生成的 continuous_fn 结构（简化示意）


def continuous_fn(t, x_flat, xd_flat, u_flat, p_flat, resource_data=None):
    # Unpack flat vectors → signal_bus (生成的内联代码)
    signal_bus = {}
    _unpack_x(signal_bus, x_flat)  # 展开连续状态
    _unpack_u(signal_bus, u_flat)  # 展开输入
    _unpack_p(signal_bus, p_flat)  # 展开参数

    # Phase 1: state-dependent outputs（生成的内联 block 调用）
    _phase1_root__block(signal_bus, p_flat, resource_data)

    # Phase 2: input-dependent outputs + dynamics（生成的内联 block 调用）
    xdot_flat, xd_next_flat, y_flat, effects_flat = _phase2_root__block(
        signal_bus, x_flat, xd_flat, p_flat, resource_data
    )

    return xdot_flat, xd_next_flat, y_flat, effects_flat
```

**关键设计决策**：
- **CodeGen-first**：不再有 AST 解释执行。所有运行时逻辑内联为生成的 Python 源码。
- 三个 backend 由一个显式 `PythonModuleGenerator` 生成结构；NumPy/JAX 共用 NumPy-like expression lowerer，CasADi 使用独立 lowerer，不通过 subclass hook 或多重继承改变行为。
- Rust 不参与执行——不需要 GIL 持有、不涉及 numpy 内存传递。
- `get_op_spec(op_name)` 仅在源码生成期读取 registry；生成模块执行时没有 Rust FFI 调用。

### 3.4 跨边界对象总览

| 方向        | 阶段   | 跨边界的对象                 | 说明                                       |
| ----------- | ------ | ---------------------------- | ------------------------------------------ |
| Python→Rust | 声明   | `PySignal`, `PyResource`     | 表达式树句柄，按需创建                     |
| Python→Rust | 声明   | `PyIrBuilder` 方法调用       | `add_input`, `add_connection`, ...         |
| Python→Rust | 编译   | `PyIrBuilder` (整个 builder) | `PyCompiler.compile_from_builder(builder)` |
| Rust→Python | 编译   | `PyCompiledPlan`             | 完整编译产物（只读）                       |
| Rust→Python | 编译   | `PyBlockContext[]`           | 每块执行上下文（path, slices, routes）     |
| Rust→Python | 编译   | `PyBlockProgram[]`           | 每块表达式程序（PyExprNode 树）            |
| Rust→Python | 编译   | `PyVectorLayout`             | 6 路 SignalMapping + typed manifold segments |
| Rust→Python | 编译   | `PyConnectionPlan`           | 路由表（sink→source）                      |
| Rust→Python | 编译   | `PySlicePlan` × 6            | 平坦向量切片方案                           |
| Rust→Python | 编译   | `PyVariableSpacePlan` × 6    | 变量空间元数据（refs + defaults）          |
| Rust→Python | 生成期 | `get_op_spec(op)`            | lowering 读取经过 capability 审查的操作信息 |

### 3.5 不跨越 FFI 边界的内容

| 对象                            | 原因                                               |
| ------------------------------- | -------------------------------------------------- |
| 数值数组（numpy/CasADi/JAX）    | 编译产物只描述布局，数值在 Python 闭包内流动       |
| `BlockId`, `PortId`, `SystemId` | 编译时转换为稳定 path 字符串                       |
| `MathBackend` 实现              | Rust 核不知后端存在；通过 `get_op_spec` 按名分发   |
| 积分器运行时类                  | 已移除 — 积分器在 codegen 时内联为 Butcher tableau |
| `VariableSpace`                 | Python 侧从 `PyVariableSpacePlan` 构建             |

## 4. 核心实体模型

### System

System 是层级化容器。`Topology` 通过 `SystemId` 父子关系支持嵌套子系统：

- `SystemData { parent: Option<SystemId>, children_systems: Vec<SystemId>, children_blocks: Vec<BlockId> }`
- 每个 System 可暴露 SystemInput/SystemOutput 端口（通过 Proxy Port 机制连接到内部 Block）
- `@fr.system` 嵌套调用自动创建子系统（`PyIrBuilder.begin_subsystem()` / `end_subsystem()`）

### Block

Block 是最小计算单元。

- 端口类型：Input, Output(State/Input dependent), State(Manifold), DiscreteState, Parameter
- Block 声明通过 Rust `BlockInterface::from_block_ir()` 自动分类：`OutputSource::State` → Phase 1（可并行），`OutputSource::Input` → Phase 2（需拓扑序）
- 参数端口支持 `default_value`，由 Rust 编译产物携带，Python `build_p()` 缺失参数时使用

### 匿名 Block

为减少样板代码，复杂表达式自动通过 `auto_expr_block()` 降级为合成 Expr Block。匿名块在拓扑、路由、布局、调度上与普通 Block 完全等价。合成块从创建时就使用当前 System/subsystem 的完整路径，每个 synthetic input 显式保存原始 source path 并生成 connection；连接语义不会编码在 description 等展示字段中。未知信号、重复 path、表达式元数据冲突和缺失输出元数据会在 `fr.export()`/`fr.connect()` 声明期直接报错，不进行 Scalar fallback。

完整的触发条件、IR 查询、lowering、subsystem 作用域、调度和错误诊断见 [`AUTO_EXPR_BLOCK.md`](AUTO_EXPR_BLOCK.md)。

### Port

Port 统一表示 7 种端口类型（`PortKind` 枚举）。属性包括名称、维度（Scalar/Vector/Matrix）、数据类型（Float/Bool）、Manifold（Euclidean/SO3）、所属者、单位、描述。

### Topology

Topology 是核心协调器，维护：
- 所有实体的 SlotMap 注册表（O(1) 访问）
- 连接关系（支持跨系统）
- 层级关系（System 父子树）
- Proxy Port 自动解析（`resolve_source()`）

## 5. 编译管线（Rust 7 步管道）

```text
compile_system_ir_inner(system_ir)  [ffi/compiled.rs]

  ├─[1] check::validate(&system_ir, &ops)          → Vec<Diagnostic>
  │     └─ 子系统递归 IR → 展平为 flat IR → 8 类检查
  │     └─ IrSignalIndex → 路径存在性、连接兼容性与重复 path 检查共享同一元数据源
  │     └─ 有 Error → 短路返回
  │
  ├─[2] materialize::materialize(&system_ir)       → MaterializationResult
  │     └─ 双路径：has_subsystems() → 递归 materialize_system()
  │               无子系统 → 原 flat 路径（向后兼容）
  │
  ├─[3] RoutingTable::from_topology()               → 代理链解析
  ├─[4] VectorLayout::from_topology()               → 平坦向量布局
  ├─[5] ExecutionSchedule::from_topology()          → Tarjan SCC 拓扑排序
  ├─[6] ExecutionPlan::from_analysis()              → BlockContext[] + SlicePlan[]
  └─[7] build_probe_layout() + build_block_programs() → CompiledPlan
```

两级执行模型：
- **Phase 1**：state-dependent outputs（无依赖顺序约束，可并行）
- **Phase 2**：input-dependent outputs（按拓扑序执行，有调度边）

## 6. 数据流视角

从建模到运行时准备，整体数据流如下：

1. 用户在 Python 侧用 `@fr.system` / `@fr.block` 声明系统拓扑
2. 所有声明调用通过 PyO3 写入 Rust `PyIrBuilder`，表达式树在 Rust 侧构造
3. `PyCompiler.compile_from_builder()` 在 Rust 侧完成全部拓扑分析
4. `PyCompiledPlan` 返回 Python 侧，携带所有 path-keyed 执行元数据
5. Python `compiler.py` 消费 plan，通过 CodeGen backend + Jinja2 模板生成纯 Python 源码（NumPy/CasADi/JAX）
6. 生成的源码中有 `continuous_fn` / `constrain_fn` / `discrete_fn`；`discrete_fn` 内联 Butcher tableau 积分器返回单步积分 `(x_next, xd_next, y, effects)`，支持 Euler / Midpoint / Heun / RK4 / Bogacki-Shampine / Dormand-Prince 5/8
7. 约束在积分后通过 `constrain_fn` 施加；JAX 后端生成单步 JAX 函数
8. 记录器将结果输出为 Parquet 等外部格式

SO3 状态有两种 codegen 积分策略，由 `CompilerSpec.so3_integrator` 选择：

1. 默认 `"rkmk"` 使用 Lie-group RKMK；quaternion 执行 `q_next = q ⊗ Exp_q(phi)`，rotation matrix 执行 `R_next = R @ Exp_R(phi)`。
2. `"projected"` 先做欧氏更新，再分别用单位范数或 modified Gram–Schmidt 投影回 SO3。

SO3 存储表示由状态 shape 唯一决定：`(4,)` 是 scalar-first quaternion，`(3, 3)` 是 row-major body→NED rotation matrix。`fr.dynamics` 对两种表示都提供 3 维 body-frame 切空间导数。编译布局只通过 typed `manifold_segments_plan` 暴露 path、representation 及 storage/tangent slices。

`fly_ruler_core` 覆盖第 2 到第 6 步之间的 Rust 编译与 CodeGen 源码生成。

## 7. 扩展原则

### 新增 FFI 暴露

新增绑定时优先暴露稳定抽象（path-keyed 字符串 + 只读 getter），而不是直接映射内部实现细节（PortId / slotmap）。

### 新增类型

如果新增维度类型、端口语义或分析元数据，需要同时考虑：
- Rust 数据结构定义（含 serde）
- `_core.pyi` 类型桩更新
- Python 包装层接口（如有包装逻辑）
- 现有测试覆盖（Rust + Python）

### 新增分析步骤

新增分析步骤时建议满足：
- 输入和输出明确
- 不污染 `Topology` 的原始结构语义
- 可独立测试
- 能与现有编译流程清晰组合

### FFI 边界原则

- **Rust 侧拥有所有权**：编译产物在 Rust 侧分配，Python 持有只读引用（PyO3 引用计数）
- **Path-keyed 字符串**：所有 Python 可见接口使用 `"Root.block::port"` 格式的稳定路径
- **无数值跨越**：编译阶段不传递数值数组；运行时 `get_op_spec` 是唯一例外
- **薄封装**：`ffi/` 模块只做类型适配，不包含业务逻辑

## 8. 非目标

以下能力不属于 `fly_ruler_core` 的职责边界：

- 标准物理模型库（属于 `fly_ruler_std`）
- Parquet 数据浏览（属于 `fly_ruler_plot`）
- Web 界面（属于 `fly_ruler_graph` / `fly_ruler_plot`）
- 自动微分和 JIT 编译（由 CodeGen 后端生态提供，如 CasADi/JAX）
- 面向最终用户的完整项目脚手架

这些能力分别由 `fly_ruler_std`、`fly_ruler_plot`、`fly_ruler_graph` 或上层工具承担。

## 9. 开发建议

- 结构变更优先补 Rust 单元测试
- Python 绑定变更同步补 Python 接口测试 + 更新 `_core.pyi` 类型桩
- 参数默认值、向量构建等 Python 层行为优先补 `test_compiler.py`
- 任何布局、调度、路由变更都应从行为角度补回归用例
- 更新架构时，先改 `ARCHITECTURE.md`（详细分析），再改 `docs/ARCHITECTURE.md`（设计概述），最后同步 VitePress 文档站
