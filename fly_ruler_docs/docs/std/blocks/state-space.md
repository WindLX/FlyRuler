# StateSpace

## Purpose

实现标准线性连续时间状态空间模型，是控制律原型、线性化模型验证和低阶动力学近似的基础 Block。

## Description

`StateSpace` 使用连续状态 `x`、输入 `u` 和输出 `y`，并通过参数矩阵 `A`、`B`、`C`、`D` 计算状态导数与系统输出。它是 `fly_ruler_std` 中最基础的连续动态对象。

## Ports

| 名称 | 类型 | 维度 | 说明 |
| --- | --- | --- | --- |
| `u` | Input | `(udim,)` | 控制输入 |
| `y` | Output | `(ydim,)` | 系统输出 |

## States

| 名称 | 类型 | 维度 | 说明 |
| --- | --- | --- | --- |
| `x` | Continuous | `(xdim,)` | 状态向量 |

## Parameters

| 名称 | 维度 | 说明 |
| --- | --- | --- |
| `A` | `(xdim, xdim)` | 状态矩阵 |
| `B` | `(xdim, udim)` | 输入矩阵 |
| `C` | `(ydim, xdim)` | 输出矩阵 |
| `D` | `(ydim, udim)` | 直接传递矩阵 |

## Configuration

| 字段 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `xdim` | `int` | `1` | 状态维度 |
| `udim` | `int` | `1` | 输入维度 |
| `ydim` | `int` | `1` | 输出维度 |

## Mathematical Model / Governing Equations

源码实现对应标准连续线性系统：

```text
x_dot = A x + B u
y = C x + D u
```

矩阵维度要求：

```text
A ∈ R^(xdim×xdim)
B ∈ R^(xdim×udim)
C ∈ R^(ydim×xdim)
D ∈ R^(ydim×udim)
```

## Units and Frames

- `StateSpace` 对物理单位与坐标系保持中立。
- 是否将某个维度解释为姿态、速度、角速率或控制量，完全由外部模型定义。

## Behavior Notes

- 该 Block 默认行为等价于线性时不变系统，但若外部在每一步更新 `A/B/C/D`，也可形成参数时变系统。
- 输出包含 `D @ u`，因此在数学上存在直接传递项。
- 页面中的行为仅对应当前源码，不包含观测器、噪声、约束或离散化逻辑。

## Typical Use

- 用线性化模型复现实验或控制律设计对象
- 作为飞行动力学某一模态的低阶近似
- 生成适合 `Recorder` 与 `fly_ruler_plot` 检查的状态/输出轨迹

## Example

```python
ss = system.add_block(
    StateSpace,
    name="plant",
    config=StateSpace.Config(xdim=2, udim=1, ydim=1),
)
```

## See Also

- [Continuous Systems](/std/blocks/continuous-systems)
- [SimpleActuator](/std/blocks/simple-actuator)
- [linear](/std/libs/linear)
