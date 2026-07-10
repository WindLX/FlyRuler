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
| `initial_guess` | 连续状态或输入的完整路径初值；其余维度从零开始 |
| `objective_weights` | 未固定控制量 `u` 与未约束导数 `x_dot` 的正则权重 |
| `solver_name` / `solver_opts` | CasADi NLP solver 名称与选项，默认 `ipopt` |

`TrimResult` 包含 `success`、扁平 `x_opt` / `u_opt` / `y_opt` / `x_dot_opt`、solver `stats` 以及对应的完整路径列表。

## 工作方式

1. 调用 CasADi `continuous_fn` 建立符号状态导数和输出。
2. 按完整路径切片施加等式与边界约束。
3. 最小化未约束控制量和导数的加权范数，并交给 CasADi solver。

相关页面：[LinearizationSolver](/guide/runtime/linearization-solver)、[Core 编译器](/dev/core/compiler)。
