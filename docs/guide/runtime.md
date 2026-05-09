# 运行时工具

`fly_ruler_std.runtime` 提供仿真数据记录、配平求解和线性化三个核心运行时工具。

| 工具                                                       | 用途                                    | 要求          |
| ---------------------------------------------------------- | --------------------------------------- | ------------- |
| [Recorder](/guide/runtime/recorder)                        | 将仿真数据记录为 Parquet 文件           | 任意 Backend  |
| [TrimSolver](/guide/runtime/trim-solver)                   | 在约束下求解系统平衡点（配平）          | CasADiBackend |
| [LinearizationSolver](/guide/runtime/linearization-solver) | 在操作点处求 Jacobian 得到 (A, B, C, D) | CasADiBackend |

## 相关页面

- [端到端工作流](/guide/workflow)
- [Plot 工具](/guide/plot)
- [编译器](/dev/core/compiler)
