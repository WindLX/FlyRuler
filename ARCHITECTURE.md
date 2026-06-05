# fly_ruler_core 架构深度分析文档

> 更新日期: 2026-06-04
> 状态: 重构 Phase 0-5 + 子系统层级重构完成；P1/P2/P3/P5/P8 已完成；剩余项见 §7
> 覆盖: `src/` 下全部 Rust 源码模块（约 14,200 行）

---

## 目录

1. [当前目录结构](#一当前目录结构)
2. [依赖图与层间关系](#二依赖图与层间关系)
3. [编译管线详解](#三编译管线详解)
4. [实体体系](#四实体体系)
5. [命名约定与分层设计](#五命名约定与分层设计)
6. [跨层数据流](#六跨层数据流)
7. [现存问题与下一步重构](#七现存问题与下一步重构)
8. [模块规模统计](#八模块规模统计)

---

## 一、当前目录结构

```text
src/
├── ids.rs                    # crate-level BlockId, SystemId, PortId (slotmap 世代索引)
├── error.rs                  # FlyRulerError + FlyRulerResult + IntoPyResult
├── lib.rs                    # pub mod compiler/error/ffi/ids/ir/model + #[pymodule] _core
│
├── model.rs                  # pub mod entity; mod ids; mod topology; pub mod types; + 重导出
├── model/                    # 基础层: 纯数据类型 + 拓扑图
│   ├── ids.rs                #      pub use crate::ids::{BlockId, PortId, SystemId}
│   ├── types.rs              #      DType, Dimension, Manifold, OutputSource
│   ├── entity.rs             #      pub mod block; pub mod port; pub mod system;
│   ├── entity/
│   │   ├── block.rs          #      BlockData
│   │   ├── port.rs           #      PortData, PortKind, PortOwner, StateKind, OutputKind
│   │   └── system.rs         #      SystemData
│   ├── topology.rs           #      拓扑模块入口 + Topology 重导出
│   └── topology/
│       ├── builder.rs        #      Topology struct, new(), add_* 构建 API
│       ├── connect.rs        #      connect()
│       ├── iter.rs           #      sorted_block_ids(), iter_*()
│       ├── path.rs           #      get_system_path/get_block_path/get_port_path
│       ├── query.rs          #      get_*_data, resolve_source, owner/root 查询
│       └── tests.rs          #      Topology 单元测试
│
├── ir.rs                     # pub mod analysis/expr/interface/kind/ops/port/serde_helpers/system
├── ir/                       # IR 层: 中间表示格式 (Python JSON ↔ Rust 强类型)
│   ├── system.rs             #      SystemIr, BlockIr, ConnectionIr, ResourceIr
│   ├── port.rs               #      PortDecl, PortIr
│   ├── expr.rs               #      ExprNode (List/Expr/Signal/Literal/Resource)
│   ├── kind.rs               #      SignalKind, ResourceKind
│   ├── ops.rs                #      OP_REGISTRY, OpRegistry, OpSpec, LoweringKind
│   ├── interface.rs          #      BlockInterface, InputSpec, OutputSpec, StateSpec, ...
│   ├── analysis.rs           #      signal_ref_paths(), output_source()
│   └── serde_helpers.rs      #      deserialize_dim/dtype/manifold/signal_kind 等
│
├── compiler.rs               # pub mod artifact/check/diagnostics/layout/lower/materialize/plan/route/schedule
├── compiler/                 # 编译管线 (7 阶段管道)
│   ├── check.rs              #      validate() 编排器 + check 子模块入口
│   ├── check/
│   │   ├── facts.rs          #      signal/resource facts, path/name helpers
│   │   ├── ports.rs          #      PortInfo, port_info_map()
│   │   ├── expr_helpers.rs   #      infer_expr_dim(), for_each_expr_node()
│   │   ├── connections.rs    #      connection path + dim/dtype checks
│   │   ├── ops.rs            #      op existence + arity checks
│   │   ├── expr_refs.rs      #      signal/resource reference checks
│   │   ├── outputs.rs        #      output target + output dim checks
│   │   ├── state_updates.rs  #      dynamics/constraints/next_step/ownership checks
│   │   └── tests.rs          #      checker 单元测试
│   ├── diagnostics.rs        #      Diagnostic, DiagnosticCollector
│   ├── lower.rs              #      auto_expr_block() — 合成 Expr Block 降级
│   ├── materialize.rs        #      materialize() — IR → Topology 物化
│   ├── route.rs              #      RoutingTable — 代理链解析 + 未连接检测
│   ├── layout.rs             #      VectorLayout, SignalMapping, ManifoldMapping
│   ├── schedule.rs           #      ExecutionSchedule — 两级调度 (Tarjan SCC 代数环)
│   ├── plan.rs               #      ExecutionPlan, BlockContext, SlicePlan
│   ├── artifact.rs           #      CompiledPlan, BlockProgram
│   └── test_utils.rs         #      create_simple/two_block/three_block_topology()
│
└── ffi.rs                    # pub mod authoring; pub mod builder; ...
    ffi/                      # Python 绑定 (薄封装, 只读视图, path-keyed)
    ├── authoring.rs          #      PySignal, PyResource, PyBlockHandle, PySystemIr, PyOpSpec
    ├── builder.rs            #      PyIrBuilder (增量 SystemIR 构建器)
    ├── compiled.rs           #      PyCompiler, PyCompiledPlan, PyBlockProgram, PyExprNode
    ├── runtime.rs            #      PyBlockContext, PyVectorLayout, PyConnectionPlan, ...
    ├── utils.rs              #      build_variable_space_plan, serde_json_to_py, ...
    ├── block_interface.rs    #      PyBlockInterface, PyPortSpec
    ├── diagnostic.rs         #      PyDiagnostic
    └── errors.rs             #      raise_missing_*_error() 运行时错误桥接
```

> 旧 `analysis.rs`、`semantic.rs` 与 `semantic/` shim 目录已删除。新代码应直接使用 `crate::compiler::*` 与 `crate::ir::*`。

---

## 二、依赖图与层间关系

### 2.1 核心依赖链

```text
ids/  ←  error.rs
  ↑          ↑
  │          │
model/  ←  ir/  ←  compiler/  ←  ffi/
  │                    ↑          ↑
  └──────── error.rs ──┴──────────┘
```

- `ids/` 是最低层的 ID 类型定义层，避免错误类型为了携带 ID 而依赖 `model/`。
- `error.rs` 仅依赖 `ids/`，不再依赖 `model/`。
- `model/` 仍使用统一的 `FlyRulerError/FlyRulerResult` 作为错误返回类型，这是一条单向依赖，不再形成 `model ↔ error` 循环。
- `ir/` 依赖 `model/` 的基础类型（`DType`、`Dimension`、`Manifold`、`OutputSource`）。
- `compiler/` 依赖 `ir/`、`model/`、`error.rs`。
- `ffi/` 依赖 `compiler/`、`ir/`、`model/`、`error.rs`。

### 2.2 逐层依赖分析

**Layer -1 — `ids/` (ID 层)**
- 定义 `BlockId`、`SystemId`、`PortId`。
- 依赖: `slotmap`。
- 被 `model/` 与 `error.rs` 共同使用，用于消除 ID 类型导致的循环依赖。

**Layer 0 — `model/` (基础拓扑层)**
- 负责 `Topology`、实体存储和基础类型。
- 依赖: `ids/`、`serde`、`slotmap`，以及统一错误类型 `error.rs`。
- `topology.rs` 已拆分为 `builder/connect/iter/path/query/tests` 子模块。

**Layer 1 — `ir/` (IR 层)**
- 依赖 `model/` 基础类型。
- 不依赖 `compiler/` 或 `ffi/`。
- `OutputSource` 当前定义在 `model::types`，`ir.rs` 提供向后兼容重导出。

**Layer 2 — `compiler/` (编译层)**
- 依赖 `ir/` (SystemIr, BlockInterface, ExprNode, OpRegistry, SignalKind)。
- 依赖 `model/` (Topology, BlockId, PortId, Dimension, Manifold)。
- 依赖 `error.rs` (FlyRulerResult, FlyRulerError)。
- `compiler/check.rs` 已拆分为 focused pass 子模块，`validate()` 仍保持原路径。

**Layer 3 — `ffi/` (Python 绑定)**
- 依赖 `compiler/`, `ir/`, `model/`, `error.rs`。
- 所有 Python 可见类型使用 **path-keyed** 字符串（如 `"Root.block::port"`）而非内部 `PortId`。

### 2.3 已消除的循环依赖

| 循环/问题 | 状态 | 处理方式 |
|-----------|------|----------|
| `analysis/context.rs` ↔ `semantic/planned.rs` | 已消除 | 两者职责迁入 `compiler/`，并删除旧 shim |
| `semantic/materializer.rs` ↔ `analysis/layout.rs` | 已消除 | 物化、布局、计划统一位于 `compiler/` |
| `model/topology.rs` ↔ `error.rs` | 已消除循环 | ID 类型下沉到 `ids.rs`；`error.rs` 不再依赖 `model/` |

---

## 三、编译管线详解

### 3.1 流程图

```text
compile_system_ir_inner(system_ir)  [ffi/compiled.rs]

├─[1] check::validate(&system_ir, &ops)          → Vec<Diagnostic>
│     └─ 8 类语义检查 / 10 个检查函数:
│        连接路径、连接兼容、操作符存在/arity、表达式引用/资源、
│        输出目标、输出维度、动力学/约束/next_step 维度、状态更新归属
│     └─ 有 Error 级别诊断 → 立即返回 (仅含 diagnostics)
│
├─[2] materialize::materialize(&system_ir)       → MaterializationResult
│     └─ 系统输入 → Block 端口 → 系统输出 → 连接 → 参数默认值
│     └─ BlockInterface::from_block_ir() 在此阶段完成 output_source 分类
│
├─[3] RoutingTable::from_topology(&topology)      → routes
│     └─ 遍历端口 → 按 PortKind 分发路由策略 → resolve_source 代理链
│
├─[4] VectorLayout::from_topology(&topology)      → flat vector layout
│     └─ 遍历 sorted_block_ids → 收集信号 + manifold 映射 + tangent 维度
│
├─[5] ExecutionSchedule::from_topology(&topology, &routing)
│     └─ 构建 petgraph DiGraph → Phase1/2 边判定 → toposort → Tarjan SCC
│
├─[6] ExecutionPlan::from_analysis(&topo, &routing, &schedule, &layout, &block_interfaces)
│     └─ 构建 Vec<BlockContext> + SlicePlan + 系统输入/输出路由
│
├─[7] 聚合: build_probe_layout() + build_block_programs() → BlockProgram
│
└─→ CompiledPlan { topology, routing, schedule, layout, execution_plan,
                    signal_to_port, port_metadata, block_programs, probe_layout,
                    diagnostics, block_interfaces, param_defaults }
```

### 3.2 Check 子模块划分

| 模块 | 职责 |
|------|------|
| `check/facts.rs` | 预计算 known signal/resource paths 与路径辅助函数 |
| `check/ports.rs` | 从 `BlockInterface` 构建 port dim/dtype lookup |
| `check/expr_helpers.rs` | 表达式遍历与简单维度推断 |
| `check/connections.rs` | connection src/dst 存在性与 dim/dtype 兼容 |
| `check/ops.rs` | op 名称存在性与 arity 检查 |
| `check/expr_refs.rs` | signal/resource 引用检查 |
| `check/outputs.rs` | output target 与 RHS 维度检查 |
| `check/state_updates.rs` | dynamics/constraints/next_step 维度与归属检查 |

### 3.3 各阶段关键设计点

**Check**: 纯函数式设计，无状态。通过 `DiagnosticCollector` 累积诊断，不遇第一个错误就终止。只有 compile 主流程在发现 Error 级诊断后短路。

**Materialize (IR→Topology 物化)**: IR 层的富 `OutputSpec.source`（`OutputSource::State/Input`）→ 拓扑层的精简 `OutputKind.is_input_dependent`。展示元数据通过 `port_metadata` HashMap 旁路传递，不污染拓扑模型。

**Schedule (两级调度)**: 仅当源 Output 是 `is_input_dependent() == true` 才创建调度边；state-dependent outputs 不参与调度（Phase 1 可并行）。

**Plan (执行计划)**: `BlockContext` 包含预计算的路由、切片和来源分类，Python 运行时闭包直接消费，无需再做 `PortId` 查找。

---

## 四、实体体系

### 4.1 ID 类型 (`ids.rs`)

| 实体 | 定义方式 | 说明 |
|------|----------|------|
| `BlockId` | `slotmap::new_key_type!` | 原子计算节点 ID |
| `SystemId` | `slotmap::new_key_type!` | 层级容器节点 ID |
| `PortId` | `slotmap::new_key_type!` | 信号端口 ID |

`model/ids.rs` 仅重导出这些 ID，以保持原有 `crate::model::{BlockId, PortId, SystemId}` 路径兼容。

### 4.2 基础类型 (`model/types.rs`)

| 实体 | 变体 | 关键方法 |
|------|------|----------|
| `DType` | `Float`, `Bool` | `try_from_str()`, `Display` |
| `Dimension` | `Scalar()`, `Vector(usize)`, `Matrix(usize,usize)` | `num_elements()`, `to_vec()`, `is_compatible()`, `try_from_vec()` |
| `Manifold` | `Euclidean`, `SO3` | `try_from_str()`, `try_get_tangent_dim()`, `Display` |
| `OutputSource` | `State`, `Input` | 决定 output Phase 1/Phase 2 分类 |

### 4.3 拓扑实体 (`model/entity/`)

| 实体 | 字段/变体 | 可见性 |
|------|-----------|--------|
| `BlockData` | name, parent, ports, inputs/outputs/states/... | `pub(crate)` 字段 + getter |
| `SystemData` | name, parent, children_systems/blocks, exposed_inputs/outputs | `pub(crate)` 字段 + getter |
| `PortData` | name, kind, dim, dtype, owner | `pub(crate)` 字段 + getter |
| `PortKind` | Input, Output, State, DiscreteState, Parameter, SystemInput, SystemOutput | `pub` |
| `PortOwner` | Block(BlockId), System(SystemId) | `pub` |
| `StateKind` | manifold(Manifold) | `pub` getter |
| `OutputKind` | is_input_dependent(bool) | `pub` getter |

### 4.4 IR 类型 (`ir/`)

| 实体 | 所属 | 说明 |
|------|------|------|
| `SystemIr` | `system.rs` | 顶层 IR 载荷 |
| `BlockIr` | `system.rs` | 块声明 |
| `ConnectionIr` | `system.rs` | 连接对 `{src, dst}` |
| `ResourceIr` | `system.rs` | 资源声明 |
| `PortDecl` | `port.rs` | 物理信号语义声明 |
| `PortIr` | `port.rs` | 系统级端口声明 |
| `ExprNode` | `expr.rs` | 递归表达式树 |
| `SignalKind` | `kind.rs` | input/state/dstate/param/output/system_input/system_output/expr/const |
| `ResourceKind` | `kind.rs` | `Interpolator` |
| `OpSpec` / `OpRegistry` | `ops.rs` | 操作符规范与注册表 |
| `BlockInterface` | `interface.rs` | 块接口聚合；从 `BlockIr` 派生 |

### 4.5 编译产物 (`compiler/`)

| 实体 | 所属 | 说明 |
|------|------|------|
| `RoutingTable` | `route.rs` | 路由映射 (sink PortId → source PortId) |
| `VectorLayout` | `layout.rs` | 6×SignalMapping + ManifoldMapping + ModelDimensions |
| `ExecutionSchedule` | `schedule.rs` | 拓扑排序执行顺序 + petgraph DiGraph |
| `ExecutionPlan` | `plan.rs` | BlockContext[] + SlicePlan + system IO routing |
| `CompiledPlan` | `artifact.rs` | 所有编译结果的不可变快照 |
| `BlockProgram` | `artifact.rs` | 运行时表达式程序 (state_outputs + input_outputs) |
| `BlockContext` | `plan.rs` | 块执行上下文 |
| `SlicePlan` | `plan.rs` | 扁平向量切片计划 |

---

## 五、命名约定与分层设计

### 5.1 富数据 vs 精简数据的分层

| 层级 | 连续状态 | 输出 | 说明 |
|------|----------|------|------|
| **IR 层** (`ir::interface`) | `StateSpec { name, dim, dtype, unit, description, manifold }` | `OutputSpec { name, dim, dtype, unit, description, source: OutputSource }` | 富元数据，含用户可见展示字段 |
| **拓扑层** (`model::entity`) | `StateKind { manifold }` | `OutputKind { is_input_dependent }` | 精简规格，仅保留分析调度必需信息 |
| **展示元数据** | `port_metadata: HashMap<String, PortIr>` | 同上 | 由 `MaterializationResult` 旁路传递 |

### 5.2 转换流程 (`compiler/materialize.rs`)

```text
IR 层 StateSpec.manifold                → 拓扑层 StateKind.manifold
IR 层 OutputSpec.source == Input        → 拓扑层 OutputKind.is_input_dependent = true
IR 层 OutputSpec.source == State        → 拓扑层 OutputKind.is_input_dependent = false
所有 IR 层富字段 (name, dim, dtype, unit, description)
    → port_metadata: HashMap<String, PortIr>  (按 path 索引)
```

### 5.3 OutputSource 的放置

当前代码中 `OutputSource` 定义在 `model::types`，并由 `ir.rs` 做向后兼容重导出。它表达的是 output 对当前 block input 的依赖分类：

- `OutputSource::State` — output 仅依赖 state/param，可在 Phase 1 计算。
- `OutputSource::Input` — output 依赖 input，必须在 Phase 2 按拓扑序计算。

---

## 六、跨层数据流

### 6.1 建模路径 (Python → Rust)

```text
@fr.system / @fr.block
  → PyIrBuilder.begin_system() / begin_block()
  → add_input / add_state / add_param / add_output
  → add_dynamics / add_next_step / add_constraints
  → add_connection / add_system_output
    → 若复杂表达式: auto_expr_block() → register_synthetic_block()
  → builder.finalize() → PySystemIr (builder.ir 直接传递, 零 JSON 往返)
```

### 6.2 编译路径 (Rust → Python Runtime)

```text
PyCompiler.compile_from_builder(builder)
  → compile_system_ir_inner(builder.ir)
  → PyCompiledPlan:
      .routing          → PyConnectionPlan (sink_path → source_path)
      .layout           → PyVectorLayout (SignalMapping + manifold_indices_plan)
      .contexts         → Vec<PyBlockContext> (按执行序)
      .*_plan           → SlicePlan / VariableSpacePlan
      .execution_order  → Vec<String> (已暴露执行顺序)
      .block_programs   → HashMap<String, PyBlockProgram>
      .diagnostics_list → Vec<PyDiagnostic>
      .param_defaults   → dict[str, Any]
      .block_interface  → PyBlockInterface (按需)
```

### 6.3 Python 运行时执行

```python
# compiler.py — _generate_continuous_function()

def continuous_fn(t, x_flat, xd_flat, u_flat, p_flat):
    layout = plan.layout

    # Phase 0: 注入系统输入
    for signal_path, start, size, shape in layout.inputs:
        signal_bus[signal_path] = _reshape(u_flat[start:start+size], shape)

    # Phase 1: state-dependent outputs
    for ctx in plan.contexts:
        for port_name, output_path in ctx.output_ports:
            if ctx.output_sources[port_name] == "state":
                signal_bus[output_path] = user_y_state[port_name]

    # Phase 2: input-dependent outputs (按拓扑序)
    for ctx in plan.contexts:
        blk_u = {name: signal_bus.get(src) for name, src in ctx.input_routes}
        # ... 计算 input-dependent outputs / derivatives / next_step / effects

    return x_dot, y, mon
```

---

## 七、Python↔Rust FFI 交互边界

本节专门描述 Rust 编译产物与 Python 运行时的交互接口，是理解整个系统数据流的关键。

### 7.1 两层 FFI 边界

飞控核心的 FFI 边界将系统切分为两个明确的阶段：

```
═══════════════════════════════════════════════════
声明/Tracing 阶段（Python → Rust 写入）
─────────────────────────────────────────────────
用户 Python 代码调用 fr.input/state/param/output
    ↓ PyO3 方法调用
PyIrBuilder 在 Rust 侧累积 SystemIr
    ↓ 零 JSON 往返，直接内存写入
═══════════════════════════════════════════════════
编译器边界
─────────────────────────────────────────────────
Python                          Rust
PyCompiler.compile_from_builder(builder)
    ↓                           ↓
    │                   编译管线 [1]→[7]
    │                           ↓
    └─── PyCompiledPlan ◄───────┘
         （path-keyed 只读元数据）
═══════════════════════════════════════════════════
执行阶段（纯 Python，无数值跨 FFI）
─────────────────────────────────────────────────
Python 闭包读取 PyBlockContext/PyBlockProgram
    → 切片平坦向量 → SymbolGroup
    → lower_expr_node → MathBackend 分发
    → 组装结果 → 返回平坦向量
唯一 FFI 调用: get_op_spec(op_name) → 字符串
═══════════════════════════════════════════════════
```

### 7.2 声明阶段：PyIrBuilder 的数据累积

**Rust 侧类型**（`ffi/builder.rs`, ~922 行）：
- `PyIrBuilder` — `#[pyclass]`，持有 `SystemIr` + `scope_stack` + `subsystem_save` 栈
- `ScopeFrame` — 三种作用域：`System` / `Subsystem` / `Block`
- `subsystem_save: Vec<SystemIr>` — 进入子系统时保存父 IR，退出时恢复，实现子系统 IR 栈

**关键方法** (全部 `#[pymethods]`)：

```rust
// 作用域管理
begin_system(name) / end_system()
begin_subsystem(name) → String   // 返回子系统全路径
end_subsystem()
begin_block(key, type_id) → String
end_block() → PyBlockHandle

// 端口声明（返回 PySignal 句柄）
add_input(name, dim, ...) → PySignal
add_state(name, dim, manifold, ...) → PySignal
add_param(name, dim, default_value, ...) → PySignal
add_output(name, signal, dim, ...) → PySignal

// 语义绑定
add_dynamics(mapping)     // state_signal → ExprNode
add_next_step(mapping)    // dstate_signal → ExprNode
add_constraints(mapping)  // state_signal → ExprNode
add_effects(items)        // name → ExprNode

// 拓扑连接
add_connection(src_signal, dst_signal)
  → 复杂表达式自动触发 auto_expr_block() → 合成匿名 Expr Block
_fr_rshift_connect(src_signal, dst_signal)
  → `>>` 操作符后端，语义同 connect，返回 dst_signal 支持链式
add_system_output(name, signal, dim, ...)

// 最终化
finalize() → PySystemIr
```

**Python 侧消费**（`core/api/definitions.py`）：
- `BlockDefinition.__call__` 创建新 builder scope，执行用户函数体，返回 `PyBlockHandle`
- `SystemDefinition.__call__` 检测嵌套上下文，自动走 `begin_subsystem` / `end_subsystem`
- 所有 `fr.input()` / `fr.connect()` 等函数直接从 `current_scope()` 获取 builder 并调用对应方法
- `PySignal` 算术（`+`, `-`, `*`, `@`, `T`, `[idx]`）直接在 Rust 侧构造 `ExprNode::Expr` 节点

### 7.3 编译阶段：PyCompiledPlan 的结构

**Rust 侧**（`ffi/compiled.rs`, ~757 行）：
- `PyCompiler` — `#[pyclass]` 无状态类，`[staticmethod] compile_from_builder(builder) → PyCompiledPlan`
- `PyCompiledPlan` — 包裹 `CompiledPlan`，所有 getter 都是 path-keyed
- `compile_system_ir_inner()` — 7 步编译管线入口

**PyCompiledPlan 暴露的 Python 属性**：

| Getter | 返回类型 | 说明 |
|--------|---------|------|
| `.routing` | `PyConnectionPlan` | `{sink_path → source_path}` 路由表 |
| `.layout` | `PyVectorLayout` | 6 路 SignalMapping + dimensions + manifold_indices_plan |
| `.contexts` | `list[PyBlockContext]` | 每个 block 的执行上下文（按执行序） |
| `.execution_order` | `list[str]` | Block 路径（按拓扑序） |
| `.continuous_states_plan` | `PySlicePlan` | x 向量的切片方案 |
| `.continuous_tangents_plan` | `PySlicePlan` | xdot 向量的切片方案 |
| `.discrete_states_plan` | `PySlicePlan` | xd 向量的切片方案 |
| `.parameters_plan` | `PySlicePlan` | p 向量的切片方案 |
| `.inputs_plan` | `PySlicePlan` | u 向量的切片方案 |
| `.outputs_plan` | `PySlicePlan` | y 向量的切片方案 |
| `.x_plan` ~ `.y_plan` | `PyVariableSpacePlan` | 带元数据的变量空间方案 (6 个) |
| `.probe_plan` | `PyVariableSpacePlan` | 监控探针方案 |
| `.block_programs` | `dict[str, PyBlockProgram]` | 按 block_path 索引的表达式程序 |
| `.diagnostics_list` | `list[PyDiagnostic]` | 编译诊断 |
| `.param_defaults` | `dict[str, Any]` | 参数默认值 |

**Path-keyed 设计**：所有 Python 可见接口使用稳定字符串路径（`"Root.block::port"`），而非内部 `PortId`（slotmap 世代索引，会话间不稳定）。FFI 层在构造 Python 对象时完成 `PortId → path` 转换。

### 7.4 运行时 Python 类型消费关系

```
Python compiler.py                            Rust ffi/ 提供的类型
─────────────────────────────────────────    ───────────────────────────
_generate_continuous_function()
  ├─ plan.layout.inputs                     ← PyVectorLayout.inputs (PySignalMapping)
  │     → (signal_path, start, size, shape)    可迭代元组，直接用于切片
  ├─ plan.contexts                          ← PyBlockContext[]
  │   ├─ ctx.block_path                     ← str
  │   ├─ ctx.input_routes                   ← [(port_name, source_path)]
  │   ├─ ctx.output_ports                   ← [(port_name, output_path)]
  │   ├─ ctx.output_sources                 ← {port_name: "state"|"input"}
  │   ├─ ctx.state_slices                   ← [(name, start, size, shape)]
  │   ├─ ctx.discrete_state_slices          ← 同上
  │   ├─ ctx.param_slices                   ← 同上
  │   ├─ ctx.state_port_paths              ← [(name, path)]
  │   └─ ctx.dstate_port_paths             ← [(name, path)]
  ├─ plan.routing                           ← PyConnectionPlan
  │     → .get_source(sink) → source_path   ← 字符串查找，O(1)
  ├─ block_programs[block_path]             ← PyBlockProgram
  │   ├─ .state_outputs                     ← {name: PyExprNode}
  │   ├─ .input_outputs                     ← {name: PyExprNode}
  │   ├─ .dynamics_entries                  ← [PyBlockProgramEntry{path, name, expr}]
  │   ├─ .next_step_entries                 ← 同上
  │   ├─ .constraint_entries                ← 同上
  │   └─ .effects                           ← {name: PyExprNode}
  └─ plan.probe_layout                      ← PyProbeMapping
        → (path, start, size, shape)           可迭代元组

Runtime evaluator (evaluator.py):
  lower_expr_node(backend, node, env)
    ├─ node.kind → "signal" → env[node.path]
    ├─ node.kind → "expr"   → get_op_spec(node.op) → backend.<method>(args)
    ├─ node.kind → "literal" → _backend_value(node.value)
    ├─ node.kind → "list"    → [lower_expr_node(item) for item in node.items]
    └─ node.kind → "resource" → 创建/缓存插值器

CompiledModel (compiler.py):
  ├─ .x, .xdot, .xd, .u, .p, .y             ← PyVariableSpacePlan → VariableSpace
  │     VariableSpace.build(**values)            调用 CompiledModel.build_x() 等
  │     VariableSpace.read(flat)                 调用 CompiledModel.get_x() 等
  ├─ .continuous_fn(t, x, xd, u, p)           ← 两阶段执行闭包
  ├─ .constrain_fn(t, x, xd, u, p)            ← 约束施加闭包
  └─ .discrete_fn(t, x, xd, u, p)             ← integrator.wrap(continuous_fn, constrain_fn)
```

### 7.5 不跨越 FFI 的内容

| 对象 | 在哪里 | 原因 |
|------|--------|------|
| 数值数组 (numpy/CasADi/JAX) | Python 侧 | 编译产物只描述布局；数值在 Python 闭包内通过 `MathBackend` 操作 |
| `BlockId`, `PortId`, `SystemId` | Rust 侧 | 编译时转换为 path 字符串；Python 只看到 `"Root.a::x"` |
| `MathBackend` 子类 | Python 侧 | Rust 核不知后端存在；通过 `get_op_spec(op).backend_name` 按字符串名分发 |
| 积分器 | Python 侧 | Abstract class，ODE 适配器模式 |
| `VariableSpace` / `VariableRef` | Python 侧 | 从 `PyVariableSpacePlan` 构建的纯 Python dataclass |

### 7.6 FFI 层的文件职责

| 文件 | 行数 | 职责 |
|------|------|------|
| `ffi/authoring.rs` | ~892 | PySignal/PyResource/PyBlockHandle/PySystemIr/PyOpSpec + expr() 表达式构造 |
| `ffi/builder.rs` | ~922 | PyIrBuilder 增量 IR 构建器 + ScopeFrame 作用域管理 + 子系统 IR 栈 |
| `ffi/compiled.rs` | ~757 | PyCompiler + PyCompiledPlan + PyBlockProgram + PyExprNode + compile_system_ir_inner |
| `ffi/runtime.rs` | ~729 | PyBlockContext/PyVectorLayout/PyConnectionPlan/PySignalMapping/PySlicePlan/PyVariableSpacePlan |
| `ffi/utils.rs` | ~453 | build_variable_space_plan + serde_json_to_py + expr_node_to_py + port 字典转换 |
| `ffi/block_interface.rs` | ~205 | PyBlockInterface/PyPortSpec 类型化块接口元数据 |
| `ffi/diagnostic.rs` | ~49 | PyDiagnostic 编译诊断 Python 包装 |
| `ffi/errors.rs` | ~44 | raise_missing_*_error() 运行时错误桥接 |

---

## 八、现存问题与下一步重构

### 8.1 已完成项

| 项 | 状态 | 说明 |
|----|------|------|
| Phase 0-5 (shim 清理) | 已完成 | 删除顶层 `analysis` / `semantic` shim，`lib.rs` 只暴露 canonical modules |
| 子系统层级重构 | 已完成 | `SystemIr.subsystems` 递归字段 + `PyIrBuilder.subsystem_save` IR 栈 + `materialize_system()` 递归物化 + Python `SubsystemHandle`；`topology.add_subsystem()` 从死代码变为活跃 |
| P1 | 已完成 | 新增 crate-level `ids.rs`，`error.rs` 不再依赖 `model/`，消除 `model ↔ error` 循环 |
| P2 | 已完成 | `model/topology.rs` 已拆为 `topology/` 子模块 |
| P3 | 已完成 | `compiler/check.rs` 已拆为 focused pass 子模块 |
| P5 | 已完成 | `OP_REGISTRY: LazyLock<OpRegistry>` 已缓存，`make_expr_signal` 使用静态 registry |
| P7 | 已完成 | `PyExecutionSchedule` 已实现 — 暴露 `order`/`position`/`dependencies_of`/`dependents_of` (path-keyed)，挂载在 `PyCompiledPlan.execution_schedule` getter |
| P8 | 已完成 | `manifold_indices_plan` Python 转换使用 `manifold.to_string()`；`Manifold` 实现 `Display` |
| P9 | 已完成 | 所有 FFI 层 manifold 格式化已统一使用 `to_string()` (Display)，无 Debug 格式化残留 |
| Phase A (F1) | 已完成 | `compiler.py` 提取 `_unpack_block_state` / `_assemble_flat_from_mapping` / `_assemble_y_flat` / `_assemble_monitor_flat` 四个 helper，消除 ~90 行重复 |
| clippy: `to_string_trait_impl` | 已完成 | `DType` / `Manifold` 实现 `Display` |
| `fr.output` identity 包装移除 | 已完成 | Python 侧 `declarations.py::output()` 不再调用 `expr("identity", ...)`；Rust 侧 `fr_output()` 调用 `override_expr_meta()` 直接覆盖 ExprNode shape/dtype |
| `>>` 操作符 | 已完成 | `PySignal::__rshift__` 调用 `_fr_rshift_connect`，语义等价于 `fr.connect(src, dst)`，返回 `dst` 支持链式 `a >> b.u >> c.u` |
| clippy: `needless_question_mark` | 已完成 | plan getter 使用 `.map(...).transpose()` 形式 |
| clippy: `collapsible_if` | 已完成 | `PyConnectionPlan` 构造使用 chained `if let` |

### 8.2 仍建议的后续改进

| 优先级 | 问题 | 描述 | 影响范围 |
|--------|------|------|----------|
| P4 | `ir/ops.rs` registry 仍是代码内大表 | 可考虑把 OpSpec 数据移到独立数据文件或生成表 | `ir/ops.rs` |
| P6 | `PyBlockInterface` getter 每次克隆 HashMap | 可改为缓存 `Py<PyDict>` 或不可变共享结构 | `ffi/block_interface.rs` |

### 8.3 FFI 层重构机会

以下问题是在本次 FFI 边界分析中识别的。已完成的用 ~~删除线~~ 标注。

| 优先级 | 问题 | 描述 | 影响 |
|--------|------|------|------|
| ~~**F1**~~ | ~~Python `compiler.py` 闭包生成过于厚重~~ | **已完成** — 提取 `_unpack_block_state` / `_assemble_flat_from_mapping` / `_assemble_y_flat` / `_assemble_monitor_flat` 四个 helper，消除 ~90 行重复 | ✅ |
| **F2** | `PyCompiledPlan` getter 大量重复模式 | `x_plan`/`xdot_plan`/`xd_plan`/`u_plan`/`p_plan`/`y_plan` 六个 getter 几乎完全相同的代码，每增加一个切面需写 6 份 | ~60 行重复代码 |
| **F3** | `evaluator.py` 中 `lower_expr_node` 用 if-elif 链分发 ~25 个 op | 应使用注册表/字典分发表，但需要 `get_op_spec(op).backend_name` 的 FFI 调用 | 性能 + 可扩展性 |
| **F4** | `PyExprNode` 每次 getter 调用都 clone String | `kind()`、`name()`、`path()` 等 getter 返回 `String` 而非 `&str`（PyO3 限制），大表达式树遍历有开销 | 运行时性能 |
| **F5** | `PyBlockInterface` getter 每次克隆整个 HashMap | `inputs`/`outputs`/`states` 每个 getter 都完整克隆，多次访问开销大 | 编译时性能 |
| **F6** | `get_op_spec()` 是执行时唯一跨 FFI 调用 | 每次 `lower_expr_node("expr", ...)` 都调用一次，高频场景可能成为瓶颈 | 运行时性能 |
| **F7** | Python 闭包中的 `signal_bus: dict[str, Symbol]` 是动态字典 | 每次 step 都要动态查找 path 字符串做 hash，而 Rust 侧已知道精确的 index | 运行时性能 |
| ~~**F8**~~ | ~~`ffi/builder.rs` 922 行 + `ffi/compiled.rs` 757 行~~ | 降优先级 — 当前文件虽大但职责清晰，可在功能更稳定后再拆分 | — |

### 8.4 FFI 重构路线图建议

基于以上分析，建议分阶段重构。已完成的阶段用 ~~删除线~~ 标注。

~~**Phase A: Python 闭包生成去重（F1）**~~ ✅ 已完成
- 提取共享的 state/dstate/param 解包逻辑为 `_unpack_block_state`
- 提取 y/monitor 组装逻辑为 `_assemble_flat_from_mapping` / `_assemble_y_flat` / `_assemble_monitor_flat`
- 减少 ~90 行重复代码

**Phase B: PyCompiledPlan getter 宏化/泛型化（F2）**
- 预计减少 ~150 行重复代码

**Phase B: PyCompiledPlan getter 宏化/泛型化（F2）**
- Rust 侧用声明宏或泛型函数统一 6 个 `*_plan` getter
- 减少 ~40 行重复

**Phase C: 表达式求值器优化（F3, F4, F6）**
- 用 `HashMap<&str, fn>` 分发表替代 `lower_expr_node` 中的 if-elif 链
- 考虑将 `get_op_spec` 结果预缓存到 Python 字典
- 评估 PyO3 `#[pyo3(get)]` 返回 `&str` 的可行性

**Phase D: FFI 文件拆分（F8）**
- `ffi/builder.rs` → `ffi/builder.rs` + `ffi/builder/scope.rs` + `ffi/builder/ports.rs`
- `ffi/compiled.rs` → `ffi/compiled.rs` + `ffi/compiled/program.rs` + `ffi/compiled/plan.rs`
- 低优先级，功能完整后再做

**Phase E: 编译时 HashMap 克隆优化（F5）**
- `PyBlockInterface` 改为惰性缓存或在构造时一次性转换为 `Py<PyDict>`

### 8.5 当前 clippy warnings（2026-06-04 实测）

`cargo clippy --all-targets --all-features` 可完成，但仍有 warning；这些不是 P1/P3 重构引入的阻塞项。

| 类型 | 位置 | 说明 |
|------|------|------|
| `unused_imports` | `ir.rs` | `output_source` / `signal_ref_paths` 的 crate 内重导出当前未被生产代码使用 |
| `dead_code` | `compiler/artifact.rs`, `ir/expr.rs`, `ir/kind.rs`, `ir/port.rs`, `model/entity/*`, `model/topology/*` | 多个 crate 内 helper/getter 暂未被生产路径直接调用，部分由测试或未来 FFI 预留 |
| `wrong_self_convention` | `model/types.rs::Dimension::to_vec` | `Dimension` 是 `Copy`，`to_*` 方法按惯例可考虑按值接收或改名 |
| `module_inception` | `model/topology/tests.rs` | 测试文件内仍有嵌套 `mod tests`，可后续平铺 |
| `bool_assert_comparison` | `model/topology/tests.rs` | 少量 `assert_eq!(..., false)` 可改为 `assert!(!...)` |

已清理或不再作为当前 warning 的旧项：`to_string_trait_impl`、`needless_question_mark`、`collapsible_if`、`borrow_deref_ref` / `deref_addrof`、`too_many_arguments`（已局部 allow）。

---

## 九、模块规模统计

| 层 | 总行数(约) | 最大文件 |
|-----|-----------|----------|
| `model/` | 3,700 | `model/topology/tests.rs` (~1,655 行测试)；生产最大 `topology/builder.rs` (~452 行) |
| `ir/` | 1,600 | `ir/ops.rs` (~689 行) |
| `compiler/` | 4,100 | `compiler/layout.rs` (~665 行)；`check.rs` 入口已降至 ~40 行 |
| `ffi/` | 4,100 | `ffi/authoring.rs` (~892 行), `ffi/builder.rs` (~922 行), `ffi/compiled.rs` (~757 行), `ffi/runtime.rs` (~729 行) |
| 根文件 | 350 | `error.rs` (~277 行), `ids.rs` (~23 行), `lib.rs` (~53 行) |
| **总计** | **~14,200** | — |
