# 用户手册

FlyRuler 用户手册面向使用本工具链进行飞行器动力学建模与仿真的工程师。这里不讨论内核实现细节——那些内容在[开发者手册](/dev/)。

## 你能在这里找到什么

| 章节                               | 适合谁               | 内容                                                       |
| ---------------------------------- | -------------------- | ---------------------------------------------------------- |
| [快速开始](/guide/quickstart)      | 第一次接触           | 从安装到跑通第一个仿真的最短路径                           |
| [环境搭建](/guide/installation)    | 需要部署环境         | Python / Rust / Node 工具链安装与配置                      |
| [端到端工作流](/guide/workflow)    | 想了解完整流程       | 从定义系统、编译模型到记录数据和可视化的完整示例           |
| [系统搭建](/guide/system-building) | 需要自己组网         | System API、Block 连接、端口暴露的用法和模式               |
| [Block 参考](/guide/blocks/)       | 需要查 Block         | 全部 18 个标准 Block 的端口、参数、数学方程和使用说明      |
| [函数库](/guide/libs/)             | 需要算坐标/大气/姿态 | 坐标变换、标准大气、四元数、单位换算等工具函数             |
| [运行时工具](/guide/runtime)       | 需要记录/配平/线性化 | Recorder 输出、TrimSolver 配平、LinearizationSolver 线性化 |
| [模型库](/guide/models/)           | 需要现成模型         | `fr_quad`、`fr_gtm` 等可运行模型和示例                      |
| [RL 环境](/guide/env)              | 需要强化学习训练     | NumpyEnv / JaxEnv / CasADiEnv、向量化环境                  |
| [建模约定](/guide/conventions)     | 需要知道规范         | 坐标系、单位、端口命名、Recorder 列格式等统一约定          |
| [Plot 工具](/guide/plot)           | 需要可视化           | 如何启动 fly_ruler_plot 并交互式分析仿真结果               |
| [Graph 工具](/guide/graph)         | 需要检查拓扑         | 如何浏览 System JSON、子系统和表达式节点                   |
| [Stick 工具](/guide/stick)         | 需要真实输入设备     | 如何读取摇杆、油门杆、脚舵和手柄输入                       |

## 典型工作流

```text
安装环境 → 搭建 System → 添加 Block → 连接端口
    → 编译模型 → 设置参数/初值 → 推进仿真
    → Recorder 输出 Parquet → fly_ruler_plot 可视化
```

如果你已经知道要用哪些 Block，直接从 [Block 总览](/guide/blocks/) 开始查表。如果想从一个完整示例入手，看 [端到端工作流](/guide/workflow)。
