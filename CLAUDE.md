# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 项目定位

`fly_ruler_core` 是 FlyRuler 的 Signal-first 建模与编译内核。Python 侧负责把用户声明的组件函数追踪为 `SystemIR`；Rust 侧负责拓扑、路由、调度和向量布局分析；运行时表达式最终 lower 到 NumPy/CasADi/JAX 等 `MathBackend`。

这是一个 **Rust 内核 + Python 绑定（PyO3/Maturin）** 的混合项目，不是完整的仿真工作流引擎——数值计算、自动微分、JIT 继续由后端生态承担。

## 开发命令

```bash
just setup          # uv sync --all-extras，初始化虚拟环境
just develop        # maturin develop --release，构建并安装 Python 扩展
just test           # Rust + Python 全部测试
just test-rs        # cargo test --lib --all-features -- --test-threads=1
just test-py        # uv run pytest python/tests -v
just test-rs-single TEST   # 运行单个 Rust 测试（ cargo test --lib $TEST ）
just test-py-single TEST   # 运行单个 Python 测试
just check          # cargo fmt/clippy + ruff/mypy
just fmt            # cargo fmt + ruff format
just fix            # 自动修复 lint 问题
just dev            # fmt + test-rs + check-python（快速开发流程）
just pre-commit     # check + test（提交前完整检查）
just repl           # uv run python（需先 just develop）
just wheel          # maturin build --release
```

开发前必须先执行 `just setup` 和 `just develop`。

## 核心架构

### 分层与数据流

```
User Code / fly_ruler_std（Python）
        │
        ▼
Python 声明层（@fr.system / @fr.block + 表达式构造）
        │  写入 PyIrBuilder（零 JSON 往返）
        ▼
═══════════════════ FFI 边界 ════════════════════
        │
        ▼
Rust 内核
  ├── model/      # 基础类型 + 拓扑图（DType, Dimension, Manifold, Topology）
  ├── ir/         # 中间表示（SystemIr, BlockIr, ExprNode, OpRegistry ~89 ops）
  ├── compiler/   # 7 步编译管线（见下方）
  ├── error.rs    # 统一错误类型
  └── ffi/        # PyO3 薄封装（PyIrBuilder, PyCompiler, PyCompiledPlan, ...）
        │
        ▼
═══════════════════ FFI 边界 ════════════════════
        │  返回 PyCompiledPlan（path-keyed 只读元数据）
        ▼
Python 运行时层（compiler.py → CompiledModel）
  ├── 闭包生成（continuous_fn, discrete_fn, constrain_fn）
  ├── 表达式求值器（lower_expr_node → MathBackend 分发）
  ├── 平坦向量 ↔ 结构化 SymbolGroup 转换
  └── 积分器（ODE 适配 + 约束施加）
```

### 单向依赖（无循环）

```
model/  ←  ir/  ←  compiler/  ←  ffi/
  ↑                    ↓
  └── error.rs ────────┘  （可接受的循环：错误类型引用模型 ID）
```

### 编译管线（7 步管道）

`src/compiler/` 目录结构直接反映编译阶段顺序：

```
compile_system_ir_inner()  [ffi/compiled.rs]
  │
  ├─[1] check::validate(&system_ir, &ops)       → Vec<Diagnostic>
  │     └─ 有 Error → 短路返回（仅含 diagnostics）
  │
  ├─[2] materialize::materialize(&system_ir)    → Topology + signal_to_port + param_defaults
  ├─[3] route::RoutingTable::from_topology()     → 代理链解析 + 未连接检查
  ├─[4] layout::VectorLayout::from_topology()    → 扁平向量内存布局
  ├─[5] schedule::ExecutionSchedule::from_topology() → 拓扑排序（Tarjan SCC）
  ├─[6] plan::ExecutionPlan::from_analysis()     → BlockContext[] + SlicePlan[]
  │
  └─[7] artifact::CompiledPlan { ... }          → 最终编译产物
```

### 两级执行模型（Phase 1 + Phase 2）

`compiler.py` 中 `_generate_continuous_function` 实现了两阶段闭包：

