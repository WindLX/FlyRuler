# 深度指南 {#用户手册}

欢迎来到 FlyRuler 深度指南。FlyRuler 采用**声明与运行分离**的架构：你先用 Python 描述飞行器或控制系统的信号与方程，再将其编译为特定数值后端上的可执行函数，最后推进仿真并记录分析。

::: tip 刚接触 FlyRuler？

如果你还没有跑通第一个示例，建议先花 3 分钟完成[快速上手](/start/)，亲手跑出两条响应曲线后再回到这里建立完整心智模型。

:::

## 一次仿真的四个阶段

无论模型是一阶阻尼器还是完整的六自由度飞行器，工作流都遵循同一条主线：

```mermaid
flowchart TD
  declare["声明模型"] --> compile["编译与绑定"]
  compile --> step["推进与观测"]
  step --> inspect["记录与分析"]
  compile -.-> topology["查看拓扑"]
```

1. **声明模型**：用 `@fr.block` 描述状态、输入、参数和方程，用 `@fr.system` 连接各个块。
2. **编译与绑定**：`compiler.prepare` 固定步长和积分器，`compiler.compile` 为选定后端生成目标，`runtime.bind` 返回可执行实例。要检查连线，可以用 Graph 查看拓扑，无需推进仿真。
3. **推进与观测**：把当前状态、输入和参数传给 `discrete_fn`，用返回的新状态开始下一步；需要按指定时长推进连续状态时用 `flow_fn`。
4. **记录与分析**：用 Recorder 将轨迹保存为 Parquet，再用 Loader 回读数据，或用 Plot 比较曲线。

## 推荐阅读路线

指南按“从核心主线到工程进阶”的顺序编排。初次阅读只需按**基础主线**依次推进，其余章节可在遇到对应需求时查阅。

### 基础主线：建立完整工作流

| 章节 | 解决什么问题 |
| --- | --- |
| 1. [从方程到信号](concepts/modeling.md) | 理解声明期与运行期的边界，区分状态、输入、参数与输出 |
| 2. [组装和连接模型](/guide/modeling/compose) | 实例化块、连接子系统端口、导出根输出，掌握完整路径规则 |
| 3. [设置初值与输入](/guide/runtime/run) | 使用变量视图构造向量，调用 `discrete_fn` 推进模型 |
| 4. [混合状态的采样时刻](concepts/state-timing.md) | 掌握连续状态与离散状态在单步内的更新与输出时序 |
| 5. [记录与回读](runtime/recording.md) | 用 Recorder 保存 Parquet 数据，按完整路径回读轨迹 |

### 进阶专题：按需深入

- **建模能力扩展**：[复用标准块](/guide/modeling/standard-blocks) · [表达式与查表](/guide/modeling/expressions) · [信号数学与形状](/guide/modeling/signal-math) · [接入自定义算子](/guide/modeling/operators) · [工程最佳实践](/guide/best-practices)
- **实时与环境编排**：[编排仿真循环](/guide/runtime/loops) · [封装环境接口](/guide/runtime/environments) · [查看模型连线](/guide/observe/graph) · [绘制与比较曲线](/guide/observe/plot)
- **飞行力学与控制分析**：[坐标、载荷与大气](/guide/analysis/physics) · [分析线性系统](/guide/analysis/linear-systems) · [求配平点与线性化](/guide/analysis/trim-linearize)
- **多后端与工程交付**：[选择数值后端](concepts/compilation.md) · [设置编译选项](/guide/delivery/compile-options) · [保存与导出产物](/guide/delivery/artifacts) · [控制编译开销](/guide/delivery/compile-budget) · [扩展后端](/guide/delivery/extend) · [生成 ROS 2 模型工程](/guide/components/ros2)

## 实战案例与生态手册

- **按结果选案例**：想直接运行四旋翼触地、GTM 配平或 F-16 轨迹回读，前往[示例中心](/examples/)。
- **模型与外部系统**：四旋翼、GTM、F-16、eVTOL 以及[遥测与回放](components/proto.md)、[操纵杆](components/fly_stick.md)、[ROS 2 模型工程](components/ros2.md)均收录在[模型与集成](/guide/handbooks)。
- **速查与排障**：查函数签名去 [API 参考](/api/)，查概念定义去[术语表](/reference/)，遇到报错先看[声明与编译排障](/guide/diagnostics/modeling)与[运行与数值排障](/guide/diagnostics/runtime)。
- **参与内核开发**：阅读源码布局、分层边界与测试入口，进入[开发者手册](/dev/)。
