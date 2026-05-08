# fly_ruler_std

`fly_ruler_std` 是 FlyRuler 的标准建模库。它建立在 `fly_ruler_core` 的编译与执行机制之上，提供面向飞行器动力学建模的标准 Block、工程函数库、积分器与 Recorder 工作流；`fly_ruler_plot` 则消费其 Recorder 生成的数据目录，用于结果检查与批量对比。

## Description

标准库当前聚焦于三类能力：

| 能力 | 说明 |
| --- | --- |
| Block Libraries | 提供执行器、连接、连续系统、离散系统、刚体动力学、重力与风场模型 |
| Function Libraries | 提供大气、坐标变换、姿态旋转与单位换算函数 |
| Runtime Workflow | 提供积分器、Recorder 和面向 Plot 工具的结果输出约定 |

标准库不承担图形化建模编辑器职责。FlyRuler 当前的建模方式是 Python API 组网，编译后由 `fly_ruler_core` 生成执行模型。

## Standard Modeling Workflow

1. 在 `System` 中实例化标准 Block。
2. 连接端口并暴露系统级输入/输出。
3. 通过 `Compiler` 与积分器编译模型。
4. 以参数、初值和输入驱动仿真。
5. 通过 `Recorder` 输出 Parquet，交由 `fly_ruler_plot` 检查结果。

## Block Libraries

| 分类 | 用途 | 页面 |
| --- | --- | --- |
| Actuators | 执行器动态、限幅与速率限制 | [Actuators](/std/blocks/actuators) |
| Connections | 信号拼接、拆分与选通 | [Connections](/std/blocks/connections) |
| Continuous Systems | 连续时间状态空间模型 | [Continuous Systems](/std/blocks/continuous-systems) |
| Discrete Systems | 单步记忆和多步延迟 | [Discrete Systems](/std/blocks/discrete-systems) |
| Physics | 重力与六自由度刚体动力学 | [Physics](/std/blocks/physics) |
| Wind | 稳定风、风切变与 Dryden 湍流 | [Wind](/std/blocks/wind) |

## Function Libraries

| 库 | 用途 | 页面 |
| --- | --- | --- |
| `atmosphere` | 标准大气性质计算 | [atmosphere](/std/libs/atmosphere) |
| `coordinates` | 坐标系转换与导航位置换算 | [coordinates](/std/libs/coordinates) |
| `linear` | 线性系统辅助库预留位置 | [linear](/std/libs/linear) |
| `rotation` | 四元数、Euler、DCM 互转与旋转原语 | [rotation](/std/libs/rotation) |
| `units` | 航空航天常用单位换算 | [units](/std/libs/units) |

完整函数库入口见 [Libraries Overview](/std/libs/overview)。

## Modeling Conventions

标准库中的大多数动力学对象共享一套建模约定：

- 导航坐标默认使用 `NED`。
- 机体系默认使用 `BODY`，轴向为前、右、下。
- 姿态状态默认使用标量在前的四元数 `[q0, q1, q2, q3]`。
- 角度单位默认是 `rad`，但个别工程输入如 `wind_direction` 使用 `deg`，以对象文档为准。
- Recorder 输出列会为变量添加前缀 `x:`、`xd:`、`y:`、`u:`、`p:`、`monitor:`，向量和矩阵按索引展开。

详细说明见 [Modeling Conventions](/std/conventions)。

## Typical Use

下表给出典型组合关系：

| 任务 | 推荐对象组合 |
| --- | --- |
| 控制律原型验证 | `StateSpace` + `SimpleActuator` + `Recorder` |
| 六自由度飞行动力学 | `RigidBody6DOF` + `ConstantGravity` 或 `WGS84Gravity` |
| 风场与气动扰动注入 | `SteadyWind` + `WindShear` + `DrydenTurbulence` |
| 批量结果可视化 | `Recorder.record_batch()` + `fly_ruler_plot` |

## See Also

- [fly_ruler_core](/core)
- [fly_ruler_plot](/plot)
- [Development Guide](/development)
