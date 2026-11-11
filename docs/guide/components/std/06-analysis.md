# 配平与线性化

`fly_ruler_std.runtime.trim` 与 `runtime.linearize` 使用 CasADi 模型做配平与线性化。可执行示例为 `packages/fly_ruler/examples/std/solvers.py`。

配平求一个满足 `xdot = 0` 与给定输出条件的工作点，线性化在该工作点上给出 `A`、`B`、`C`、`D`。两者都用完整信号路径指定工作点、约束与参数覆盖，路径写错会直接抛 `KeyError`。

## 最小可运行

配平与线性化只能作用于 CasADi 模型：

<<< @/../packages/fly_ruler/examples/std/solvers.py#06-analysis-1

先描述工作点与约束：

<<< @/../packages/fly_ruler/examples/std/solvers.py#06-analysis-2

`TrimSpec` 的字段分三类：**目标**（`state_derivative`、`output_value`、`input_value`、`state_value`、`param_value`）、**边界**（`state_bounds`、`input_bounds`、`output_bounds`）、**求解设置**（`initial_guess`、`objective_weights`、`solver_name`、`solver_opts`、`model_config`）。把某一项设为 `None`（例如 `input_value={"Root::command": None}`）表示把它当自由量交给求解器。示例用 `ipopt`，并把它的打印级别压到 0。

求解与结果字段：

<<< @/../packages/fly_ruler/examples/std/solvers.py#06-analysis-3

`TrimResult` 里 `success` 是收敛标志，`x_opt`、`u_opt`、`y_opt`、`x_dot_opt` 是配平点的状态、输入、输出与状态导数，`stats` 是求解器统计，`x_keys`、`u_keys`、`y_keys` 给出这些向量的路径顺序——按索引取值前先看清顺序。

## 线性化

拿到工作点后把它交给 `LinearizationSpec`：

<<< @/../packages/fly_ruler/examples/std/solvers.py#06-analysis-4

`x_op`、`u_op` 给出工作点，`p_override` 覆盖参数，`x_keys`、`u_keys`、`y_keys` 选择参与线性化的量与顺序，`state_mapping` 把状态映射到输出（需要时框架会做状态变换，`use_state_transform` 说明是否用了）。`LinearizationResult` 里 `A`、`B`、`C`、`D` 是矩阵，`T` 是状态变换矩阵，`dt` 是离散化步长，`num_states`、`num_inputs`、`num_outputs` 给出维数，`x_op`、`u_op`、`y_op`、`x_dot_op` 回显工作点，`success` 是成功标志。

## 接回设计与分析

线性化结果直接可以喂给[线性系统工具](/guide/components/std/05-linear)：`lqr(A, B, Q, R)` 综合增益、`poles(A - B @ gain)` 检查闭环、`c2d(A, B, C, D, dt)` 离散化。`state_mapping` 带来的状态变换会体现在 `T` 上，做设计时用变换后的矩阵，回到原状态空间时再乘回去。

## 边界与常见坑

| 现象 | 先查什么 |
| --- | --- |
| 提示模型不是 CasADi 模型 | 配平与线性化只支持 `target=fr.targets.casadi` 编译出的模型 |
| 路径写错抛 `KeyError` | 路径要写全：块内量是 `Root.plant::state`，系统输入是 `Root::command` |
| 配平不收敛 | 检查自由度与约束数量是否匹配，初值是否落在合理区间，必要时放宽边界或加 `objective_weights` |
| `success=False` 但结果看着合理 | 以 `success` 为准；再看 `stats` 里的迭代与终止原因 |
| 求解器报错或不可用 | `solver_name="ipopt"` 需要本机可用；`solver_opts` 的键要该求解器认识 |
| 线性化矩阵维数不对 | `x_keys`、`u_keys`、`y_keys` 的顺序与个数决定矩阵行列，先对齐键再读数 |
| 状态映射后结果对不上 | 读 `use_state_transform` 与 `T`；映射会改变状态的物理含义 |
| SO(3) 状态约束报错 | 姿态状态会自动附加单位范数或正交约束，自由度比表面维数少 |

## 这一章用到的 API

- [配平](/api/std/runtime/trim/index)：`TrimSolver`、`TrimSpec`、`TrimResult`、`BoundValue`、`ConstraintValue`、`OptionalConstraintValue`
- [线性化](/api/std/runtime/linearize/index)：`LinearizationSolver`、`LinearizationSpec`、`LinearizationResult`
- [编译与后端](/guide/components/core/03-compile)：编译到 CasADi 的方式
- [线性系统工具](/guide/components/std/05-linear)：把结果接回设计与分析
