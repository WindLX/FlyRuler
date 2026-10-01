# TrimSolver

`TrimSolver` 在指定操作点把连续状态、输入、输出与状态导数约束组成 CasADi NLP 问题。模型必须由 `CompilerSpec(backend=fr.backends.casadi)` 编译。

所有 key 必须是 `model.x`、`model.xdot`、`model.u`、`model.y` 或 `model.p` 中的完整路径；求解器不再接受短名称或变量 alias。先用 `model.x.keys` 等查看可用路径。

## `TrimSpec`

```python
from fly_ruler_std.runtime.trim import TrimSolver, TrimSpec

spec = TrimSpec(
    state_value={"Root.eom::pos_ned": [0.0, 0.0, -1000.0]},
    state_derivative={"Root.eom::vel_body": [0.0, 0.0, 0.0]},
    input_bounds={"Root::u": ([-1.0] * 4, [1.0] * 4)},
    output_value={"Root::altitude": [1000.0]},
    param_value={"Root.mass::weight_unc": [0.0]},
    initial_guess={"Root.eom::vel_body": [100.0, 0.0, 0.0]},
)

result = TrimSolver(casadi_model, spec).solve(verbose=True)
print(result.x_opt, result.u_opt, result.y_opt, result.x_dot_opt)
```

| 字段 | 说明 |
| --- | --- |
| `state_value` / `input_value` / `output_value` | 完整路径到等式目标；值为 `None` 时该项不施加等式约束 |
| `state_derivative` | 完整 `model.xdot` 路径到导数目标；稳态通常设为零 |
| `state_bounds` / `input_bounds` / `output_bounds` | 完整路径到 `(lower, upper)`；任一边界可为 `None` |
| `param_value` | 完整参数路径到求解期间固定的参数值；未给出的参数用 `model.p` 默认值 |
| `initial_guess` | 连续状态或输入的完整路径初值；未指定的 Euclidean 维度从零开始，未指定的 SO3 状态从 identity 开始 |
| `objective_weights` | 未固定控制量 `u` 与未约束导数 `x_dot` 的正则权重 |
| `solver_name` / `solver_opts` | CasADi NLP solver 名称与选项，默认 `ipopt` |

`TrimResult` 包含 `success`、扁平 `x_opt` / `u_opt` / `y_opt` / `x_dot_opt`、solver `stats` 以及对应的完整路径列表。

## 工作方式

1. 调用 CasADi `continuous_fn` 建立符号状态导数和输出。
2. 根据 `manifold_segments_plan` 自动施加 SO3 representation 约束。
3. 按完整路径切片施加用户等式与边界约束。
4. 最小化未约束控制量和导数的加权范数，并交给 CasADi solver。

## SO3 自动约束

用户不需要在 `TrimSpec` 中手工添加 quaternion 单位范数或 rotation matrix 正交约束。对于自由的 quaternion storage $q\in\mathbb{R}^4$，TrimSolver 自动加入

$$
q^\mathsf{T}q=1.
$$

对于 row-major rotation matrix storage $R=[c_0\;c_1\;c_2]\in\mathbb{R}^{3\times3}$，求解器使用六个独立约束

$$
c_0^\mathsf{T}c_0=1,\qquad c_1^\mathsf{T}c_1=1,\qquad c_0^\mathsf{T}c_1=0,\qquad c_2=c_0\times c_1.
$$

这六个约束同时保证 $R^\mathsf{T}R=I$ 和 $\det(R)=+1$，并避免使用九个正交方程再附加 determinant 所造成的冗余约束和 NLP rank deficiency。若 `state_value` 已完整固定某个 SO3 状态，求解器不会重复加入流形约束，而是在求解前验证该固定值确实属于 SO3。

未提供 SO3 初值时，quaternion 使用 scalar-first identity `[1,0,0,0]`，rotation matrix 使用 row-major identity。显式初值可以暂时偏离流形，NLP 会把它拉回约束面；但零 quaternion、非有限值或前两列退化的 rotation matrix 没有有效局部姿态信息，会在调用 IPOPT 前带完整状态路径报错。

自动约束只保证最终 storage 位于 SO3，不会把优化变量改成三维最小旋转坐标。SO3 state derivative 仍是三维切空间量，`TrimResult.x_opt` 仍返回四维 quaternion 或九维 row-major matrix storage。

在创建 NLP solver 前，TrimSolver 会在 `initial_guess` 处检查 objective、constraints、objective gradient 和 constraint Jacobian。非有限值会带完整状态、输入或约束路径立即报错，避免退化为 IPOPT 的通用失败。该检查不保证后续迭代路径始终远离奇异面，因此初值和边界仍应限制在模型有效域内。

相关页面：[LinearizationSolver](/guide/runtime/linearization-solver)、[Rotation](/guide/libs/rotation)、[Core 编译器](/dev/core/compiler)。
