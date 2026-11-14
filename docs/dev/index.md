# 开发者手册

开发者手册面向要改动 FlyRuler 实现的人：从源码位置、分层边界，到每一层用什么命令验证。第一次使用 FlyRuler 请先读[用户手册](../guide/)；这里假定你已经跑过[混合系统实作](../guide/tutorials/hybrid-system.md)，知道声明、编译、执行和记录各自在做什么。

## 分层

```mermaid
flowchart TB
  std["fly_ruler_std<br/>标准 Block、工程函数、仿真与记录"]
  dsl["fly_ruler_core 声明层<br/>block / system / dynamics / next_step"]
  ir["Rust：PyIrBuilder、模型与 IR"]
  compiler["Rust：编译、规划与诊断"]
  lowering["Python：按后端 lowering 与 codegen"]
  target["TargetProgram<br/>目标文件闭包"]
  model["runtime.bind / RuntimeInstance<br/>变量视图与可执行函数"]
  std --> dsl
  dsl --> ir
  ir --> compiler
  compiler --> lowering
  lowering --> target --> model
  model --> std
```

Python 声明层只负责把声明写进 Rust 的 `PyIrBuilder`，不维护第二套建模图；Rust 侧负责模型、IR、编译与诊断；FFI 只暴露入口，不承载算法；Python 侧的后端 lowering 与代码生成把编译计划变成 NumPy、CasADi、JAX 上的函数；`fly_ruler_std` 用 core 的 Signal 操作搭建可复用的 Block、工程函数和运行设施。改一处实现之前，先确认它属于哪一层——跨层的捷径通常会在某个后端上暴露出来。

## 从哪里开始

| 你的目标 | 先读 |
| --- | --- |
| 确定模块公开面、辅助代码位置与注释深度 | [Python 模块、命名与注释规范](python-module-conventions.md) |
| 选择 dataclass、Pydantic 或运行状态类 | [Python 数据对象规范](python-data-models.md) |
| 改声明接口、符号操作或后端 lowering | [fly_ruler_core 实现](components/core.md) |
| 加标准物理块、工程函数或记录工具 | [fly_ruler_std 实现](components/std.md) |
| 改某个飞行器模型的气动表、参数或布局 | [quad](components/quad.md)、[gtm](components/gtm.md)、[f16](components/f16.md)、[evtol](components/evtol.md) |
| 改产物拓扑图或曲线查看器 | [graph 实现](components/graph.md)、[plot 实现](components/plot.md) |
| 改文档站、生成器或门禁 | [docs 实现](components/docs.md) |
| 改视景协议或实体手柄读取 | [proto 实现](components/proto.md)、[fly_stick 实现](components/fly_stick.md) |
| 知道某个文件归谁管 | 主仓根目录 `README.md` 的工作区布局 |
| 知道文档怎么维护 | 主仓根目录 `CONTRIBUTING.md` |

## 验证入口

在 `packages/fly_ruler/` 下用 `just --list` 查看日常入口；下表按用途列出常用命令：

| 目标 | 命令 |
| --- | --- |
| core 与 std 的类型与 lint | `just check` |
| Rust 单元测试 | `just _test-rust`，单个用 `cargo test --manifest-path rust/Cargo.toml --lib --all-features -- <name>`（在 `packages/fly_ruler/` 下执行） |
| Python 测试 | `just test-python`，单个用 `just test-python-one <path>` |
| 分组测试 | `just test`，细分用 `just test-python-one <测试目录>` |
| 交付前 | `just pre-commit` |

主仓根目录提供日常聚合入口：`just check`、`just test`、`just pre-commit`，以及 `just check-packages`、`just check-models`、`just check-toolkit`、`just check-docs` 和对应的 `test-*` 分组。独立 SDK 与 Godot 不进入默认范围，分别通过 `just check-sdk` / `just test-sdk` 和 `just check-viz-sensitive` / `just test-viz-sensitive` 显式选择。组件细项仍可直接运行，但不会出现在根 `just --list` 中：

| 目标 | 命令 |
| --- | --- |
| Graph Python 服务与 CLI | `cd packages/fly_ruler && just test-python-one tests/std/runtime/graph`，静态检查归 `just check` |
| Graph 前端 | `cd packages/fly_ruler/graph && just check` / `just test` / `just test-browser` |
| 曲线查看器 | `cd packages/fly_ruler/plot && just check` / `just test` |
| Graph/Plot 前端与 Plot 后端 | 根 `just check-toolkit` / `just test-toolkit` |
| 文档站门禁 | `just check-docs`（构建与链接、正文、API、docstring 门禁）、`just test-docs`（再加图示、示例与参考漂移） |

先跑最窄的相关检查，再跑适用的分组入口，并如实记录没有运行的项。GTM/F16 系统回归在同一测试文件内复用相同配置的编译结果，每项测试仍独立构建状态、输入与参数；GTM 全套保持按文件隔离进程，避免大型后端图累积内存。根 `just pre-commit` 通过共享依赖只执行一次文档构建与静态检查，独立 `just test-docs` 保持完整覆盖。core 的严格 mypy 与 std 的现有类型边界分开维护，合并配置不能降低 core 的严格度。

## 改动约定

行为变化先有回归测试：数值能力要写清推导依据，公共 API、模型布局或协议的变化要同步下游实现与文档。PyO3 的改动必须同步 `python/fly_ruler_core/_core.pyi`、wrapper 与回归测试；codegen 改动要重新生成产物并运行生成结果。

文档侧：新增页面在 `docs/.vitepress/config.mts` 登记，路由与 Markdown 文件路径保持一致；数学公式、代码块语言和命令必须通过文档站的 production build；示例使用完整 FlyRuler 路径和当前 runtime API。完整的文档维护规范见主仓根目录的 `CONTRIBUTING.md`。

## 相关页面

- [fly_ruler_core 实现](components/core.md)：声明、编译与后端实现的修改入口
- [fly_ruler_std 实现](components/std.md)：标准块、工程函数与记录工具的扩展方式
- [编译与后端](../guide/concepts/compilation.md)：使用者视角的编译语义
- [API 参考](../api/)：公开接口的完整签名