- **Phase 1**：计算 state-dependent outputs（`OutputSource::State`，无依赖顺序约束，可并行）。这些输出只依赖 block 自身的状态/参数，不依赖外部输入。
- **Phase 2**：按拓扑序计算 input-dependent outputs（`OutputSource::Input`，input 来自上游 output）+ derivatives + next_step + effects。

只有 input-dependent output 之间产生调度边，state-dependent output 不参与调度（避免虚假依赖）。判定逻辑在 `schedule.rs` 和 `artifact.rs`。

### 零 JSON 往返声明

所有 `@fr.system` / `@fr.block` 中的声明函数（`fr.input`, `fr.state`, `fr.output`, `fr.dynamics`, `fr.connect` 等）直接通过 PyO3 调用写入 Rust 侧的 `PyIrBuilder.ir: SystemIr`。Python 侧不保存任何 IR 状态，`PySignal` 是 Rust `ExprNode` 的句柄而非数据对象。

`BlockDefinition.__call__`（`@fr.block` 装饰器）在 system 作用域内被调用时，创建 `begin_block`/`end_block` 追踪子作用域，执行组件函数体，所有声明直接写入 builder。`SystemDefinition.__call__`（`@fr.system`）管理 `begin_system`/`end_system` 和 TLS 注册。

### auto_expr_block 机制

当 `fr.connect(src_expr, dst)` 或 `fr.outputs(y=expr)` 中 `src` 不是简单 identity signal 时，Rust 侧 `auto_expr_block()` 自动合成匿名 Expr Block，注册到 IR 中并建立连接。这消除了旧架构中 Python 侧手动包装 `identity` 表达式的需求。实现位于 `src/compiler/lower.rs`。

### Path-keyed 设计

FFI 层所有 Python 可见类型使用稳定的 **字符串路径**（如 `"Root.block::port"`）而非内部 `PortId`（slotmap 世代索引）。这确保了：
- Python 运行时代码简洁（直接按路径查字典）
- 编译产物不暴露不稳定的内部 ID
- 为未来代码生成预留空间

### 扁平向量内存布局

所有信号（x, xdot, xd, p, u, y）在编译时被映射到连续的扁平向量。`VectorLayout` 包含每种信号的 `SignalMapping`（PortId → 起始偏移 + 维度），运行时通过 slice 读写。`CompiledModel` 提供 `build_x`/`get_x` 等扁平向量 ↔ `SymbolGroup` 转换方法。

## Python / Rust 边界分工

| 职责 | Python 侧 | Rust 侧 |
|------|----------|---------|
| 用户 DSL | `@fr.block` / `@fr.system` 装饰器 | — |
| 表达式构造 | `PySignal` 算术操作 → `ExprNode` | — |
| IR 累积 | 声明函数通过 PyO3 调用 | `PyIrBuilder` 存储 `SystemIr` |
| 编译 | `Compiler.compile()` 调用 Rust | 7 步编译管线 |
| 运行时求值 | `lower_expr_node()` → `MathBackend` | — |
| 闭包生成 | `_generate_continuous_function()` 等 | — |
| 拓扑分析 | — | `Topology`, `RoutingTable`, `ExecutionSchedule` |
| 错误诊断 | 消费 `PyDiagnostic` 列表 | `validate()` 生成 |

**唯一调用 `PyTopology.add_block` 的 Python 模块**是 `TopologyMaterializer`（位于 lowering 路径中）。

## 关键类型速查

- **`ExprNode`**（`ir/expr.rs`）：5 种变体 `List`/`Expr`/`Signal`/`Literal`/`Resource`，递归表达式树。`Signal` 变体含 `expr` 字段支持嵌套表达式。
- **`PortKind`**（`model/entity/port.rs`）：`Input`, `Output(OutputKind)`, `State(StateKind)`, `DiscreteState`, `Parameter`, `SystemInput`, `SystemOutput`。
- **`SignalKind`**（`ir/kind.rs`）：9 种变体，镜像 Python `core/ir/expr.py`。
- **`OutputSource`**（`ir/kind.rs`）：`State` | `Input`，决定 Phase 1/2 归属。
- **`OpRegistry`**（`ir/ops.rs`）：~89 个操作符，15 大类。
- **`PyBlockProgram`**（`ffi/compiled.rs`）：Rust 编译产物中的 block 级程序，含 `state_outputs`/`input_outputs`/`dynamics_entries`/`next_step_entries`/`constraint_entries`/`effects`。

