# Mux

将多个输入信号沿轴拼接为单一输出向量。

## 端口

| 名称              | 类型   | 维度                | 说明                                    |
| ----------------- | ------ | ------------------- | --------------------------------------- |
| `in0`, `in1`, ... | Input  | (size_i,)           | 待拼接输入（数量由 `input_sizes` 决定） |
| `out`             | Output | (sum(input_sizes),) | 拼接结果                                |

无状态，无参数。

## Config

| 字段          | 类型      | 默认值 | 说明       |
| ------------- | --------- | ------ | ---------- |
| `input_sizes` | list[int] | [1]    | 各输入维度 |

## 数学模型

$$\text{out} = \begin{bmatrix} \text{in}_0 \\ \text{in}_1 \\ \vdots \\ \text{in}_N \end{bmatrix}$$

## 使用说明

- 直接馈通，不修改信号值
- 输出顺序 = `input_sizes` 对应的输入端口顺序
- 不校验单位一致性——混合不同物理量需自行保证下游正确解释

## 示例

```python
from fly_ruler_std.blocks.connection import Mux

# 将 1 维 + 1 维 + 3 维拼接为 5 维向量
mux = system.add_block(Mux, name="cmd_mux", config=Mux.Config(input_sizes=[1, 1, 3]))
```

## 相关页面

- [Demux](/guide/blocks/connections/demux)
- [Selector](/guide/blocks/connections/selector)
