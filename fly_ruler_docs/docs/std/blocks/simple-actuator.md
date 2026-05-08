# SimpleActuator

## Purpose

将理想控制指令转换为带一阶动态、位置限幅和速率限制的执行机构位置响应。

## Description

`SimpleActuator` 是一个非直接馈通 Block，连续状态为 `pos`。其核心行为是令执行机构位置跟踪输入命令 `cmd`，并在非 `trim` 模式下同时施加位置限幅与速率限幅。

## Ports

| 名称 | 类型 | 维度 | 说明 |
| --- | --- | --- | --- |
| `cmd` | Input | `(adim,)` | 执行器命令 |
| `pos` | Output | `(adim,)` | 执行器位置输出 |

## States

| 名称 | 类型 | 维度 | 说明 |
| --- | --- | --- | --- |
| `pos` | Continuous | `(adim,)` | 执行器位置状态 |

## Parameters

| 名称 | 维度 | 说明 |
| --- | --- | --- |
| `gain` | `(adim,)` | 跟踪增益 |
| `rate_limit` | `(adim,)` | 位置变化率上限 |
| `position_lower` | `(adim,)` | 位置下限 |
| `position_upper` | `(adim,)` | 位置上限 |
| `initial_position` | `(adim,)` | 初始位置 |

## Configuration

| 字段 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `adim` | `int` | `1` | 执行器维度 |
| `is_trim` | `bool` | `False` | 是否处于 Trim 模式 |

## Mathematical Model / Governing Equations

标准模式下：

```text
cmd_limited = clip(cmd, position_lower, position_upper)
e = cmd_limited - pos
dpos = clip(gain * e, -rate_limit, rate_limit)
```

Trim 模式下：

```text
e = cmd - pos
dpos = gain * e
```

源码实现没有显式加入二阶伺服、迟滞或死区模型。

## Units and Frames

- 该 Block 不强制单位与坐标系。
- 输入和输出通常应保持相同工程量纲，例如 `rad`、`deg` 或无量纲节流比。

## Behavior Notes

- `is_trim=True` 时，限幅与速率限制被绕开，适合平衡点求解或近稳态初始化。
- `is_direct_feedthrough=False`，输出仅由状态 `pos` 决定。
- 若 `gain`、`rate_limit`、上下限参数维度与 `adim` 不一致，模型构建阶段应视为配置错误。

## Typical Use

- 单舵面或多舵面伺服动态
- 节流、喷口矢量或推力控制执行器
- 控制律闭环中引入带宽与饱和约束

## Example

```python
act = system.add_block(
    SimpleActuator,
    name="elevator_act",
    config=SimpleActuator.Config(adim=1, is_trim=False),
)
```

## See Also

- [Actuators](/std/blocks/actuators)
- [StateSpace](/std/blocks/state-space)