## 环境要求

- Rust 工具链（edition 2024）
- Python 3.12+
- `uv`（包管理）
- `just`（任务运行器）

初始化：
```bash
just setup      # 创建 .venv 并安装依赖
just develop    # 编译 Rust 扩展并安装
```

## 设计边界

FlyRuler Core 是领域建模编译器，不是 JAX/CasADi 的替代品。它编译控制与飞行动力学系统的组件语义、拓扑、布局和仿真契约；数值表达式、自动微分、JIT 和优化继续由后端生态承担。

## 重构路线图（基于设计文档）

重构遵循三份设计文档的指导。所有代码修改必须与设计文档一致：

1. **`docs/API_SEMANTICS_AUDIT.md`** — 建模 API 语义审计（已识别 6 处设计矛盾）
2. **`docs/IDEAL_API_DESIGN.md`** — 建模层 API 理想设计（v2.0）
3. **`docs/COMPILER_BACKEND_DESIGN.md`** — 编译器后端/CodeGen 设计（v1.0）
4. **`docs/RUNTIME_API_DESIGN.md`** — 运行时 API 设计（v1.0）

### 当前阶段

当前处于「设计冻结」→「逐步实现」过渡期。所有重构按以下顺序推进：

| 阶段 | 目标 | 依据文档 | 状态 |
|------|------|---------|------|
| Phase A | Resource 数据不传入 Rust；Rust 只收元数据 | IDEAL_API_DESIGN §10 | 待实现 |
| Phase B | `fr.output()` dim 改为可选（从 value 推断） | IDEAL_API_DESIGN §4.5 | 待实现 |
| Phase C | `fr.param()` dim 从 default 推断 | IDEAL_API_DESIGN §4.4 | 待实现 |
| Phase D | `fr.export()` 替代 `fr.outputs()`；System 无 return | IDEAL_API_DESIGN §6.2 | 待实现 |
| Phase E | 删除 `identity` op 和 `is_simple_identity_ref` | IDEAL_API_DESIGN §13 | 待实现 |
| Phase F | 删除 `override_expr_meta` 冗余调用 | API_SEMANTICS_AUDIT | 待实现 |
| Phase G | `SignalKind::is_physical()` 包含 SystemOutput | IDEAL_API_DESIGN §13 | 待实现 |
| Phase H | CodeGen 框架搭建（CompilationReport → Python 生成） | COMPILER_BACKEND_DESIGN | 待实现 |
| Phase I | `GeneratedModel` + 语义化接口 | RUNTIME_API_DESIGN | 待实现 |
| Phase J | 移除 eval 模式（CodeGen 稳定后） | COMPILER_BACKEND_DESIGN §10.1 | 远期 |

### 关键设计决策（已冻结）

1. **Resource 数据留在 Python 侧** — Rust 只接收 `{name, kind, shape, dtype}` 元数据
2. **CodeGen 替代 eval** — Rust 编译器输出 `CompilationReport`，Python CodeGen 生成 `.py` 文件
3. **System 无 return** — `fr.export()` 是声明动作，不是返回值
4. **Param/Output dim 自动推断** — 从 default/value 推导，用户可覆盖
5. **删除 identity op** — 语义已被 `override_expr_meta` 覆盖，保留造成混淆
6. **path-keyed 设计保持不变** — FFI 继续返回字符串路径，不暴露内部 ID

## 工作规则与约束

### 总体原则

本项目是 **Rust 内核 + Python DSL/运行时 + PyO3 FFI** 的混合架构。Claude 在修改代码时必须优先维护现有架构边界，而不是追求局部实现上的“简化”。

所有修改必须遵循以下原则：

1. **先理解边界，再修改实现**

   * 不要在未确认 Python/Rust 职责归属前移动逻辑。
   * 不要把 Rust 编译期分析逻辑搬到 Python。
   * 不要把 Python 运行时求值逻辑搬到 Rust，除非任务明确要求设计迁移。

2. **小步修改，避免无关重构**

   * 每次任务只修改与目标直接相关的最小文件集合。
   * 不要顺手重命名、格式化、重排无关代码。
   * 不要因为局部代码“不够优雅”而改变公共 API、IR 结构或 FFI 类型。

