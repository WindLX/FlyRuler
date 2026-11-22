# 分析线性系统

`fly_ruler_std.libs.linear_system` 提供与经典/现代控制理论对齐的数值分析与综合工具，直接接收和返回 NumPy 数组，用于在线性化之后完成结构性质判断、控制器设计与连续/离散转换。

对应示例：`packages/fly_ruler/examples/std/linear_system.py`（基础流程）、`linear_design.py`（控制器设计与可逆变换）。

## 最小可运行示例

<<< @/../packages/fly_ruler/examples/std/linear_system.py#05-linear-1

这段示例串起了典型的工作流：检查能控性 → `lqr` 综合状态反馈增益 → 验证闭环极点位于左半平面 → `c2d` 零阶保持离散化得到 `Ad`、`Bd`。

## 四个功能分区

| 分区 | 常用入口 | 典型用途 |
| --- | --- | --- |
| `analysis` | `controllability_matrix`、`observability_matrix`、`is_controllable`、`is_observable`、`is_stabilizable`、`is_detectable`、`poles`、`is_stable`、`stability_margins`、`dc_gain`、`zeros`、`gramian_controllability`、`gramian_observability` | 判定能控/能观性与稳定性，计算极点、零点、稳定裕度与 Gramian |
| `design` | `lqr`、`solve_continuous_are`、`solve_continuous_lyapunov`、`solve_discrete_lyapunov`、`acker`、`place`、`c2d`、`d2c` | LQR 最优控制、极点配置、解 Riccati/Lyapunov 方程与连续/离散转换 |
| `canonical` | `controllable_canonical_form`、`observable_canonical_form`、`tf2ss`、`ss2tf` | 能控/能观规范型、传递函数与状态空间互转 |
| `transform` | `similarity_transform`、`balreal` | 相似变换与平衡实现降阶 |

::: tip 常用返回值约定

- `lqr(A, B, Q, R)` 返回三元组 `(K, S, E)`，依次为反馈增益矩阵、Riccati 方程解与闭环极点。
- `c2d(A, B, C, D, dt)` 与 `d2c(...)` 均接收四元组 `(A, B, C, D)`。
- 当系统状态量纲差异较大导致矩阵条件数差时，可先用 `balreal` 做平衡实现再综合控制器。

:::

## 常见报错排查

| 现象 | 排查方向 |
| --- | --- |
| `is_controllable` 返回 `False` | 检查 `B` 矩阵维度与 `controllability_matrix` 的秩 |
| `lqr` 求解失败 | 确认 `Q` 半正定、`R` 正定，且 `(A, B)` 满足可稳性 |
| 极点配置报错 | `acker` 仅支持单输入系统，多输入请改用 `place`；期望极点须共轭成对 |
| 离散化结果与仿真对不上 | 确认 `c2d` 传入了完整 `(A, B, C, D, dt)` 且 `dt` 与仿真步长一致 |

## 下一步

- [求配平点与线性化](/guide/analysis/trim-linearize)：从非线性 FlyRuler 模型获取 `A, B, C, D`
- [线性系统 API](/api/std/libs/linear_system/)：查阅四个分区的完整函数签名
- [复用标准块](/guide/modeling/standard-blocks)：将离散化后的 `Ad, Bd` 填入离散 `StateSpace` 块
