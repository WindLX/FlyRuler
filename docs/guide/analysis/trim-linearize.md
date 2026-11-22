# 求配平点与线性化

`fly_ruler_std.runtime.trim` 与 `fly_ruler_std.runtime.linearize` 基于 **CasADi** 编译出的模型完成稳态配平（求解满足 $\dot{x}=0$ 及指定约束的工作点）与工作点线性化（生成状态空间矩阵 $A, B, C, D$）。

对应示例：`packages/fly_ruler/examples/std/solvers.py`。

## 配平：求解稳态工作点

配平与线性化均需要传入 `target=targets.casadi` 编译出的模型：

<<< @/../packages/fly_ruler/examples/std/solvers.py#06-analysis-1

通过 `TrimSpec` 描述目标导数、期望输出、固定或自由量以及上下界约束（设为 `None` 表示由求解器自由优化，如 `input_value={"Root::command": None}`）：

<<< @/../packages/fly_ruler/examples/std/solvers.py#06-analysis-2

求解并读取结果：

<<< @/../packages/fly_ruler/examples/std/solvers.py#06-analysis-3

`TrimResult.success` 指示求解是否收敛；`x_opt`、`u_opt`、`y_opt`、`x_dot_opt` 的分量顺序由 `x_keys`、`u_keys`、`y_keys` 给出。

## 线性化：提取状态空间矩阵

将配平得到的工作点交给 `LinearizationSpec`，即可计算该工作点处的 $A, B, C, D$ 矩阵：

<<< @/../packages/fly_ruler/examples/std/solvers.py#06-analysis-4

- `x_keys`、`u_keys`、`y_keys` 决定矩阵 `A, B, C, D` 的行列排列顺序。
- 若传入 `state_mapping` 将状态映射到输出，框架会处理相应的状态变换，并通过 `use_state_transform` 与变换矩阵 `T` 返回结果。

得到 `A, B, C, D` 后，即可无缝衔接[分析线性系统](/guide/analysis/linear-systems)进行 `lqr` 增益综合、`poles` 极点分析或 `c2d` 离散化。

## 常见报错排查

| 现象 | 排查方向 |
| --- | --- |
| 提示模型不是 CasADi 模型 | 配平与线性化要求使用 `target=targets.casadi` 编译的模型 |
| 路径报错 `KeyError` | `TrimSpec` 与 `LinearizationSpec` 需使用完整路径（如 `Root.plant::state`、`Root::command`） |
| 配平不收敛或 `success=False` | 核对自由度与约束个数是否匹配，调整初值 `initial_guess`、放宽边界或查看 `stats` 终止原因 |
| 线性化矩阵维度与预期不符 | 对照 `x_keys`、`u_keys`、`y_keys` 的顺序与数量 |
| SO(3) 姿态状态约束报错 | 旋转矩阵/四元数自带正交或单位范数约束，实际自由度少于存储维数 |

## 下一步

- [配平 API](/api/std/runtime/trim/) 与 [线性化 API](/api/std/runtime/linearize/)
- [GTM 配平与线性化案例](/examples/aircraft/gtm)：查看真实运输机模型的配平与线性化实战
- [分析线性系统](/guide/analysis/linear-systems)：基于线性化矩阵设计控制器
