# SimpleActuator

一阶执行器模型：含位置限幅、速率限制和 trim 模式。

## 端口

| 名称            | 类型             | 维度    | 说明           |
| --------------- | ---------------- | ------- | -------------- |
| `command`       | Input            | (adim,) | 执行器命令     |
| `position_out`  | Output           | (adim,) | 执行器位置响应 |
| `position`      | Continuous State | (adim,) | 执行器位置状态 |

## 参数

| 名称               | 维度    | 默认值    | 说明                          |
| ------------------ | ------- | --------- | ----------------------------- |
| `gain`             | (adim,) | `1.0`     | 跟踪增益（带宽 = gain rad/s） |
| `rate_limit`       | (adim,) | `1.0e12`  | 速率上限                      |
| `position_lower`   | (adim,) | `-1.0e12` | 位置下限                      |
| `position_upper`   | (adim,) | `1.0e12`  | 位置上限                      |
| `initial_position` | (adim,) | `0.0`     | 初始位置                      |

## Config

| 字段               | 类型        | 默认值    | 说明                                     |
| ------------------ | ----------- | --------- | ---------------------------------------- |
| `adim`             | int         | 1         | 执行器维度                               |
| `is_trim`          | bool        | False     | Trim 模式：旁路所有限幅                  |
| `gain`             | list[float] | None      | 覆盖参数默认值；为 None 时使用 `1.0`     |
| `rate_limit`       | list[float] | None      | 覆盖参数默认值；为 None 时使用 `1.0e12`  |
| `position_lower`   | list[float] | None      | 覆盖参数默认值；为 None 时使用 `-1.0e12` |
| `position_upper`   | list[float] | None      | 覆盖参数默认值；为 None 时使用 `1.0e12`  |
| `initial_position` | list[float] | None      | 覆盖参数默认值；为 None 时使用 `0.0`     |

## 数学模型

**标准模式：**

$$\begin{aligned}
\text{cmd}_\text{limited} &= \text{clip}(\text{cmd}, \text{pos}_\text{lower}, \text{pos}_\text{upper}) \\
e &= \text{cmd}_\text{limited} - \text{pos} \\
\dot{\text{pos}} &= \text{clip}(g \cdot e, -\text{rate}_\text{limit}, \text{rate}_\text{limit})
\end{aligned}$$

**Trim 模式（`is_trim=True`）：**

$$\dot{\text{pos}} = g \cdot (\text{cmd} - \text{pos})$$

（无限幅、无速率限制）

## 使用说明

- 适合舵面、油门、喷口等执行机构的简化建模
- Trim 模式用于平衡点求解，避免限幅导致 NLP 无解
- 非直接馈通：输出仅由状态 `position` 决定
- 参数维度应与 `adim` 一致
- 参数默认值既可通过 `Config` 字段传入，也可编译后通过 `model.p.build()` 覆盖

## 示例

```python
from fly_ruler_std.blocks.actuator import SimpleActuator

act = system.add_block(
    SimpleActuator,
    name="elevator",
    config=SimpleActuator.Config(
        adim=1,
        is_trim=False,
        gain=[20.0],
        rate_limit=[60.0],
        position_lower=[-0.5],
        position_upper=[0.5],
    ),
)
```

## 相关页面

- [StateSpace](/guide/blocks/continuous-systems/state-space)
- [Integrator](/guide/blocks/continuous-systems/integrator)
