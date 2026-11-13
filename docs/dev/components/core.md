# core 实现：分层、接口与扩展

`fly_ruler_core` 的实现跨 Python、Rust 与绑定层：Python 声明层把声明写进 Rust 构建器，Rust 负责模型、IR、编译与诊断，Python 的另一半实现各后端的 lowering 与代码生成。改一个功能之前先确认它属于哪一层，否则很容易只在一个后端上通过。这页给出全局概览与公开接口，逐层的细节见各章。

## 章节导览

| 章节 | 内容 |
| --- | --- |
| [架构与分层](core/01-architecture.md) | 三层职责、不变量、从声明到执行的六个阶段 |
| [声明与 IR](core/02-declaration-ir.md) | 声明函数、装饰器、FFI 句柄与 Rust 语义 IR |
| [编译与计划](core/03-compile-plan.md) | 静态检查、物化、布局、调度、雅可比与诊断 |
| [后端与代码生成](core/04-backends-codegen.md) | 后端协议、内置后端、目标与能力检查 |
| [运行时与产物](core/05-runtime-artifacts.md) | 变量视图、批量模型、内容寻址存储 |
| [扩展 core](core/06-extending.md) | 新增算子、后端与块的清单与门禁 |

## 深入实现的专题

| 专题 | 关键问题 |
| --- | --- |
| [声明上下文与实例构建](core/07-declaration-build.md) | 函数执行时写进哪个 builder，配置与实例路径何时固定 |
| [检查、布局与执行计划](core/08-plan-pipeline.md) | IR 如何成为路由、向量布局、调度与执行切片 |
| [后端 lowering 与生成链](core/09-backend-lowering.md) | Backend、RuntimeOps、生成器、target 与线程浮点作用域各承担什么 |
| [变量视图与运行 ABI](core/10-runtime-abi.md) | 路径如何映射数组，矩阵、批量和步进时序怎样保持一致 |
| [产物与缓存生命周期](core/11-artifact-lifecycle.md) | system/plan/program 内容键、恢复、归档与资源如何关联 |
| [编译、产物与导出重构设计](core/16-model-artifact-export-design.md) | Python 编排的目标契约、稳定区边界与下游迁移 |
| [阶段化整理与 Torch 撤回设计](core/17-stage-pipeline-design.md) | 四项深层整理的目标目录、单向阶段、对象取舍与迁移验收 |
| [诊断与开发验证](core/12-diagnostics-verification.md) | 从错误阶段选源码入口和回归，区分缓存与数值问题 |
| [用户算子的 IR 与后端绑定](core/14-operators.md) | 数学契约、用户导数、实现快照、缓存修订与新进程恢复 |
| [编译资源治理](core/15-compilation-resources.md) | 实际 DAG 节点与深度预算、共享持久化及阶段诊断 |
| [插值性能基准](core/13-interpolation-benchmarks.md) | 规则大表、嵌套 AD、GTM 整机与 CPU/GPU 的成本和精度 |

## 按修改目标选阅读路线

- 修改声明或增加符号操作：声明与 IR → 声明上下文 → 检查与计划 → 后端 lowering → 扩展 core。
- 实现用户算子或修改 call 机制：用户算子章节 → 后端 lowering → 产物生命周期。
- 修改执行或增加后端：后端与代码生成 → 后端 lowering → 运行 ABI → 诊断与开发验证。
- 修改缓存、序列化或模型搬迁：运行时与产物 → 产物生命周期 → 运行 ABI → 新进程恢复回归。
- 调查错误结果：先读诊断与开发验证，确认阶段，再进入对应专题；以计划和运行契约核对，不从某一生成后端的偶然行为反推模型语义。

各章用源码阅读表定位实现，用数据流与不变量解释为什么这些文件需要一起修改。API 参考用于查精确签名，开发手册用于理解调用关系、所有权和变更影响。

## 架构原理

