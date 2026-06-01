# Memory

单步采样保持：输出上一拍的输入。

## 端口

| 名称  | 类型           | 维度             | 说明       |
| ----- | -------------- | ---------------- | ---------- |
| `input`  | Input          | $\mathrm{shape}$ | 输入信号   |
| `output` | Output         | $\mathrm{shape}$ | 上一拍输入 |
| `mem` | Discrete State | $\mathrm{shape}$ | 记忆值     |

## 参数

| 名称            | 维度             | 默认值 | 说明       |
| --------------- | ---------------- | ------ | ---------- |
| `initial_value` | $\mathrm{shape}$ | 零向量 | 初始记忆值 |

## Config

| 字段    | 类型  | 默认值 | 说明     |
| ------- | ----- | ------ | -------- |
| `shape` | tuple | (1,)   | 信号形状 |

## 数学模型

$$\text{output}[k] = \text{mem}[k]$$
$$\text{mem}[k+1] = \text{input}[k]$$

## 使用说明

- 非直接馈通
- 与 `Delay(steps=1)` 功能相近，但状态更简单（单槽而非移位寄存器）
- 适合反馈回路中的单拍缓存

## 示例

```python
from fly_ruler_std.blocks.discrete import Memory

mem = system.add_block(Memory, name="u_prev", config=Memory.Config(shape=(3,)))
```

## 相关页面

- [Delay](/guide/blocks/discrete-systems/delay)
