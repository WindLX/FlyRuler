# 诊断、编译报告与开发验证

深度开发时，先区分问题发生在声明、Rust 规划、后端生成、native 工具链还是运行期。相同的外层 `Compiler.compile` 调用可能经过不同的缓存路径；只看异常最后一行，容易修错位置。本章说明怎样沿当前实现定位问题，并选择能覆盖这次修改的验证入口。

## 源码阅读顺序

路径相对 `packages/fly_ruler/`：

| 顺序 | 源码 | 要回答的问题 |
| --- | --- | --- |
| 1 | `python/fly_ruler_core/compiler/compiler.py` | target 如何分派，哪个阶段失败，是否命中缓存 |
| 2 | `rust/src/compiler/diagnostics.rs`、`check.rs` 与 `check/` | Rust 诊断有哪些字段，检查由哪个子模块负责 |
| 3 | `rust/src/ffi/compiled.rs`、`diagnostic.rs` | 编译计划与诊断如何暴露给 Python |
| 4 | `python/fly_ruler_core/codegen/capabilities.py` | 模型已合法，但所选后端为何不能生成它 |
| 5 | `python/fly_ruler_core/progress.py` | 报告事件、耗时与终端输出的关系 |
| 6 | `python/fly_ruler_core/artifacts/store.py` | 缓存命中依据、schema 与文件校验 |

## 三类信息不要混用

| 信息 | 回答什么 | 数据位置 |
| --- | --- | --- |
| 结构诊断 | 声明的模型是否有效 | Rust `Diagnostic`，通过计划的 `diagnostics_list` 暴露 |
| 后端能力错误 | 有效模型是否能在当前后端生成 | `BackendCapabilityError` |
| 编译报告 | 编译在哪里耗时、哪些阶段复用 | `CompilationReport.events` |

Rust `Diagnostic` 包含 `level`、稳定的 `code`、可读 `message`、可选 `location` 与 `help`。`DiagnosticCollector` 累积信息并按严重级别排序。不是每条诊断都有位置或修复建议，消费方应按字段含义展示，不能从文案反推错误码。

Python `_format_compiler_diagnostics` 当前从 `plan.diagnostics_list` 筛选 error，生成 `FlyRuler compilation failed:` 加编号消息的 `ValueError` 文本；这个格式不是完整诊断对象的 JSON 输出。需要调查错误码与位置时应继续看 Rust 诊断产生点及绑定字段，不假定异常字符串保留了所有信息。

声明参数的直接校验也可能立即抛出异常，例如配置对象类型不符或声明期形状无法推断。Rust 的结构检查不能代替这些 Python 输入检查，结构诊断也不包含所有外部工具异常。

## 一次失败如何追踪

假设新增加的块出现输出维度错误，按以下顺序缩小问题：

1. 确认声明的 shape、dtype 和表达式形状，定位 `api/declarations.py` 与 `api/shape.py` 中的输入处理。
2. 若进入了 Rust 编译，检查 `check/outputs.rs`、`check/op_dims.rs` 等对应检查，以及错误码和上下文位置。
3. 检查 `compiler/compiler.py` 是否在 `plan.has_errors` 后抛出诊断，此时还没有完成后端生成，不应修改模板来掩盖结构问题。
4. 若计划通过而能力检查失败，转到 `codegen/capabilities.py` 和相应 lowering；以 `.backend`、`.operation`、`.path`、`.reason` 定位被拒绝的表达式。
5. 若生成物能够运行但数值错误，对照运行 ABI、变量切片、步前/步后输出与展平顺序，使用解析值或手推递推验证。

结构检查按不同问题分别收集诊断，但某些前置失败会阻止继续规划。不要依赖“一次失败必然报告所有潜在错误”来编写调用方逻辑。

## 编译报告与耗时

`CompilerSpec.verbosity` 取 `quiet`、`summary`、`detailed`、`debug`，默认 `quiet`。`color` 控制终端渲染。成功返回的模型可通过 `model.compilation_report` 查看报告；终端静默不代表没有收集事件。

`CompilationReport` 记录操作类型、名称、目标、总耗时和事件元组。每个 `CompilationEvent` 有 `stage`、`status`、可选 `elapsed_seconds`、`message` 与标量 `details`。事件按发生顺序保存，耗时不是模型语义，也不进入内容键。

