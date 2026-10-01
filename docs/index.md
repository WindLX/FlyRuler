# 理解、使用与维护 FlyRuler

FlyRuler 把飞行器建模、数值仿真、控制分析和可视化组织成可检查的数据流：用 Python 声明模型，编译成可执行函数与拓扑产物，推进状态，记录结果，再用图和曲线检查行为。读者掌握 Python 和基础动力学，就可以从一个可运行的小系统开始。

## 从哪里开始

| 你想做什么 | 先读哪里 |
| --- | --- |
| 安装并完成一个真实任务 | [安装](start/installation.md) → [混合系统、记录与回读](start/first-task.md) |
| 理解模型如何执行 | [声明、编译与执行](concepts/modeling.md) |
| 解释状态与输出的一步错位 | [状态与输出时序](concepts/state-timing.md) |
| 查参数和数组 shape | [运行接口参考](reference/hybrid-runtime.md) |
| 修改实现或接手任务 | [源码导航](maintain/workspace.md) → [Itemark](maintain/itemark.md) |

## 能力地图

`fly-ruler` 是四件套的统一发行名：core 负责声明、编译与后端，std 提供标准物理块和工程运行工具，Graph 读取编译产物检查拓扑，Plot 查询落盘 Parquet。四者共享版本；导入名继续是 `fly_ruler_core`、`fly_ruler_std`。

| 逻辑组件  | 职责与当前边界                                                |
| --------- | ------------------------------------------------------------- |
| core      | Signal-first DSL、Rust IR/编译器、NumPy/CasADi/JAX 与代码生成 |
| std       | 标准 Block、工程函数、配平、线性化、仿真与记录回读            |
| graph     | 只读编译 artifact 的模型拓扑浏览器                            |
| plot      | 只读落盘 Parquet 的结果查询与曲线工作区                       |
| RL        | 模型无关的强化学习环境与 JAX 算法                             |
| Quad      | 四旋翼六自由度模型                                            |
| GTM       | NASA Generic Transport Model；冻结参考轨迹回归                |
| F16       | pyf16/HIFI 气动表移植；对外采用 SI、NED/FRD                   |
| eVTOL     | 开发中的骨架，推进与气动力尚未接齐，当前不提供完整仿真能力    |
| proto     | 协议、数据内核及跨语言 SDK；独立子模块                        |
| PX4       | MAVLink/HIL 通信 SDK；独立子模块                              |
| fly_stick | Linux 操纵杆 SDK；独立子模块                                  |
| viz       | Godot 可视化应用；独立子模块                                  |
| docs      | 唯一正式文档原稿、导航与可执行教学代码                        |

## 本次样板的边界

目前供审阅的是 core/std 样板及其阅读、参考、维护入口。其他组件的全面说明、公开 API 全量参考和最终隔离 wheel 验收将在用户明确同意后继续。上表是能力地图，不代表十四项文档已经全部完成。

正式原稿只有主仓 `docs/` 一套。旧记录和附件保存在 `archive/legacy-docs/`，退出站点导航、搜索、构建和示例执行。快速变化的进展由 Itemark work 管理。