```mermaid
flowchart TB
  std["fly_ruler_std<br/>标准 Block、工程函数、仿真与记录"]
  dsl["fly_ruler_core 声明层<br/>block / system / dynamics / next_step"]
  ir["Rust：PyIrBuilder、模型与 IR"]
  compiler["Rust：编译、规划与诊断"]
  analysis["Python：共同活根、算子绑定与资源分析"]
  lowering["Python：按后端 lowering 与 codegen"]
  model["RuntimeInstance<br/>变量视图与可执行函数"]
  std --> dsl
  dsl --> ir
  ir --> compiler
  compiler --> analysis --> lowering
  lowering --> artifact["TargetProgram<br/>闭合文件"] --> model
```

Python 声明层只把声明写进 Rust 的 `PyIrBuilder`，不维护第二套建模图；Rust 侧持有模型、IR、编译与诊断；FFI 只暴露入口，不承载算法；Python 侧的后端 lowering 与代码生成把编译计划变成 NumPy、CasADi、JAX 上的函数。

### 一次编译经过的步骤

1. **声明期**：`@fr.block` 与 `@fr.system` 的函数体执行一次，把信号、端口、方程与连接写进 `PyIrBuilder`。这个阶段构造结构与表达式，配置常量和默认值可为数值，但不执行仿真。
2. **模型与 IR**：Rust 侧把声明固定成系统结构（`PySystemIr`）、表达式节点（`PyExprNode`）与实例接口（`PyBlockInterface`），并把结构问题记成诊断（`PyDiagnostic`）。
3. **编译与准备**：`compiler.prepare` 解析模型数值设置、完成资源数学准备，并把封口系统 IR 编译成 `PyCompiledPlan`，其中包含变量空间、向量布局、切片计划、雅可比计划与派生量布局。`ModelProgram.resources` 保存完整准备结果，`program_key` 区分数值设置、实际布局和数学资源，`plan_key` 只标识底层计划。默认开启的依赖裁切在这一步算出 `full`、`continuous`、`dynamics`、`transition`、`start_transition`、`end_transition`、`constraint`、`observation` 八个执行切片，记录每个执行入口依赖哪些表达式根。诊断按阶段收集并格式化为错误清单；前置失败会阻止依赖它的后续处理。
4. **lowering 与代码生成**：`compiler.compile` 消费已准备的 `ModelProgram`、目标与 `CompileOptions`，生成源码、符号图或已构建扩展，不创建数值运行实例。`prune_unused` 开启时只生成切片选中的活根与它们引用到的资源，关闭时按完整计划生成；`model.optimization` 的只读报告也从同一份切片数据算出。
5. **产物落盘**：内部 `_ArtifactStore` 把系统 IR、编译计划、后端源码与 native 产物写进 `OperationContext.store`，维护 manifest、文件角色与校验和，并按内容键和 `OperationContext.cache` 决定复用还是重建。这里有三层独立版本：外层 artifact manifest 为 schema 7；Python plan artifact 的 metadata 与 `plan_summary.json` 为 schema 9，其中摘要包含变量布局；压缩的 Rust `CompiledPlan` envelope 为 schema 11。后端程序布局另存为 `layout.json`，bundle 保存时也会携带布局。
6. **运行绑定**：`runtime.bind` 从 `TargetProgram` 加载文件，创建 `BoundProgram` 和独立执行工作区；`RuntimeInstance` 引用该目标，对外暴露变量视图与执行函数。

### 语义边界

