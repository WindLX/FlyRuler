# Integrator

将输入信号对时间积分，支持状态上下限约束。

## 端口

| 名称          | 类型             | 维度    | 说明             |
| ------------- | ---------------- | ------- | ---------------- |
| `xdot`        | Input            | (xdim,) | 状态导数输入     |
| `x`           | Continuous State | (xdim,) | 积分结果（状态） |
| `upper_limit` | Parameter        | (xdim,) | 状态上界         |
| `lower_limit` | Parameter        | (xdim,) | 状态下界         |

## 参数

| 名称          | 维度    | 默认值    | 说明     |
| ------------- | ------- | --------- | -------- |
| `upper_limit` | (xdim,) | `1.0e12`  | 状态上界 |
| `lower_limit` | (xdim,) | `-1.0e12` | 状态下界 |

## Config

| 字段   | 类型  | 默认值 | 说明     |
| ------ | ----- | ------ | -------- |
| `xdim` | `int` | `1`    | 状态维度 |

## 数学模型

状态导数即为输入：

$$\dot{x} = \dot{x}_{\text{in}}$$

每个积分步后执行限幅：

$$x = \text{clip}(x, x_{\text{lower}}, x_{\text{upper}})$$

限幅通过 `constrain_continuous_states` 在积分器内部处理。

## 使用说明

- 适合需要限幅积分的场景（执行器行程限制、饱和积分器）
- 上限 < 下限时行为由 `clip` 决定（通常返回下限）
- 与 `StateSpace` 不同，此 Block 没有矩阵乘法，纯粹是累加输入

## 示例

```python
from fly_ruler_std.blocks.continous import BoundedIntegrator, BoundedIntegratorConfig

integrator = BoundedIntegrator(BoundedIntegratorConfig(xdim=2), name="integrator")
```

## 相关页面

- [StateSpace](/guide/blocks/continuous-systems/state-space)
- [SimpleActuator](/guide/blocks/actuators/simple-actuator)