3. **保持 Signal-first 语义**

   * 用户声明应继续追踪为 `SystemIr`。
   * `PySignal` 应继续作为 Rust `ExprNode` 的句柄使用。
   * Python 侧不得重新引入独立 IR 状态或 JSON 中间层。

4. **优先保持 path-keyed FFI 设计**

   * Python 可见编译产物应继续使用稳定字符串路径。
   * 不要向 Python 运行时泄露 `PortId`、slotmap key 或其他不稳定内部 ID。
   * 若必须暴露新字段，应优先暴露 path-keyed、只读、可序列化的元数据。

---

### 上下文管理规则

在 Claude Code 中处理本项目时，必须主动控制上下文占用：

1. **每个会话只处理一个明确任务**

   * 一个 bug、一个 feature、一个重构主题对应一个会话。
   * 任务完成后应建议 `/clear`，避免旧探索路径污染后续判断。

2. **禁止全仓库无目标扫描**

   * 不要在没有必要时读取整个 `src/`、`python/` 或所有测试。
   * 应先根据任务判断相关区域，例如：

     * Rust 编译分析：`src/compiler/`
     * IR 类型：`src/ir/`
     * 拓扑模型：`src/model/`
     * FFI 类型：`src/ffi/`
     * Python DSL：`python/fly_ruler_core/`
     * Python 测试：`python/tests/`

3. **探索阶段只返回摘要**

   * 需要搜索或阅读多个文件时，先总结：

     * 相关文件
     * 当前控制流
     * 关键类型
     * 可能影响的测试
     * 风险点
   * 不要把大段源码、完整日志或无关搜索结果塞入主上下文。

4. **大日志必须压缩**

   * 测试失败时只保留：

     * 失败测试名
     * 关键错误信息
     * 最小相关堆栈
     * 最近一次修改
   * 不要粘贴完整 `cargo test`、`pytest`、`mypy` 或 `clippy` 输出，除非用户明确要求。

5. **上下文接近过大时应主动压缩**

   * 压缩内容只保留：

     * 当前目标
     * 已确认设计决策
     * 已修改文件
     * 当前失败点
     * 已运行命令
     * 下一步操作

---

### 修改前工作流

除非任务非常小，例如单行 typo，否则 Claude 修改代码前必须先执行以下思考流程：

1. **确认任务类型**

   * bug fix
   * feature
   * refactor
   * test-only change
   * documentation change
   * API/FFI change
   * architecture change

2. **定位相关边界**

   * 判断改动属于：

     * Python DSL 声明层
     * Rust IR 构造
     * Rust 编译分析
     * FFI 封装
     * Python runtime lowering
     * 测试/文档

3. **先给出计划**

   * 修改哪些文件
   * 为什么需要改这些文件
   * 是否影响 FFI
   * 是否影响已有 public API
   * 需要跑哪些最小测试

4. **获得明确方向后再实现**

   * 对不确定的架构问题，不要直接假设。
   * 对存在多种设计方案的问题，应先列出权衡，再选择最小侵入方案。

---

### Rust 侧约束

Rust 侧是编译内核，负责 IR、拓扑、路由、布局、调度和诊断。修改 Rust 代码时必须遵守：

1. **保持分层依赖**

   * `model/` 不应依赖 `ir/`、`compiler/`、`ffi/`。
   * `ir/` 不应依赖 `compiler/`、`ffi/`。
   * `compiler/` 不应依赖 `ffi/`。
   * `ffi/` 可以包装下层能力，但不应承载核心编译逻辑。
   * 不要引入新的反向依赖或循环依赖。

2. **保持 7 步编译管线清晰**

   * validation、materialization、routing、layout、schedule、plan、artifact 的职责不要混合。
   * 不要在 `artifact` 阶段补做本应在 `check`、`route`、`layout` 或 `schedule` 中完成的分析。
   * 不要在 FFI 层临时修补编译产物的一致性问题。

3. **诊断优先于 panic**

   * 用户模型错误应返回 `Diagnostic`。
   * 内部不变量错误可以使用明确的 internal error。
   * 不要用 `unwrap()`、`expect()` 处理用户可触发的错误路径。
   * 新增错误应尽量携带 path、port、block 或 signal 信息，便于 Python 侧展示。

