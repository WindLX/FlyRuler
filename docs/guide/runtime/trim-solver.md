# TrimSolver

在给定操作点约束下求解系统平衡点（配平）。

**要求：必须使用 `CasADiBackend` 编译的模型。**

## `TrimSpec` 约束定义

```python
from fly_ruler_std.runtime.trim import TrimSolver, TrimSpec

spec = TrimSpec(
    # 固定状态值
    state_value={"rigid_body_6dof.pos_ned[2]": -1000.0},

    # 状态导数 = 0（稳态条件）
    state_derivative={k: 0.0 for k in model.x.keys},

    # 固定输入
    input_value={"control_input": 0.5},

    # 输入范围约束
    input_bounds={"control_input": (-10.0, 10.0)},

    # 输出约束
    output_value={"position": 0.0},
    output_bounds={"velocity": (-100.0, 100.0)},

    # 优化目标权重
    objective_weights={"u": 1e-2, "x_dot": 1e-2},

    # 初始猜测
    initial_guess={"ss.x": [0.1, 0.0]},

    # 求解器选项
    solver_name="ipopt",
)
```

## 求解

```python
solver = TrimSolver(model, spec)
result = solver.solve(verbose=True)

print(f"x_opt: {result.x_opt}")
print(f"u_opt: {result.u_opt}")
print(f"success: {result.success}")
```

## `TrimSpec` 字段

| 字段                | 类型                                    | 说明                              |
| ------------------- | --------------------------------------- | --------------------------------- |
| `state_value`       | `dict[str, float\|None]`                | 状态固定值（None = 自由）         |
| `state_bounds`      | `dict[str, (float\|None, float\|None)]` | 状态范围                          |
| `state_derivative`  | `dict[str, float]`                      | 状态导数值（0 = 稳态）            |
| `input_value`       | `dict[str, float\|None]`                | 输入固定值                        |
| `input_bounds`      | `dict[str, (float\|None, float\|None)]` | 输入范围                          |
| `output_value`      | `dict[str, float\|None]`                | 输出固定值                        |
| `output_bounds`     | `dict[str, (float\|None, float\|None)]` | 输出范围                          |
| `initial_guess`     | `dict[str, float\|list[float]]`         | 初始猜测值                        |
| `objective_weights` | `dict`                                  | 目标权重 `{"u": w1, "x_dot": w2}` |
| `solver_name`       | `str`                                   | CasADi NLP 求解器（默认 `ipopt`，支持其他 CasADi 求解器） |
| `solver_opts`       | `dict`                                  | 求解器选项，合并到 CasADi solver option dict 中 |
| `p_override`        | `dict[str, float\|ndarray]`             | 覆盖编译后的参数值，对求解器中使用的参数值进行重写 |

## `TrimResult`

| 字段      | 说明                 |
| --------- | -------------------- |
| `x_opt`   | 最优状态向量（扁平） |
| `u_opt`   | 最优输入向量（扁平） |
| `success` | 求解是否收敛         |
| `stats`   | 求解器统计信息       |

## 工作原理

1. 使用 CasADi 符号计算构建 NLP 问题
2. 将所有约束转换为等式/边界条件
3. 目标函数 = 对未约束的 u 和 x_dot 施加小权重抑制
4. 调用 IPOPT 等求解器求最优解

## 相关页面

- [LinearizationSolver](/guide/runtime/linearization-solver)
- [编译器](/dev/core/compiler)
