# 线性系统工具

`fly_ruler_std.libs.linear_system` 接收数组、返回数组，用于线性化之后的能控能观判断、控制器综合和连续离散转换，不构建 Signal 表达式。可执行示例为 `packages/fly_ruler/examples/std/linear_system.py`。

控制器设计与可逆变换的完整函数示例见 `packages/fly_ruler/examples/std/linear_design.py`；配平与线性化工作流见 `packages/fly_ruler/examples/std/solvers.py`。

## 最小可运行

<<< @/../packages/fly_ruler/examples/std/linear_system.py#05-linear-1

这一段把完整链路串起来：先判可控，再用 LQR 综合增益，检查闭环极点是否都在左半平面，最后做零阶保持离散化得到 `Ad`、`Bd`。

## 四个分区

| 分区 | 常用入口 | 用途 |
| --- | --- | --- |
| `analysis` | `controllability_matrix`、`observability_matrix`、`is_controllable`、`is_observable`、`is_stabilizable`、`is_detectable`、`poles`、`is_stable`、`stability_margins`、`dc_gain`、`zeros`、`gramian_controllability`、`gramian_observability` | 判断结构性质与稳定性，取极点、直流增益与能控能观 Gramian |
| `design` | `lqr`、`solve_continuous_are`、`solve_continuous_lyapunov`、`solve_discrete_lyapunov`、`acker`、`place`、`c2d`、`d2c` | 综合增益、解 Riccati / Lyapunov 方程、极点配置与连续离散转换 |
| `canonical` | `controllable_canonical_form`、`observable_canonical_form`、`tf2ss`、`ss2tf` | 规范型与传递函数、状态空间互转 |
| `transform` | `similarity_transform`、`balreal` | 相似变换与平衡实现 |

`lqr(A, B, Q, R)` 返回三元组，示例只取了第一个（增益），另外两个分别是 Riccati 方程解与闭环极点；`c2d(A, B, C, D, dt)` 与 `d2c(...)` 是 `(A, B, C, D)` 的四元组接口，`acker` / `place` 做极点配置，`balreal` 之后数值条件通常更好。

## 典型用法

线性化给出 `A`、`B`、`C`、`D` 之后，一般按这个顺序走：

1. 用 `controllability_matrix` / `observability_matrix` 检查结构，`poles` / `is_stable` 看开环性质
2. 用 `lqr` 或 `place` 综合反馈增益，再回代检查闭环极点
3. 要落地到离散控制器时用 `c2d(..., dt)`，从离散模型恢复连续模型用 `d2c`
4. 需要更小条件数或传递函数形式时用 `balreal`、`ss2tf` 与 `tf2ss`

线性化结果的来源见[配平与线性化](/guide/components/std/06-analysis)。

## 边界与常见坑

| 现象 | 先查什么 |
| --- | --- |
| `is_controllable` 判为不可控 | 先看 `controllability_matrix` 的秩与矩阵形状，往往是 `B` 的维度写错 |
| `lqr` 报求解失败 | `Q` 必须半正定、`R` 必须正定，且 `(A, B)` 可稳 |
| 闭环仍然发散 | 检查 `Q`、`R` 的量纲与相对大小；对多输入系统先看 `R` 的量级 |
| 离散化结果和预期不符 | 确认 `c2d` 用的是 `(A, B, C, D, dt)` 四元组接口与零阶保持 |
| 极点配置报错 | `acker` 只适合单输入，多输入用 `place`；期望极点不能含共轭不匹配项 |
| 数值结果不稳定 | 状态量纲差异大时先 `balreal`，或先把系统按物理量纲归一化 |

## 这一章用到的 API

- [线性系统：分析](/api/std/libs/linear_system/index)：`analysis` 分区
- [线性系统：设计](/api/std/libs/linear_system/index)：`design` 分区
- [线性系统：规范型](/api/std/libs/linear_system/index)：`canonical` 分区
- [线性系统：变换](/api/std/libs/linear_system/index)：`transform` 分区
- [配平与线性化](/guide/components/std/06-analysis)：得到 `A`、`B`、`C`、`D` 的入口
