# 架构与分层

`fly_ruler_std` 是建在 `fly_ruler_core` 之上的标准库：它只组合 core 的声明原语与运算，自己不维护第二条数值路径。改之前先分清是块、库还是运行设施，三者的验证方式不同。

## 分层

```mermaid
flowchart TB
  blocks["blocks/<br/>可声明 Block 与配置"]
  libs["libs/<br/>工程函数与线性系统工具"]
  runtime["runtime/<br/>环境、循环、记录、配平、线性化、拓扑查看"]
  core["fly_ruler_core<br/>Signal 运算、声明原语、编译与运行时视图"]
  blocks --> core
  libs --> core
  runtime --> core
```

| 分区 | 目录 | 形态 | 依赖 |
| --- | --- | --- | --- |
| 标准块 | `python/fly_ruler_std/blocks/` | `@fr.block(config=...)` 装饰的函数 + Pydantic 配置 | core 的 `fr.state`/`fr.input`/`fr.param`/`fr.dynamics`/`fr.next_step`/Signal 运算 |
| 工程函数 | `python/fly_ruler_std/libs/` | 接收并返回 `Signal` 的函数，或接收数组的数值工具 | core 的数学命名空间；数值工具只用数组运算 |
| 运行设施 | `python/fly_ruler_std/runtime/` | 已编译模型的环境包装、循环、记录、配平、线性化与拓扑查看 | `RuntimeInstance`、`VariableView`、拓扑读取，以及 CasADi（求解器）、Starlette/Uvicorn（Graph） |

目录分布：

```
blocks/{actuator,continous,discrete,physics,wind}/
libs/{atmosphere,coordinates,rotation,units}.py 与 libs/linear_system/{analysis,canonical,design,transform}.py
runtime/{env,loop,record,trim,linearize,graph}/
```

## 不变量

- **不复制物理**：标准物理能力复用已有块与库，不在新块里重写大气、风或六自由度方程。
- **不绑定后端**：运行方程只用 core 的 Signal 运算和后端 API；运行时数组操作走 `RuntimeOps`。声明期校验静态矩阵/表以及离线数组工具可以使用 NumPy，不承担后端 lowering。
- **符号路径不做真值分支**：CasADi 路径没有 Python 真值，JAX 路径要避免数据相关分支与动态 shape。
- **配置在声明期固定**：维度、接触点、暴露哪些参数由 Pydantic 配置和静态数据决定；运行期只能覆盖参数值，不能改结构。
- **公共 API 变化要外扩**：`runtime` 的公共 API 改动要同步示例、下游模型与文档。

## 三个分区的边界在哪

- **块**：会进入模型结构（端口、状态、参数、方程）。判据是「它需要出现在 `model.x`/`model.u`/`model.p` 里吗」。
- **库**：只在表达式里被调用（`atmos76`、`body_to_ned`），或纯数组计算（`lqr`）。判据是「它需要状态吗」。
- **运行设施**：在模型之外适配已编译模型状态（环境）、驱动时间（循环）、存数据（记录）、求解工作点（配平/线性化）或查看拓扑（Graph）。环境包装只管 `reset` / `step` 和 `State`，reward、done、episode 管理与 rollout 留给上层 RL 应用。

## 与 core 的接口面

std 使用的 core 能力集中在几处：

| 用途 | core 侧入口 |
| --- | --- |
| 声明块 | `fr.block`、`fr.state`、`fr.input`、`fr.param`、`fr.output`、`fr.dynamics`、`fr.next_step`、`fr.effects` |
| 信号运算 | `fr.math.*`（含 `stack`、`clip`、`norm` 等），`fr.constrain` |
| 编译与执行 | `compiler`、`targets`、`RuntimeInstance`、`VariableView`、`to_numpy` |
| 拓扑查看 | `model.program.system_ir`、`fly_ruler_core.artifacts.open(...).topology()` |
| 符号视图 | `model.sx`、`model.mx` 与 `model.function_set`（配平与线性化用） |

core 的分层见 [core 架构](../core/01-architecture.md)。

## 相关页面

- [块实现](02-blocks.md)：配置与声明原语的用法
- [运行时](03-runtime.md)：循环与记录
- [环境接口](/guide/components/std/08-env)：单步环境的用户用法
- [库与求解器](04-libs-solvers.md)：工程函数与配平、线性化
- [扩展 std](05-extending.md)：新增块与库的清单
