# Memory

## Purpose

保存上一个离散步的输入值，并在当前步输出。

## Description

`Memory` 是最简单的离散记忆单元，可视为固定一拍延迟。其离散状态 `mem` 在 `compute_next_step()` 中更新为当前输入，在 `compute_outputs()` 中输出上一拍值。

## Ports

| 名称 | 类型 | 维度 | 说明 |
| --- | --- | --- | --- |
| `in` | Input | `shape` | 输入信号 |
| `out` | Output | `shape` | 上一拍输入 |

## States

| 名称 | 类型 | 维度 | 说明 |
| --- | --- | --- | --- |
| `mem` | Discrete | `shape` | 记忆值 |

## Parameters

| 名称 | 维度 | 说明 |
| --- | --- | --- |
| `initial_value` | `shape` | 初始记忆值 |

## Configuration

| 字段 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `shape` | `tuple[int] \| tuple[int, int]` | `(1,)` | 信号形状 |

## Mathematical Model / Governing Equations

```text
out[k] = mem[k]
mem[k+1] = in[k]
```

## Units and Frames

无额外约定。

## Behavior Notes

- 非直接馈通。
- 与 `Delay(steps=1)` 的使用场景相近，但状态结构更简单。

## Typical Use

- 单拍反馈
- 上一时刻控制量或测量值缓存

## Example

```python
mem = system.add_block(Memory, name="u_prev", config=Memory.Config(shape=(1,)))
```

## See Also

- [Delay](/std/blocks/delay)
- [Discrete Systems](/std/blocks/discrete-systems)
