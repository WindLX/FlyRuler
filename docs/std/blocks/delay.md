# Delay

## Purpose

实现离散时间多步延迟 `z^-N`。

## Description

`Delay` 使用离散状态 `buffer` 作为移位寄存器。每个仿真步将当前输入压入队首，最老样本从队尾输出。该对象适合表示采样系统中的固定步延迟。

## Ports

| 名称 | 类型 | 维度 | 说明 |
| --- | --- | --- | --- |
| `u` | Input | `shape` | 输入信号 |
| `y` | Output | `shape` | 延迟后的输出 |

## States

| 名称 | 类型 | 维度 | 说明 |
| --- | --- | --- | --- |
| `buffer` | Discrete | `(steps, prod(shape))` | 移位寄存器缓存 |

## Parameters

| 名称 | 维度 | 说明 |
| --- | --- | --- |
| `initial_value` | `shape` | 初始化填充值 |

## Configuration

| 字段 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `steps` | `int` | `1` | 延迟步数 |
| `shape` | `tuple[int] \| tuple[int, int]` | `(1,)` | 信号形状 |

## Mathematical Model / Governing Equations

```text
y[k] = u[k - steps]
buffer[k+1] = [u[k], buffer[k][0], ..., buffer[k][steps-2]]
```

源码实现先将输入展平成一维，再存入 `buffer`，输出时按 `shape` 重新 reshape。

## Units and Frames

无内建单位或坐标系假设，完全继承输入信号语义。

## Behavior Notes

- 非直接馈通，输出来自离散状态 `xd.buffer`。
- 初始化行为依赖 `initial_value` 如何装载到离散状态。
- 对矩阵信号同样适用，但内部存储按扁平化进行。

## Typical Use

- 离散控制中的纯延迟环节
- 采样链、总线链或通信链路延迟

## Example

```python
delay = system.add_block(
    Delay,
    name="sensor_delay",
    config=Delay.Config(steps=3, shape=(3,)),
)
```

## See Also

- [Memory](/std/blocks/memory)
- [Discrete Systems](/std/blocks/discrete-systems)