- **完整路径是公共定位方式**：`Root.plant::x` 是根系统下 `plant` 拥有的信号 `x`，`Root::position` 是根系统导出的输出。Python 侧不暴露 Rust 的数字 `PortId`，端口、信号与布局都通过变量视图访问，下标不会写进用户代码。
- **诊断按阶段定位**：声明 API 可即时抛错，编译阶段收集结构问题；修正后重新声明或编译，运行期不重复编译结构检查。
- **目标与 backend 分开**：`targets.*` 选择内置编译目标，`backends.*` 提供 backend 实现及运行时数组操作；自定义 backend 通过 `targets.PythonTarget(backend)` 传给编译器。NumPy、CasADi、JAX 的 lowering 不同，语义必须一致。
- **JAX 执行策略是进程级状态**：JAX 默认使用 float32，FlyRuler 不会自动启用 x64。平台、预分配与 64 位开关都是进程级设置；需要 float64 时，用 `configure_jax_runtime` 在首次导入 JAX 前显式确定。`model.to_numpy` 即使将结果转成 NumPy float64，也不能恢复先前 float32 运算已经舍入的精度；NumPy 与 CasADi 没有这层状态。
- **资源载荷留在 Python 侧**：`fr.resource` 注册的表数据由 Python 侧的 lowering 处理，Rust 只接收编译元数据，FFI 不传输大数组。

编译期职责在三处闭合：`_PlanExpressions` 统一活根与阶段选择；`model/operators.py` 保存数学契约，`operators` 解析活调用的目标要求并建立实现快照；`_ResourceCatalog` 解析固定资源布局，资源 adapter 决定后端初始化与共享轴。生成分析仅在本次生成操作中局部复用；`ArtifactDraft` 只交付文件，`TargetProgram` 持有已发布闭包，`runtime.bind` 另建 `BoundProgram` 与实例工作区。CasADi 图编解码归产物层，数值适配归运行层；三个 C 目标共用稳定 C 符号/文件计划。详细数据流见[后端 lowering](core/09-backend-lowering.md)与[产物生命周期](core/11-artifact-lifecycle.md)。

## 公开接口

根包只导出 `compiler`、`artifacts`、`projects` 和三类设置。声明、运行实例与类型从所属模块显式导入；完整公共面按下面四组查找：

| 分组 | 代表名字 | 说明 |
| --- | --- | --- |
| 声明 DSL | `fr.block`、`fr.system`、`fr.state`、`fr.dynamics`、`fr.export`、`fr.connect` | 构建期写入模型的全部动作，定义在 `python/fly_ruler_core/api/` |
| 编译、产物与运行 | `compiler`、`artifacts`、`projects`、`runtime`、`ModelSettings`、`CompileOptions`、`OperationContext` | 准备模型、生成目标、绑定运行、保存与工程导出；其他类型从所属模块显式导入 |
| 变量与取值 | `VariableView`、`VariableInfo`、`BuildValue`、`RuntimeInput`、`NumpyArray` 等 | 初值、参数覆盖与运行期输入的载体 |
| 绑定类型与命名空间 | `api.types.Signal`、`BlockHandle`、`SubsystemHandle`、`fr.math`、`fr.resource`、`ops` | 声明类型从 `fly_ruler_core.api.types` 导入；`fr.math` 与 `fr.resource` 是声明门面，`ops` 是 `fly_ruler_core.model.operators` 的本地别名 |

执行时常用的三个接口如下；模型程序、目标程序与实例的生命周期见[产物专题](core/11-artifact-lifecycle.md)：

| 对象 | 关键成员 | 用途 |
| --- | --- | --- |
| `RuntimeInstance` | `x`、`xdot`、`xd`、`u`、`p`、`y`、`effects`、`continuous_fn`、`discrete_fn`、`constrain_fn`、`flow_fn`、`n_x` 等维度属性、`to_numpy`、`dump` | 执行与变量读写；`to_numpy()` 将后端数组显式转换为宿主 NumPy |
| `VariableView` | `build`、`default`、`read`、`keys`、`names`、`infos`、`layout_rows`、`info`、`resolve`、`slice_for` | `keys`、`names`、`infos` 是按计划顺序排列的只读属性；`build()` / `read()` 映射扁平向量 |
| `Artifact` | `kind`、`key`、`path`、`cache_hit`、`files`、`dependencies`、`metadata` | 编译产物的索引；文件角色由 `ArtifactFile` 枚举 |

