# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working on `fly_ruler_core`. core 是核心，我们现在只关注 core, 下游不关心，不做兼容，可以破坏。

## 项目定位

`fly_ruler_core` 是 FlyRuler 的 Signal-first 建模与编译内核。Python 侧追踪声明为 `SystemIr`，Rust 侧负责拓扑/路由/调度/布局分析，运行时 lower 到 NumPy/CasADi/JAX 等 `MathBackend`。

Rust 内核 + Python 绑定（PyO3/Maturin），不承载数值计算、自动微分、JIT。

## 开发命令

```bash
just setup          # uv sync --all-extras
just develop        # maturin develop --release
just test           # Rust + Python 全部测试
just test-rs        # cargo test --lib --all-features -- --test-threads=1
just test-py        # uv run pytest python/tests -v
just test-rs-single TEST
just test-py-single TEST
just check          # cargo fmt/clippy + ruff/mypy
just fmt            # cargo fmt + ruff format
just fix            # 自动修复 lint 问题
just dev            # fmt + test-rs + check-python
just pre-commit     # check + test
just repl           # uv run python
just wheel          # maturin build --release
```

## 核心架构

```
Python 声明层 (@fr.block/@fr.system + PySignal 算术)
    │  直接写入 PyIrBuilder.ir（零 JSON 往返）
    ▼
═══════════════════ FFI 边界 ════════════════════
    ▼
Rust 内核
  ├── model/    # 基础类型 + 拓扑图
  ├── ir/       # 中间表示（SystemIr, ExprNode, OpRegistry ~89 ops）
  ├── compiler/ # 7 步编译管线
  ├── error.rs  # 统一错误类型
  └── ffi/      # PyO3 薄封装（PyIrBuilder, PyCompiler, PyCompiledPlan, ...）
    ▼
═══════════════════ FFI 边界 ════════════════════
    │  返回 PyCompiledPlan（path-keyed 只读元数据）
    ▼
Python 运行时层
  ├── 闭包生成（continuous_fn, discrete_fn, constrain_fn）
  ├── 表达式求值器（lower_expr_node → MathBackend）
  ├── 扁平向量 ↔ SymbolGroup 转换
  ├── EvalContext（resource_data, resources 缓存）
  └── CodeGen Jinja2 模板生成源码（3 个 backend: NumPy/CasADi/JAX）
```

### 单向依赖

```
model/ ← ir/ ← compiler/ ← ffi/
  ↑                  ↓
  └── error.rs ──────┘
```

### 7 步编译管线

1. `check::validate()` → Vec\<Diagnostic\>
2. `materialize::materialize()` → Topology + signal_to_port + param_defaults
3. `route::RoutingTable::from_topology()` → 代理链解析
4. `layout::VectorLayout::from_topology()` → 扁平向量布局
5. `schedule::ExecutionSchedule::from_topology()` → Tarjan SCC
6. `plan::ExecutionPlan::from_analysis()` → BlockContext[] + SlicePlan[]
7. `artifact::CompiledPlan { ... }` → 最终编译产物

### 两级执行（Phase 1 + Phase 2）

- **Phase 1**: state-dependent outputs（`OutputSource::State`），无依赖顺序约束
- **Phase 2**: input-dependent outputs（`OutputSource::Input`）+ dynamics + next_step + effects

判定逻辑在 `schedule.rs` 和 `artifact.rs`。

### Path-keyed 设计

FFI 层所有 Python 可见类型使用稳定字符串路径（如 `"Root.block::port"`），不暴露内部 `PortId`（slotmap 世代索引）。

## Python / Rust 边界分工

| 职责 | Python | Rust |
|------|--------|------|
| 用户 DSL | `@fr.block` / `@fr.system` | — |
| 表达式构造 | `PySignal` 算术 → `ExprNode` | — |
| IR 累积 | 声明函数通过 PyO3 调用 | `PyIrBuilder` 存储 `SystemIr` |
| 编译 | `Compiler.compile()` 调用 Rust | 7 步编译管线 |
| 运行时求值 | `lower_expr_node()` → `MathBackend` | — |
| 闭包生成 | `_generate_continuous_function()` 等 | — |
| 拓扑分析 | — | `Topology`, `RoutingTable`, `ExecutionSchedule` |
| 错误诊断 | 消费 `PyDiagnostic` | `validate()` 生成 |

## 关键类型速查

