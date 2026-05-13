# Derivative

数值微分 Block。通过一阶高通滤波器避免纯微分的噪声放大。

传递函数：

$$G(s) = \frac{s}{\tau s + 1}$$

## 端口

| 名称  | 类型             | 维度    | 说明                       |
| ----- | ---------------- | ------- | -------------------------- |
| `u`   | Input            | (xdim,) | 待微分的输入信号           |
| `dy`  | Output           | (xdim,) | 滤波后的微分信号           |
| `x`   | Continuous State | (xdim,) | 滤波器内部状态             |
| `tau` | Parameter        | (1,)    | `config.tau` (默认 `1e-5`) | 滤波时间常数 |

## Config

| 字段   | 类型    | 默认值 | 说明                                     |
| ------ | ------- | ------ | ---------------------------------------- |
| `xdim` | `int`   | `1`    | 信号维度                                 |
| `tau`  | `float` | `1e-5` | 滤波时间常数，越小微分越精确但噪声越敏感 |

## 数学模型

内部状态空间实现：

$$\dot{x} = \frac{u - x}{\tau}$$

$$y = \frac{u - x}{\tau}$$

## 使用说明

- `tau` 越小，输出越接近纯微分，但对高频噪声放大越严重
- `tau` 大时表现为低通滤波，微分精度下降
- 典型取值范围：仿真步长的 10~100 倍
- 稳态时（u 为常数），输出收敛到 0

## 示例

```python
from fly_ruler_std.blocks.continous import Derivative

deriv = system.add_block(
    Derivative,
    name="rate_estimator",
    config=Derivative.Config(xdim=1, tau=0.01),
)
```

## 相关页面

- [TransferFunction](/guide/blocks/continuous-systems/transfer-function)
- [Integrator](/guide/blocks/continuous-systems/integrator)
- [StateSpace](/guide/blocks/continuous-systems/state-space)
