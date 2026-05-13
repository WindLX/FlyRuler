# SimpleActuator

一阶执行器模型：含位置限幅、速率限制和 trim 模式。

## 端口

| 名称  | 类型             | 维度    | 说明           |
| ----- | ---------------- | ------- | -------------- |
| `cmd` | Input            | (adim,) | 执行器命令     |
| `pos` | Output           | (adim,) | 执行器位置响应 |
| `pos` | Continuous State | (adim,) | 执行器位置状态 |

## 参数

| 名称               | 维度    | 默认值    | 说明                          |
| ------------------ | ------- | --------- | ----------------------------- |
| `gain`             | (adim,) | `1.0`     | 跟踪增益（带宽 = gain rad/s） |
| `rate_limit`       | (adim,) | `1.0e12`  | 速率上限                      |
| `position_lower`   | (adim,) | `-1.0e12` | 位置下限                      |
| `position_upper`   | (adim,) | `1.0e12`  | 位置上限                      |
| `initial_position` | (adim,) | `0.0`     | 初始位置                      |

## Config

| 字段      | 类型 | 默认值 | 说明                    |
| --------- | ---- | ------ | ----------------------- |
| `adim`    | int  | 1      | 执行器维度              |
| `is_trim` | bool | False  | Trim 模式：旁路所有限幅 |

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
- 非直接馈通：输出仅由状态 `pos` 决定
- 参数维度应与 `adim` 一致

## 示例

```python
from fly_ruler_std.blocks.actuator import SimpleActuator

act = system.add_block(
    SimpleActuator,
    name="elevator",
    config=SimpleActuator.Config(adim=1, is_trim=False),
)

p = model.build_p({
    act.gain.path: 20.0,
    act.rate_limit.path: 60.0,       # 60 rad/s (≈ 573 deg/s)
    act.position_lower.path: -0.5,    # -0.5 rad (≈ -28.6 deg)
    act.position_upper.path: 0.5,
})
```

## 相关页面

- [StateSpace](/guide/blocks/continuous-systems/state-space)
- [Integrator](/guide/blocks/continuous-systems/integrator)