4. **保持 ID 与 path 的边界**

   * Rust 内部可以使用 `PortId`、`BlockId` 等稳定内部结构。
   * FFI 返回 Python 时应转换为 path-keyed 数据。
   * 不要让 Python 代码依赖 slotmap key 的 Debug 格式或内部索引。

5. **新增 IR 字段必须考虑完整链路**

   * `SystemIr`
   * validation
   * materialization
   * routing/layout/schedule 如相关
   * compiled artifact
   * PyO3 wrapper
   * Python runtime consumer
   * Rust/Python 测试

6. **调度语义不可随意改变**

   * `OutputSource::State` 属于 Phase 1。
   * `OutputSource::Input` 属于 Phase 2。
   * 只有 input-dependent output 之间应产生调度依赖。
   * 不要因为实现方便把 state-dependent output 加入拓扑调度边。

7. **auto_expr_block 语义必须保持透明**

   * 表达式连接时自动合成的匿名 block 不应改变用户可见建模语义。
   * 不要在 Python 侧重新引入手动 identity 包装。
   * 新增相关行为时必须覆盖：

     * 简单 signal connect
     * expression connect
     * `fr.outputs(y=expr)`
     * 嵌套表达式
     * 错误诊断路径

---

### Python 侧约束

Python 侧负责 DSL、表达式构造、运行时 lowering、后端分发与闭包生成。修改 Python 代码时必须遵守：

1. **Python 不保存独立 IR 状态**

   * 声明函数应继续直接写入 Rust `PyIrBuilder`。
   * 不要引入 Python-side shadow IR、JSON IR 或重复的拓扑结构。
   * `PySignal` 应保持轻量句柄语义。

2. **运行时只消费编译产物**

   * `CompiledModel` 应基于 `PyCompiledPlan` 工作。
   * 不要在运行时重新推断拓扑、路由或调度。
   * 若运行时缺少信息，应优先补充 Rust 编译产物，而不是在 Python 临时扫描结构。

3. **MathBackend 边界要清晰**

   * 数值表达式、自动微分、JIT、符号计算继续交给 NumPy/CasADi/JAX 等后端。
   * Core 不应内置新的数学执行后端，除非任务明确要求。
   * 新增表达式 op 时，必须考虑所有已支持 backend 的 lowering 行为。

4. **闭包生成必须保持两阶段模型**

   * `_generate_continuous_function` 中 Phase 1/Phase 2 的分工不可随意合并。
   * state-dependent outputs 应先计算。
   * input-dependent outputs、dynamics、next_step、effects 应按拓扑顺序执行。
   * 修改闭包生成时必须补充或更新运行时测试。

5. **避免隐式全局状态**

   * 除现有 TLS 注册/声明追踪机制外，不要新增难以测试的全局状态。
   * 新增上下文管理逻辑必须考虑嵌套 system/block、异常退出和测试隔离。

---

### FFI / PyO3 约束

FFI 层应保持薄封装，主要负责类型转换与 Python 可见 API。

1. **FFI 不承载核心算法**

   * 不要在 `src/ffi/` 中实现拓扑分析、路由、调度或 layout 算法。
   * FFI 可以调用 compiler 层，但不应绕过 compiler 管线直接构造最终结果。

2. **Python 可见对象应稳定**

   * 修改 `PyCompiledPlan`、`PyBlockProgram`、`PyDiagnostic` 等类型时，必须考虑 Python 测试和用户 API 兼容。
   * 字段改名、删除、类型变化都视为 breaking change。
   * 新字段优先以 additive 方式加入。

3. **异常与诊断要区分**

   * 用户模型错误应尽量通过 diagnostics 返回。
   * Python exception 主要用于 API 使用错误、FFI 调用失败或内部错误。
   * 不要把可恢复的 validation error 直接抛成 Python exception。

---

### 测试与验证规则

任何代码修改都必须说明已运行或建议运行的最小验证命令。

1. **Rust 内核修改**

   * 优先运行：

     ```bash
     just test-rs-single TEST
     ```
   * 若影响多个 compiler 阶段，再运行：

     ```bash
     just test-rs
     ```

