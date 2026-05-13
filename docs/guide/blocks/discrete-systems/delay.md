# Delay

离散 z⁻ᴺ 延迟。使用移位寄存器存储多步历史。

## 端口

| 名称     | 类型           | 维度                                       | 说明            |
| -------- | -------------- | ------------------------------------------ | --------------- |
| `u`      | Input          | $\mathrm{shape}$                           | 输入信号        |
| `y`      | Output         | $\mathrm{shape}$                           | 延迟 N 步的输出 |
| `buffer` | Discrete State | $\mathrm{(steps}$, $\mathrm{prod(shape))}$ | 移位寄存器      |

## 参数

| 名称            | 维度             | 默认值 | 说明       |
| --------------- | ---------------- | ------ | ---------- |
| `initial_value` | $\mathrm{shape}$ | 零向量 | 初始填充值 |

## Config

| 字段    | 类型  | 默认值 | 说明     |
| ------- | ----- | ------ | -------- |
| `steps` | int   | 1      | 延迟步数 |
| `shape` | tuple | (1,)   | 信号形状 |

## 数学模型

$$y[k] = u[k - N]$$

buffer 更新：

$$\text{buffer}[k+1] = [u[k], \text{buffer}[k][0], \ldots, \text{buffer}[k][N-2]]$$

## 使用说明

- 非直接馈通，输出来自离散状态
- `steps=1` 时功能近似 `Memory`（但状态结构不同）
- 矩阵信号也可用，内部按展平存储后按 shape 恢复

## 示例

```python
from fly_ruler_std.blocks.discrete import Delay

delay = system.add_block(
    Delay,
    name="sensor_delay",
    config=Delay.Config(steps=3, shape=(3,)),
)
```

## 相关页面

- [Memory](/guide/blocks/discrete-systems/memory)
