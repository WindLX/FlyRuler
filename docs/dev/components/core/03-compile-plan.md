# 编译与计划

编译阶段把 IR 变成可执行计划：先静态检查，再物化、布局、调度、切片与雅可比规划，最后产出 `PyCompiledPlan`。诊断在这一步汇总，一次抛出。

## Rust 侧的编译器

`rust/src/compiler.rs` 声明了子模块，逐个对应编译流水线上的一段：

| 模块                 | 职责                                              |
| -------------------- | ------------------------------------------------- |
| `check.rs`           | 静态检查器：在物化之前校验 `SystemIR`             |
| `materialize.rs`     | 把经过检查的 IR 物化成编译器内部表示              |
| `plan.rs`            | 产出 `CompiledPlan`（编译产物）                   |
| `layout.rs`          | 端口到扁平信号向量的布局映射                      |
| `schedule.rs`        | 执行顺序与调度                                    |
| `execution_slice.rs` | 生成系统内核所需的依赖切片                        |
| `jacobian.rs`        | 延迟的系统级 Jacobian 查询编译                    |
| `lower.rs`           | 表达式 lowering：为复杂表达式生成合成的 `Expr` 块 |
| `route.rs`           | 信号路由                                          |
| `diagnostics.rs`     | 结构化诊断                                        |
| `artifact.rs`        | 编译产物 `CompiledPlan` 的数据结构                |

`ffi/compiled.rs` 把编译器入口与产物包成 `PyCompiler` 与 `PyCompiledPlan`；Python 侧只通过这两个对象工作。

## Python 侧的编译器

`python/fly_ruler_core/compiler/compiler.py`（约千行）是唯一入口：

| 入口 | 说明 |
| --- | --- |
| `CompilerSpec` | 编译设置：`dt`、`integrator`、`artifact_dir`、`cache_policy`、`verbosity`、`color`，`__post_init__` 负责校验 |
| `Compiler.compile(source, *, target=...)` | 按 target 分派到内置后端或自定义后端；重载签名对应 NumPy、JAX、CasADi、Native 与通用 `Backend` |
| `Compiler.convert(model, *, target=NativeTarget)` | 把已有的 CasADi 模型转成 native 标量或批量模型，不重新走声明期 |
| `Compiler.save` / `inspect` / `load` | 产物归档与回读，实现在 `artifacts/io.py` 与 `compiler/model_loading.py` |

内部按后端分成 `_compile_numpy`、`_compile_jax`、`_compile_casadi`、`_compile_native` 与通用的 `_compile_custom` / `_compile_backend_model` / `_compile_program`；诊断格式化在 `_format_compiler_diagnostics`，抛给用户的是一份可读清单。

## 计划里有什么

`PyCompiledPlan` 是编译的唯一事实源，包含：

- **变量空间**：状态、状态导数、离散状态、输入、参数、输出与派生量的路径、维度、dtype 与单位；运行时视图 `VariableView` 直接读它。
- **向量布局**：每个变量在扁平向量里的 `start`/`stop` 与切片（`layout.rs`、`VariableInfo`）。
- **执行顺序**：块与表达式的调度顺序，`ModelDescription.execution_order` 会把它暴露给用户。
- **切片计划**：每个执行单元需要读写哪一段向量。
- **雅可比计划**：`fr.jacobian` 声明的查询在编译期落成具体计划（`PyJacobianPlan`）。
- **派生量布局**：`fr.effects` 的输出位置——派生量不算进状态导数，但和步进一起算。

计划的结构由 schema 版本号守住：外层 artifact manifest 是 schema 3，编译计划另有 schema 4；`artifacts/store.py` 在读写时按版本校验，版本不符直接报错而不是尽力兼容。

## 诊断的形态

结构问题在 `check.rs` 与后续阶段收集成 `PyDiagnostic`：每条带来源路径与原因。它们不会在第一次出错时就中断，而是尽量把所有问题攒齐，最后以一份 `ValueError` 抛出——因为声明期的错误往往互相牵连，一次报全比逐条试错省时间。

运行期不再重复检查结构：能跑起来的模型，结构一定是当时检查通过的版本。这也意味着**缓存命中时不会重新检查**，改结构后一定要重建（`cache_policy="rebuild"` 或删掉 `artifact_dir`）。

## 缓存与产物键

内容寻址存储（`artifacts/store.py`）按内容键决定复用：

- 键由系统 IR、编译设置（`dt`、integrator 等）与后端标识共同决定；
- `cache_policy="reuse"` 命中即跳过 lowering；`"rebuild"` 强制重算；
- `compilation_report` 里的 `cache_hit` 事件说明这一次是复用还是重算——排障时先看它。

## 改这一层要注意什么

- **新增计划字段**：同步 Rust 的 `plan.rs` 与 Python 侧读计划的代码（`runtime/variable.py`、`runtime/model.py`、各 lowering），并把 schema 版本加一。
- **新增静态检查**：写进 `check.rs` 并补 Rust 测试；不要用 Python 侧检查替代。
- **不要绕过计划**：lowering 或运行时如果直接读声明，就会在缓存命中时行为不一致。
- **保持诊断可读**：诊断文案面向使用者，要带完整路径。

## 验证

| 命令                    | 覆盖                                           |
| ----------------------- | ---------------------------------------------- |
| `just test-rust`        | 检查、物化、布局、调度与雅可比规划的 Rust 测试 |
| `just test-python-core` | `Compiler` 各分支与产物归档                    |
| `just test-codegen`     | 生成代码的行为（`tests/core/codegen`）         |

## 相关页面

- [声明与 IR](02-declaration-ir.md)：计划的上游
- [后端与代码生成](04-backends-codegen.md)：计划如何变成代码
- [运行时与产物](05-runtime-artifacts.md)：计划如何变成视图与函数