逐模块的签名、参数语义与示例见[API 参考](../../api/core/index.md)。

## 扩展点

只需扩展求值或导数时，使用[用户算子](core/14-operators.md)；新增一个 Rust 内建符号操作，按这个顺序做，避免只在一个后端上通过：

1. 明确参数、维度与 dtype、支持的 target/backend、数学依据和错误行为。
2. 同步 Rust 的 IR 与编译器：新节点要能进入模型、参与规划并产生诊断。
3. 同步每个后端的 lowering 与模板，NumPy、CasADi、JAX 的语义必须一致。
4. 用独立于实现的预期值验证，例如手推递推或解析解。
5. 跨越 FFI 边界时同步 `_core.pyi`、wrapper 与类型检查；涉及 codegen 时重新生成并运行生成物。

路径相对 `packages/fly_ruler/`：

| 改动目标与源码位置 | 首先验证 |
| --- | --- |
| **声明函数与符号操作**：`python/fly_ruler_core/api/` | `just test` |
| **Rust 模型、IR 与规划**：`rust/src/model/`、`rust/src/ir/`、`rust/src/compiler/` | `just _test-rust` |
| **PyO3 公共入口与类型声明**：`rust/src/ffi/`、`python/fly_ruler_core/_core.pyi` | `just _test-rust`、`just check` |
| **NumPy、JAX lowering 与模板**：`python/fly_ruler_core/codegen/python/` | `just test-python-one tests/core/codegen` |
| **CasADi、native 与 C++ codegen**：`python/fly_ruler_core/codegen/casadi/` | `just test-python-one tests/core/codegen` |
| **编译产物存储与变量视图**：`python/fly_ruler_core/artifacts/store.py`、`artifacts/publication.py`、`model/assets.py`、`runtime/` | `just test` |
| **后端选择与运行时 ABI**：`python/fly_ruler_core/backends.py`、`backends.py` | `just test` |
| **JAX 进程级配置**：`python/fly_ruler_core/runtime/jax_config.py` | `just test` |

FFI 只暴露入口，不承载并行算法；Python 的 resource payload 留在 Python 侧，Rust 只接收编译元数据。PyO3 的改动必须同步 `_core.pyi`、wrapper 与回归测试。Rust 侧的公开条目用中文 `///` 注释，随 `cargo doc` 发布。

## 验证

在 `packages/fly_ruler/` 下：

| 命令 | 覆盖范围 |
| --- | --- |
| `just check` | 版本、Rust、core/std、示例与发行验收静态检查 |
| `just test` | Rust、core/std、发行包结构和教学源回归 |
| `just _test-rust` | Rust 库单元测试 |
| `just test-python-one tests/core/codegen` | 生成代码的行为（`pytest tests/core/codegen`） |
| `cargo doc --manifest-path rust/Cargo.toml --document-private-items` | 生成 Rust 文档，含私有项 |
| `just pre-commit` | 交付前的完整门禁 |

只跑单个测试文件时直接用虚拟环境里的 pytest，例如 `just test-python-one tests/core/test_api_compliance.py`。

在 `docs/` 下，注释与 API 参考由门禁守住：

| 命令           | 覆盖范围                                              |
| -------------- | ----------------------------------------------------- |
| `just api`     | 重新生成 `docs/api/core` 与 `docs/api/std`            |
| `just _drift`  | 检查生成结果是否与源码注释一致                        |
| `just _report` | 列出缺少摘要或小节注释的公开对象与 docstring 风格问题 |
| `just test`    | 文档站全部门禁，含链接、正文、图示、示例与注释检查    |

`just _drift` 与 `just _report` 是私有 recipe，不在 `just --list` 里。

## 相关页面

- [std 实现](std.md)：构建在 core 之上的 Block、工程函数与运行设施
- [声明式建模](../../guide/concepts/modeling.md)：使用者视角的声明方式
- [API 参考](../../api/core/index.md)：`fly_ruler_core` 的完整签名
