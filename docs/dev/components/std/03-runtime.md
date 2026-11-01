# 运行时工具导览

`fly_ruler_std.runtime` 消费编译模型与执行函数，为仿真提供环境适配、任务调度、记录、工作点分析和模型拓扑查看。各工具不参与声明期，按用途独立导入。

## 按职责阅读

| 工具 | 负责什么 | 开发者章节 | 用户手册 |
| --- | --- | --- | --- |
| `env` | 显式环境状态、reset/step、后端与批量适配 | [环境包装](06-runtime-env.md) | [环境接口](/guide/components/std/08-env) |
| `loop` | 时间推进、任务依赖、阶段排序、软实时与超限统计 | [循环与任务](07-runtime-loop.md) | [循环与调度](/guide/components/std/02-loops) |
| `record` | 样本规范化、Parquet 列布局、JSON 元数据、异步队列与回读 | [记录器与文件格式](08-runtime-record.md) | [记录与回读](/guide/components/std/03-record) |
| `graph` | 编译模型或磁盘产物的只读拓扑网页，不执行模型 | [Graph 实现](/dev/components/graph) | [Graph 用法](/guide/components/graph) |
| `trim`、`linearize` | 配平工作点、符号求导和线性模型 | [库与求解器](04-libs-solvers.md) | [配平与线性化](/guide/components/std/06-analysis) |

## 工具如何配合

环境接口适合由调用方控制每次 `step`；循环接口适合组织多个不同频率的任务。二者都是推进方式，记录器不强制选择其中一种。直接推进时在调用后 `record`；通过循环推进时注册 `record` 阶段的任务并依赖推进任务。

记录器只保存调用方提供的值，不调用模型、不推断采样时刻。`AsyncRecorder` 将样本转交同步记录器，文件布局与 `Recorder` 相同。回读数据时使用与记录相匹配的模型布局，Plot 从 Parquet 与可用的模型产物读取数据和描述；Graph 则直接从编译模型或产物读取拓扑，不读取记录文件。

## 改动的连带影响

- 环境字段与默认值：同步后端构造器、PyTree 与批量形状。
- 调度规则：同步任务校验、停止语义与超限统计。
- 记录列名或排列：同步 `layout.py`、`Loader`、Plot 的解析以及导出代码。
- 工作点配置：保持键顺序、切片与符号变量一致。

各章列出对应源码和最窄验证入口；整体边界见[架构与分层](01-architecture.md)。
