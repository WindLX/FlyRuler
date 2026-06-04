# fly_ruler_core 架构深度分析文档

> 更新日期: 2026-06-04
> 状态: 重构 Phase 0-5 完成；P1/P2/P3/P5/P8 已完成；剩余项见 §7
> 覆盖: `src/` 下全部 Rust 源码模块（约 13,700 行）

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

## 七、现存问题与下一步重构

### 7.1 已完成项

| 项 | 状态 | 说明 |
|----|------|------|
| Phase 5 | 已完成 | 删除顶层 `analysis` / `semantic` shim，`lib.rs` 只暴露 canonical modules |
| P1 | 已完成 | 新增 crate-level `ids.rs`，`error.rs` 不再依赖 `model/`，消除 `model ↔ error` 循环 |
| P2 | 已完成 | `model/topology.rs` 已拆为 `topology/` 子模块 |
| P3 | 已完成 | `compiler/check.rs` 已拆为 focused pass 子模块 |
| P5 | 已完成 | `OP_REGISTRY: LazyLock<OpRegistry>` 已缓存，`make_expr_signal` 使用静态 registry |
| P8 | 已完成 | `manifold_indices_plan` Python 转换使用 `manifold.to_string()`；`Manifold` 实现 `Display` |
| clippy: `to_string_trait_impl` | 已完成 | `DType` / `Manifold` 实现 `Display` |
| clippy: `needless_question_mark` | 已完成 | plan getter 使用 `.map(...).transpose()` 形式 |
| clippy: `collapsible_if` | 已完成 | `PyConnectionPlan` 构造使用 chained `if let` |

### 7.2 仍建议的后续改进

| 优先级 | 问题 | 描述 | 影响范围 |
|--------|------|------|----------|
| P4 | `ir/ops.rs` registry 仍是代码内大表 | 可考虑把 OpSpec 数据移到独立数据文件或生成表 | `ir/ops.rs` |
| P6 | `PyBlockInterface` getter 每次克隆 HashMap | 可改为缓存 `Py<PyDict>` 或不可变共享结构 | `ffi/block_interface.rs` |
| P7 | 完整 `ExecutionSchedule` 未暴露 Python FFI | 当前已暴露 `execution_order`；如需图/phase/SCC 信息可新增 `PyExecutionSchedule` | `ffi/runtime.rs`, `ffi/compiled.rs` |
| P9 | `PyBlockInterface` 中 manifold 字符串格式不完全统一 | 个别位置仍使用 Debug 格式化，可统一为 `Display` | `ffi/block_interface.rs` |

### 7.3 当前 clippy warnings（2026-06-04 实测）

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

## 八、模块规模统计

| 层 | 总行数(约) | 最大文件 |
|-----|-----------|----------|
| `model/` | 3,700 | `model/topology/tests.rs` (~1,655 行测试)；生产最大 `topology/builder.rs` (~452 行) |
| `ir/` | 1,600 | `ir/ops.rs` (~689 行) |
| `compiler/` | 4,100 | `compiler/layout.rs` (~665 行)；`check.rs` 入口已降至 ~40 行 |
| `ffi/` | 3,900 | `ffi/authoring.rs` (~856 行), `ffi/builder.rs`, `ffi/compiled.rs`, `ffi/runtime.rs` |
| 根文件 | 350 | `error.rs` (~277 行), `ids.rs` (~23 行), `lib.rs` (~53 行) |
| **总计** | **~13,700** | — |
