# 示例中心：按任务选择起点

这里的每一个案例都对应仓库中真实可执行的脚本。你可以按“想观察的飞行器行为”或“想掌握的仿真工作流”直接切入。

## 飞行器模型 {#具体飞行器}

三个典型飞行器案例各自使用独立子模块的 uv 环境，按需选择即可：

| 你想解决什么问题 | 案例 | 预期产物 |
| --- | --- | --- |
| 观察多旋翼下落、触地与反弹过程 | [四旋翼：自由落体与触地](/examples/aircraft/quad) | 5 s 位置与垂向速度观测 |
| 求解稳态平飞工作点并提取线性矩阵 | [GTM：配平与线性化](/examples/aircraft/gtm) | 配平残差、迎角、油门与 `(A, B, C, D)` |
| 将仿真轨迹落盘为 Parquet 并按路径回读 | [F-16：标称轨迹回读](/examples/aircraft/f16) | 100 步记录文件与末态位置验证 |

::: tip 关于 eVTOL 模型

`fr_evtol` 当前提供系统骨架与参数结构（需由调用方接入机体合力与合力矩），用法见[eVTOL 骨架手册](/guide/components/evtol)。

:::

## 仿真与数据分析工作流

- **[比较不同增益的轨迹](/examples/gain-sweep)**：复用同一个编译模型运行三组参数扫描，并用 NumPy 核对 CSV 曲线比例关系。
- **[混合系统的十步响应](/examples/hybrid-system)**：20 行代码搭建连续+离散混合模型，完成 NumPy / CasADi / JAX 三后端对拍与 Parquet 往返校验。
- **[同步、批量与异步记录](/examples/record-trajectories)**：对比 `Recorder`、`record_batch` 与 `AsyncRecorder` 的写法及队列策略。
- **[从记录画两条曲线](/examples/plot-record)**：从 `Loader` 读回多批次数据交给 `Plot`，并复现 `Presentation` 样式配置。

## 更多专题教学脚本

如果需要查找特定主题（如表达式插值表、坐标变换、线性控制、`fr.math.call` 自定义算子、C++/PX4 导出）的独立脚本，前往[按任务查找脚本](/examples/scripts)。