2. **Python DSL 或 runtime 修改**

   * 优先运行：

     ```bash
     just develop
     just test-py-single TEST
     ```
   * 若影响 public API 或 runtime lowering，再运行：

     ```bash
     just test-py
     ```

3. **FFI 边界修改**

   * 必须运行：

     ```bash
     just develop
     just test-rs
     just test-py
     ```

4. **表达式 op / backend lowering 修改**

   * 必须覆盖：

     * Rust op registry 或 IR 构造测试
     * Python lowering 测试
     * 至少一个实际 backend 的求值测试

5. **提交前完整检查**

   * 较大修改完成后应运行：

     ```bash
     just pre-commit
     ```

6. **不得声称未运行的测试已通过**

   * 如果没有运行测试，必须明确说明：

     * 未运行原因
     * 建议用户运行的命令
     * 当前改动的风险区域

---

### 代码风格规则

1. **Rust**

   * 遵循 `cargo fmt`。
   * 避免不必要的 clone。
   * 用户输入导致的错误路径不要使用 panic。
   * 新增 public 类型应有清晰命名和最小必要字段。
   * 匹配 enum 时优先穷尽匹配，避免吞掉未来变体。

2. **Python**

   * 遵循 `ruff format` 和现有类型标注风格。
   * 不要引入重型依赖。
   * 不要绕过现有 backend abstraction。
   * 不要在测试中依赖执行顺序不稳定的 dict/string 输出，除非语义上已保证稳定。

3. **测试**

   * 优先写最小、语义明确的回归测试。
   * 测试名应描述行为，而不是实现细节。
   * 对 path-keyed 输出、diagnostics、layout slice、schedule 顺序等关键契约应使用显式断言。

---

### 公共 API 与兼容性规则

1. **默认保持向后兼容**

   * 不要删除现有用户可见函数、字段、装饰器或参数。
   * 不要改变已有 DSL 的声明语义。
   * 不要改变 `CompiledModel` 的核心方法行为，除非任务明确要求。

2. **Breaking change 必须显式标注**

   * 如果确实需要 breaking change，必须先说明：

     * 破坏了什么
     * 为什么无法兼容
     * 迁移方式
     * 需要更新哪些测试和文档

3. **新增功能优先 additive**

   * 新字段、新选项、新 helper 优先以可选方式加入。
   * 不要为了新增能力强迫旧模型改变写法。

---

### 架构不变量

以下不变量不得在普通 bug fix 或小 feature 中改变：

1. `@fr.system` / `@fr.block` 声明直接写入 Rust `SystemIr`。
2. Python 侧不保存完整 IR。
3. Rust compiler 管线保持 validation → materialization → routing → layout → schedule → plan → artifact。
4. Python runtime 消费 path-keyed `PyCompiledPlan`。
5. `OutputSource::State` 与 `OutputSource::Input` 分别对应 Phase 1 和 Phase 2。
6. auto expr block 在 Rust lowering/compiler 侧处理。
7. `PortId`、`BlockId` 等内部 ID 不暴露给 Python 用户层。
8. 数值计算、AD、JIT 和优化不由 core 重新实现。
9. `TopologyMaterializer` 是 Python 侧唯一调用 `PyTopology.add_block` 的 lowering 模块。
10. 编译诊断优先通过 `Diagnostic` 返回，而不是直接抛异常。

---

### 推荐任务提示模板

处理 bug 时：

```text
First identify whether this is a Python DSL issue, Rust IR/compiler issue, FFI issue, or Python runtime issue.
Do not edit files yet.
Find the smallest relevant file set, explain the suspected control flow, then propose a minimal fix and test plan.
```

处理 feature 时：

```text
Explore the existing architecture first.
Preserve the Rust/Python boundary.
Prefer additive API changes.
Before implementation, list affected IR/compiler/FFI/runtime/test files.
```

处理测试失败时：

```text
Analyze only the failing test and directly related implementation.
Summarize the failure cause.
Do not paste full logs.
Propose the smallest fix.
```

处理重构时：

```text
Do not change behavior.
Do not change public API.
Keep the diff mechanical and localized.
List invariants that must remain true before editing.
```

处理上下文过大时：

```text
Compact the context and keep only:
- task goal
- architecture decisions
- files read
- files changed
- test failures
- commands run
- next step
Drop obsolete exploration and full logs.
```
