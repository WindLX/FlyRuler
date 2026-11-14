# 用户手册

FlyRuler 让你用 Python 声明飞行器的动力学、执行机构与传感器，编译成可以直接调用的数值函数，推进状态、记录结果，再用数据和曲线检查模型行为。读完用户手册，你就能独立完成一次"建模 → 编译 → 仿真 → 记录 → 回读"的完整流程，并能解释每一步里数组、时间戳和状态的来源。

## 一次仿真的流程

```mermaid
flowchart LR
  declare["@fr.block / @fr.system<br/>声明信号与方程"] --> compile["prepare / compile / bind<br/>生成并绑定数值实例"]
  compile --> step["discrete_fn<br/>按 dt 推进状态"]
  step --> record["Recorder<br/>写入 Parquet"]
  record --> inspect["Loader / Plot<br/>回读与曲线比较"]
  compile --> topology["Graph<br/>查看模型拓扑"]
```

声明阶段只描述信号和关系，不产生数值；编译阶段把声明变成某个后端上的可执行函数；执行阶段由你决定初值、输入和循环方式；记录阶段把结果落到 Parquet，交给 Loader 或 Plot 分析；Graph 在编译后即可查看模型拓扑，不依赖记录文件。

## 按顺序理解一条仿真流水线

先完成[快速上手](quickstart.md)，得到两条可比较的响应曲线，再沿下面的顺序深入。每章只增加一种能力；编译工具链与飞行器模型留到需要时再引入。

| 顺序 | 读什么 | 读完能做什么 |
| --- | --- | --- |
| 1 | [声明式建模](concepts/modeling.md) | 区分状态、输入、参数与输出，把方程写成符号表达式 |
| 2 | [声明模型与组合连线](components/core/01-declare.md) | 为块命名、连接子系统、导出根输出，使用完整路径 |
| 3 | [运行与变量视图](components/core/04-run.md) | 构造初值和参数数组，传递每步的新状态 |
| 4 | [混合状态与输出时序](concepts/state-timing.md) | 引入离散状态，分清步初、步末与提交前的输出 |
| 5 | [混合系统实作](tutorials/hybrid-system.md) → [记录与回读](runtime/recording.md) | 用可复制脚本保存 Parquet，并按路径取回轨迹 |
| 6 | [编译与后端](concepts/compilation.md) | 准备一次模型，生成不同目标，控制缓存与精度 |
| 7 | [代码生成与产物](components/core/05-codegen.md) | 保存、恢复和交付模型，按需进入 native、C++ 与 PX4 工程 |

已经知道要完成什么任务，可以直接进入[示例](../examples/index.md)。查参数签名用 [API 参考](../api/index.md)，遇到术语用[术语表](glossary.md)。

## 按任务查找

- 保存和比较结果：[记录与回读](runtime/recording.md) → [Plot](components/plot.md)。
- 检查模型连线：[Graph](components/graph.md)。
- 复用标准块、循环和分析工具：[std](components/std.md)。
- 使用具体飞行器：下面的[模型](#模型)。
- 修改 FlyRuler 实现：[开发者手册](../dev/)。

## 生态一览

`fly-ruler` 是统一发行名；`fly_ruler_core` 提供建模内核，`fly_ruler_std` 提供标准块与运行设施，`fly_ruler_docs` 提供文档阅读服务。Graph/Plot 属于 std，三套网页随同一发行包分发。下表说明各组件与工具在系统里的位置，写进文档的部分可以直接点开。

| 组件 | 负责什么 |
| --- | --- |
| [core](components/core.md) | 声明式建模 DSL、Rust IR 与编译器、NumPy / CasADi / JAX 后端与代码生成 |
| [std](components/std.md) | 可复用的标准 Block、工程函数、配平、线性化、仿真循环与记录回读 |
| [graph](components/graph.md) | std runtime 的模型拓扑查看器，提供 Python 接口与 `fr-graph` CLI |
| [plot](components/plot.md) | Python 定义数据与面板、浏览器比较和编辑呈现的绘图工具 |
| [proto](components/proto.md) | 协议、数据内核与跨语言 SDK，独立子模块 |
| [fly_stick](components/fly_stick.md) | Linux 操纵杆 SDK，独立子模块 |
| [docs](components/docs.md) | 本手册、开发者手册与 API 参考，以及可执行的教学代码 |
| PX4 | MAVLink / HIL 通信 SDK，独立子模块 |
| viz | Godot 可视化应用，独立子模块 |

## 模型

模型包用 core 与 std 描述具体飞行器；quad、GTM 与 F16 提供仿真和工作点分析，eVTOL 目前是由调用方提供载荷的可推进骨架。它们共用同一套约定：状态用 NED 坐标与 FRD 机体轴，四元数按 scalar-first 顺序 `[w, x, y, z]`，对外一律使用 SI 单位。每个模型页写清它的适用范围、系数来源和可以复现的验证。

| 模型 | 负责什么 |
| --- | --- |
| [quad](components/quad.md) | 四旋翼六自由度模型 |
| [gtm](components/gtm.md) | NASA Generic Transport Model 模型与冻结参考轨迹回归 |
| [f16](components/f16.md) | pyf16 / HIFI 气动表移植，对外使用 SI 单位与 NED / FRD 坐标系 |
| [evtol](components/evtol.md) | 开发中：执行机构与刚体已接好，推进与气动力尚未接齐，机体力与力矩由调用方提供 |

## 相关页面

- [安装](installation.md)
- [快速上手](quickstart.md)
- [开发者手册](../dev/)