- **`ExprNode`**（`ir/expr.rs`）：5 种变体 `List`/`Expr`/`Signal`/`Literal`/`Resource`
- **`PortKind`**（`model/entity/port.rs`）：7 种变体，`Output(OutputKind)`, `State(StateKind)`
- **`SignalKind`** / **`OutputSource`**（`ir/kind.rs`）
- **`PyBlockProgram`**（`ffi/compiled.rs`）：`state_outputs`, `input_outputs`, `dynamics_entries`, `next_step_entries`, `constraint_entries`, `effects`

## 设计边界

`fly_ruler_core` 是领域建模编译器，不是 JAX/CasADi 的替代品。数值计算、自动微分、JIT 和优化继续由后端生态承担。

## 重构路线图

详见 `docs/ROADMAP.md`。四份设计文档位于 `docs/`：

| 文档 | 内容 |
|------|------|
| `API_SEMANTICS_AUDIT.md` | 建模 API 语义审计（6 处设计矛盾） |
| `IDEAL_API_DESIGN.md` | 建模层 API 理想设计（v2.0） |
| `COMPILER_BACKEND_DESIGN.md` | 编译器后端/CodeGen 设计（v1.0） |
| `RUNTIME_API_DESIGN.md` | 运行时 API 设计（v1.0） |

当前处于 Phase 3（删除 shim 目录）→ Phase B/C（dim 自动推断）过渡期 → Phase M（积分器内联 + Jinja2 模板化）已完成。

## 工作规则与约束

### 总体原则

1. **先理解边界，再修改实现** — Python/Rust/FFI 职责归属不清时不移动逻辑
2. **小步修改，避免无关重构** — 每次只改最小文件集合
3. **保持 Signal-first 语义** — `PySignal` 是 `ExprNode` 句柄，不引入独立 IR
4. **优先保持 path-keyed FFI 设计** — Python 侧使用字符串路径，不暴露内部 ID

### 上下文管理规则

1. **每个会话只处理一个明确任务**
2. **禁止全仓库无目标扫描** — 先判断相关区域再搜索
3. **探索阶段只返回摘要** — 相关文件、控制流、关键类型、风险点
4. **大日志必须压缩** — 只保留失败测试名、关键错误、最小堆栈
5. **上下文过大时主动压缩**

### 修改前工作流

1. **确认任务类型**（bug fix / feature / refactor / test / doc / API / arch）
2. **定位相关边界**（DSL / IR / compiler / FFI / runtime / test）
3. **先给出计划**（改哪些文件、为什么、是否影响 FFI / public API、最小测试）
4. **获得明确方向后再实现**

### Rust 侧约束

1. **保持分层依赖**：`model/` ← `ir/` ← `compiler/` ← `ffi/`
2. **保持 7 步管线清晰** — 阶段职责不混合
3. **诊断优先于 panic** — 用户模型错误返回 `Diagnostic`，不用 `unwrap()`
4. **ID 与 path 的边界** — Rust 内部用 `PortId`，FFI 返回用 path

### Python 侧约束

1. **Python 不保存独立 IR 状态** — 声明直接写入 Rust `PyIrBuilder`
2. **运行时只消费编译产物** — `CompiledModel` 基于 `PyCompiledPlan`
3. **MathBackend 边界清晰** — 不直接导入 numpy/casadi/jax
4. **闭包保持两阶段模型** — Phase 1/Phase 2 不可随意合并
5. **避免隐式全局状态** — 除 TLS 注册外不新增全局状态

### FFI / PyO3 约束

1. **FFI 不承载核心算法** — 不实现拓扑/路由/调度
2. **Python 可见对象应稳定** — 字段改名/删除视为 breaking change
3. **异常与诊断区分** — 可恢复 validation error 返回 diagnostics

### 测试与验证规则

| 改动范围 | 最小验证 |
|---------|---------|
| Rust 内核 | `just test-rs-single TEST` → `just test-rs` |
| Python DSL / runtime | `just develop && just test-py-single TEST` → `just test-py` |
| FFI 边界 | `just develop && just test-rs && just test-py` |
| 表达式 op / backend | Rust op test + Python lowering + 至少一个 backend |
| 提交前 | `just pre-commit` |

不得声称未运行的测试已通过。

### 代码风格

- Rust：`cargo fmt`，避免不必要 clone，用户输入路径不用 panic
- Python：`ruff format`，不引入重型依赖
- 测试：最小回归测试，显式断言 path-keyed 输出和 schedule 顺序

### 改动后规则

1. 更新相关文档
2. 运行 `just check/fmt/fix/test`
3. 新的 feature 或者 fix 或者 refactor 在新的 git branch 上进行，完善后合并到主分支
4. rust 侧 API 变动需要同步更新 _core.pyi