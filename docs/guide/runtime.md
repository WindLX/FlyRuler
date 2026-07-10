# 运行时工具

`fly_ruler_std.runtime` 提供仿真循环、数据记录、实时曲线推送、配平求解和线性化等运行时工具。

| 工具 | 用途 | 要求 |
| --- | --- | --- |
| [Recorder](/guide/runtime/recorder) | 将仿真数据记录为 Parquet 文件 | 任意 Backend |
| [AsyncRecorder](/guide/runtime/recorder) | 在实时/异步仿真中非阻塞记录数据 | 任意 Backend |
| [LivePlotSink](/guide/runtime/recorder) | 将 Recorder 行数据实时推送给 Plot | `fly_ruler_plot` |
| [Simulation Loop](/guide/runtime/loop) | 组织同步或 asyncio realtime 多任务仿真 | 任意 Backend |
| [TrimSolver](/guide/runtime/trim-solver) | 在约束下求解系统平衡点（配平） | `fr.backends.casadi` |
| [LinearizationSolver](/guide/runtime/linearization-solver) | 在操作点处求 Jacobian 得到 (A, B, C, D) | `fr.backends.casadi` |

## 典型组合

- 离线快速仿真：`run_sync()` + `Recorder.save()` + `fly_ruler_plot` 读取 Parquet。
- 实时联调：`run_async_realtime()` + `AsyncRecorder` + `AsyncLivePlotSink`。
- PX4 / proto / fly_stick 集成：把外部 I/O 写成普通 `LoopTask`，由用户显式控制阶段、频率和阻塞关系。

## 相关页面

- [端到端工作流](/guide/workflow)
- [Plot 工具](/guide/plot)
- [编译器](/dev/core/compiler)
