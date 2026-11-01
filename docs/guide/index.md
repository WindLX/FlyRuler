# 用户手册

FlyRuler 让你用 Python 声明飞行器的动力学、执行机构与传感器，编译成可以直接调用的数值函数，推进状态、记录结果，再用数据和曲线检查模型行为。读完用户手册，你就能独立完成一次"建模 → 编译 → 仿真 → 记录 → 回读"的完整流程，并能解释每一步里数组、时间戳和状态的来源。

## 一次仿真的流程

```mermaid
flowchart LR
  declare["@fr.block / @fr.system<br/>声明信号与方程"] --> compile["Compiler<br/>编译到 NumPy / CasADi / JAX / Torch"]
  compile --> step["discrete_fn<br/>按 dt 推进状态"]
  step --> record["Recorder<br/>写入 Parquet"]
  record --> inspect["Loader / Plot<br/>回读与曲线比较"]
  compile --> topology["Graph<br/>查看模型拓扑"]
```

声明阶段只描述信号和关系，不产生数值；编译阶段把声明变成某个后端上的可执行函数；执行阶段由你决定初值、输入和循环方式；记录阶段把结果落到 Parquet，交给 Loader 或 Plot 分析；Graph 在编译后即可查看模型拓扑，不依赖记录文件。

## 阅读路线

| 你的情况 | 建议顺序 |
| --- | --- |
| 第一次接触 FlyRuler | [安装](installation.md) → [首个完整任务](quickstart.md) |
| 想知道声明函数各自做什么 | [声明式建模](concepts/modeling.md) |
| 想换后端、调积分器或缓存策略 | [编译与后端](concepts/compilation.md) |
| 结果和手算对不上 | [混合状态与输出时序](concepts/state-timing.md) |
| 要保存并分析仿真结果 | [记录与回读](runtime/recording.md) |
| 想直接用现成的飞行器模型 | [模型](#模型)一节：[quad](components/quad.md)、[gtm](components/gtm.md)、[f16](components/f16.md)、[evtol](components/evtol.md) |
| 要读源码、改实现 | 转到[开发者手册](../dev/) |

## 生态一览

`fly-ruler` 是统一发行名，`fly_ruler_core` 与 `fly_ruler_std` 是保留的两个导入名，二者与 `fr-graph`、`fr-plot` 共享版本号。下表说明各组件与工具在系统里的位置，写进文档的部分可以直接点开。

| 组件 | 负责什么 |
| --- | --- |
| [core](components/core.md) | 声明式建模 DSL、Rust IR 与编译器、NumPy / CasADi / JAX / Torch 后端与代码生成 |
| [std](components/std.md) | 可复用的标准 Block、工程函数、配平、线性化、仿真循环与记录回读 |
| [graph](components/graph.md) | std runtime 的模型拓扑查看器，提供 Python 接口与 `fr-graph` CLI |
| [plot](components/plot.md) | 只读落盘 Parquet 的结果查询与曲线工作区 `fr-plot` |
| [proto](components/proto.md) | 协议、数据内核与跨语言 SDK，独立子模块 |
| [fly_stick](components/fly_stick.md) | Linux 操纵杆 SDK，独立子模块 |
| [docs](components/docs.md) | 本手册、开发者手册与 API 参考，以及可执行的教学代码 |
| RL | 与模型无关的强化学习算法包；环境单步接口由 std 提供 |
| PX4 | MAVLink / HIL 通信 SDK，独立子模块 |
| viz | Godot 可视化应用，独立子模块 |

## 模型

模型是用 core 与 std 搭起来的完整飞行器，可以单独编译、仿真、配平和线性化。它们共用同一套约定：状态用 NED 坐标与 FRD 机体轴，四元数按 scalar-first 顺序 `[w, x, y, z]`，对外一律使用 SI 单位。每个模型页写清它的适用范围、系数来源和可以复现的验证。

| 模型 | 负责什么 |
| --- | --- |
| [quad](components/quad.md) | 四旋翼六自由度模型 |
| [gtm](components/gtm.md) | NASA Generic Transport Model 模型与冻结参考轨迹回归 |
| [f16](components/f16.md) | pyf16 / HIFI 气动表移植，对外使用 SI 单位与 NED / FRD 坐标系 |
| [evtol](components/evtol.md) | 开发中：执行机构与刚体已接好，推进与气动力尚未接齐，机体力与力矩由调用方提供 |

## 相关页面

- [安装](installation.md)
- [首个完整任务](quickstart.md)
- [开发者手册](../dev/)
