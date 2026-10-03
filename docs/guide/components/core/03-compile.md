# 编译与后端

声明只是把模型描述出来，真正能跑的东西是编译产物。`fr.Compiler` 接收一个 `CompilerSpec`，把 `System.build(...)` 生成的顶层 IR 编译成某个后端上的 `CompiledModel`；缓存策略、进度报告和产物保存都挂在同一条流程上。

对应示例：`packages/fly_ruler/examples/core/compile.py`（对应当前示例目录里的 `core.compile` 主题）。

## 最小可运行

<<< @/../packages/fly_ruler/examples/core/compile.py#03-compile-1

<<< @/../packages/fly_ruler/examples/core/compile.py#03-compile-2

| 字段 | 默认值 | 含义 |
| --- | --- | --- |
| `integrator` | `"euler"` | 连续状态的积分方法名 |
| `so3_integrator` | `"rkmk"` | SO(3) 状态的积分方式，可选 `"rkmk"` 或 `"projected"` |
| `dt` | `0.01` | 离散化步长，单位为秒 |
| `artifact_dir` | `build/flyruler` | 编译产物的根目录 |
| `cache_policy` | `"reuse"` | 产物复用策略：`"reuse"`、`"rebuild"`、`"readonly"`、`"off"` |
| `verbosity` | `"quiet"` | 编译进度输出级别 |
| `color` | `True` | 终端输出是否着色 |

`compiler.spec` 可以回读全部字段。三个内置后端分别由 `fr.targets.numpy`、`fr.targets.casadi`、`fr.targets.jax` 表示，也可以用 `fr.targets.PythonTarget(fr.backends.numpy)` 这样显式构造；`fr.backends.numpy.name` 给出后端的名字，用于打印与断言。同一份 IR 可以编译成多个后端的模型，声明代码完全不用改。

## 缓存与编译报告

每次 `compile(...)` 都会产出一份 `CompilationReport`：`operation`、`name`、`target` 说明这次编译做了什么，`events` 是分阶段的事件流，`total_seconds` 是总耗时。事件里带着 `stage`、`status`、`message`、`elapsed_seconds` 与 `details`，命中已有产物的事件状态是 `cache_hit`，因此「这次到底编了什么、有没有复用」可以直接从报告里读出来：

<<< @/../packages/fly_ruler/examples/core/compile.py#03-compile-3

`cache_policy` 决定怎么处理已有产物：`"reuse"` 命中就复用、缺失才编；`"rebuild"` 每次重编；`"readonly"` 只允许复用、缺失即失败；`"off"` 关闭产物缓存。想让 report 更啰嗦，把 `verbosity` 调成 `"detailed"`，编译过程会按阶段打印进度。

## 保存、检查与恢复产物

编译后的模型可以落盘成一个 artifact，之后再从磁盘恢复：

<<< @/../packages/fly_ruler/examples/core/compile.py#03-compile-4

`compiler.save(model, output_dir=...)` 返回 artifact，`artifact.path` 是落盘位置；`compiler.inspect(path)` 读回元数据，里面记着 `kind`、`backend`、`target`、`batch_size` 与 `settings`；`compiler.load(path, target=...)` 按给定后端把模型恢复出来，返回的 `CompiledModel` 与刚编译出来的用法完全一致。恢复时要用与保存时一致的后端，跨后端恢复会走重新生成。

## 边界与常见坑

| 现象 | 先查什么 |
| --- | --- |
| 编译报后端不可用 | 该后端没装：JAX 需要 `uv add "fly-ruler[jax]"`，CasADi 随发行包一起装 |
| `cache_policy="readonly"` 下报产物缺失 | 这正是该策略的语义：只复用、不重编；换 `"reuse"` 或 `"rebuild"` |
| 改了声明但结果没变 | 默认 `"reuse"` 按声明内容、编译器设置与后端内容做键；确认改动进了 `System.build()`，或临时用 `"rebuild"` |
| 想知道这次编译复用了什么 | 读 `model.compilation_report.events`，看 `cache_hit` 事件与各阶段耗时 |
| `compilation_report` 是 `None` | 从磁盘 `load` 回来的模型没有编译过程，报告为空；需要报告就用 `compile` |
| JAX 策略没生效 | `fr.configure_jax_runtime(...)` 是进程级设置；JAX 默认 float32，FlyRuler 不自动开 x64。需要 float64 时，在首次导入 JAX 前显式设置 `enable_x64=True` |
| JAX 与高精度参考有差异 | JAX 默认 float32；转成 NumPy float64 不会恢复已舍入精度。参考要求 float64 时，按误差预算显式启用 x64 |
| 产物目录越积越多 | `artifact_dir` 下按模型与后端分目录；不想要缓存在 spec 里设 `cache_policy="off"` 并指定临时目录 |

## 这一章用到的 API

- [编译器与编译计划](/api/core/compiler/index)：`Compiler`、`CompilerSpec`
- [编译进度与报告](/api/core/progress)：`CompilationReport`、`CompilationEvent`、`CompilationVerbosity`
- [后端与目标](/api/core/targets)：`targets.numpy`、`targets.casadi`、`targets.jax`、`PythonTarget`
- [后端实现](/api/core/backends)：`backends.numpy` 等后端对象
- [编译产物](/api/core/artifacts/index)：`save`、`inspect`、`load` 与 artifact 元数据
- [JAX 运行期策略](/api/core/jax_runtime)：`JaxRuntimePolicy`、`configure_jax_runtime`
- 概念页[编译与后端](/guide/concepts/compilation)：缓存策略、产物目录与跨后端差异