| 现象 | 应查看的证据 |
| --- | --- |
| 重编译看起来没有执行 | `program` / `plan` 的 `cache_hit` 与 `cache_miss` |
| 首次编译长时间停顿 | 是否等待 artifact 锁、是否已经进入 `rust` 或 `program` 阶段 |
| Rust 阶段耗时较长 | `rust` 事件是整个 PyO3 编译调用的耗时，不是每个 Rust pass 的细分统计 |
| native 编译失败 | configure/build 事件及工具链日志；debug 模式可镜像外部输出 |
| 裁切警告看起来和死分支数不一致 | `model.optimization.entries` 与 `removed_branches` 的不同统计单位 |

事件类型支持 `failed`，但失败操作不保证返回一个完整的 `CompilationReport`：调用可能在 `finish` 之前抛出异常。错误定位应结合异常与当次终端/工具链日志，而不是要求失败后仍能从模型取报告。

## 缓存如何影响排障

`_ArtifactStore.locate_program` 先从当前 builder 的规范 IR 计算 system 键，再结合原生扩展内容与 plan schema 计算 plan 键，最后结合后端、依赖库版本、数值设置和生成器指纹计算 program 键。正常的声明结构变化会改变 system 键，不需要每次手工删缓存。

`cache_policy="rebuild"` 用于主动重建，`"off"` 用于不使用持久化缓存的调查；`"readonly"` 只接受已有产物。缓存文件损坏或 schema 不匹配不是静默回退条件，应按校验错误调查。自定义后端的外部实现变更是否进入内容键，则要看其当前指纹约定，不能由内置后端行为外推。

修改 Rust 后，先重建并安装扩展，再运行 Python 回归，否则 Python 进程可能仍在加载旧 `_core`。修改 `.pyi` 只会改变类型检查视图，不会更新运行中的扩展实现。

## 按修改面选择回归

以下命令在 `packages/fly_ruler/` 运行，依据当前 `justfile`。下划线 recipe 是可调用的私有入口，默认 `just --list` 不显示。

| 修改面 | 最窄入口 | 还要核对什么 |
| --- | --- | --- |
| 装饰器、声明参数 | `just test-python-one tests/core/test_api_compliance.py` | `.pyi`、导出名与完整路径 |
| Rust 检查与规划 | `just _test-rust` | `just _build-dev` 后的 Python 调用链 |
| lowering、资源生成 | `just test-python-one tests/core/codegen` | NumPy/CasADi/JAX/Torch 独立预期值 |
| Torch 后端与批量视图 | `just test-python-one tests/core/test_torch_codegen.py` | 设备/精度产物键与外层求导；`test_torch_batch.py`、`test_torch_artifacts.py` 覆盖 `batched` 视图与 bundle 往返 |
| 执行切片 | `just test-python-one tests/core/test_pruning_semantics.py` | contracts、lifecycle 与各入口根集合 |
| 变量与执行 ABI | `just test-python-one tests/core/test_runtime_contracts.py` | dtype、空空间、矩阵与批量形状 |
| artifact 与缓存 | `just test-python-one tests/core/test_compiler_artifacts.py` | cold/warm、readonly/rebuild、schema 和校验和 |
| 模型保存与搬迁 | `just test-python-one tests/core/test_runtime_bundles.py` | 新进程加载、资源依赖和数值设置 |
| 混合状态默认值 | `just test-python-one tests/core/test_state_default_runtime.py` | 保存恢复、离散更新与输出时序 |

回归预期应来自解析解、手推方程或明确的错误契约，不能由被测输出自身生成。一个后端通过不代表其他 adapter 在相同 interface 上遵守了相同的数值语义。

## 交付前的验证范围

`just check` 覆盖版本、Rust、core/std、示例与发行验收程序的静态检查；`just test` 执行 Rust、Python 与教学源回归。不要把这些宽入口描述成只覆盖某一个目录。根目录的 `just check-packages` / `test-packages` 还覆盖 RL 等共享包范围。

仅修改开发文档时，在根目录运行 `just check-docs` 与 `just test-docs`，分别检查构建、格式、内容、引用、生成参考漂移，以及文档单测、图示与教学源。修改源码公共 interface 时，还要同步用户手册、生成参考和下游使用处。

## 相关页面

- [架构与分层](01-architecture.md)
- [编译与计划](03-compile-plan.md)
- [运行时与产物](05-runtime-artifacts.md)
- [扩展 core](06-extending.md)
- [编译问题的用户排障](/guide/components/core/07-troubleshooting)
